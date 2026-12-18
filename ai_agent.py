import json
import os
from pathlib import Path
from typing import Callable, Literal

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field
from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
OPENAI_MODEL = os.getenv("OPENAI_MODEL") or "gpt-5.4-mini"
EvaluationProvider = Literal["gemini", "openai"]
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}


class Qualification(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    location: str | None = None
    service: Literal["Website Development", "Mobile Application Development",
                     "AI Chatbot Development", "AI Automation",
                     "Custom Software Development", "Data Analytics Solutions"] | None = None
    description: str | None = None
    budget_inr: int | None = Field(default=None, ge=0)
    timeline_days: int | None = Field(default=None, ge=0)
    authority: Literal["decision_maker", "representative"] | None = None
    intent: Literal["explicit", "interest", "casual"] | None = None
    clarity: Literal["clear", "partial", "vague", "unsupported"] = "vague"
    eligible: bool = True
    missing: list[str] = Field(default_factory=list)
    language: str | None = None
    evidence: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0, le=1)
    ambiguous: bool = False
    contradictory: bool = False
    complaint: bool = False
    human_requested: bool = False
    opt_out: bool = False
    suspicious: bool = False


class QualificationUnavailable(RuntimeError):
    """A provider failure that is safe to show in the CRM audit."""


def provider_status(exc: Exception) -> int | None:
    if isinstance(exc, errors.APIError):
        return exc.code
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code
    return None


def record_usage(usage: dict, input_tokens: int | None, output_tokens: int | None) -> None:
    if input_tokens is None or output_tokens is None:
        usage["complete"] = False
        return
    usage["input"] += input_tokens
    usage["output"] += output_tokens


def gemini(key: str, model: str, prompt: str, content: str, usage: dict) -> str:
    options = types.HttpOptions(timeout=12000, retry_options=types.HttpRetryOptions(attempts=1))
    with genai.Client(api_key=key, http_options=options) as client:
        response = client.models.generate_content(
            model=model, contents=content,
            config=types.GenerateContentConfig(
                system_instruction=prompt,
                response_mime_type="application/json",
                response_json_schema=Qualification.model_json_schema(),
            ),
        )
    metadata = response.usage_metadata
    input_tokens = metadata.prompt_token_count if metadata else None
    total = metadata.total_token_count if metadata else None
    record_usage(usage, input_tokens, max(0, total - input_tokens)
                 if total is not None and input_tokens is not None else None)
    return response.text or ""


def openai(key: str, model: str, prompt: str, content: str, usage: dict) -> str:
    schema = Qualification.model_json_schema()
    schema["additionalProperties"] = False
    schema["required"] = list(schema["properties"])
    for field in schema["properties"].values():
        field.pop("default", None)
    response = httpx.post(
        "https://api.openai.com/v1/responses", timeout=12.0,
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "input": content, "instructions": prompt, "store": False,
              "text": {"format": {"type": "json_schema", "name": "qualification",
                                  "strict": True, "schema": schema}}},
    )
    response.raise_for_status()
    data = response.json()
    tokens = data.get("usage") or {}
    record_usage(usage, tokens.get("input_tokens"), tokens.get("output_tokens"))
    if data.get("status") != "completed":
        raise ValueError("Incomplete provider response.")
    return "".join(part["text"] for item in data.get("output", []) if item.get("type") == "message"
                   for part in item.get("content", []) if part.get("type") == "output_text")


def extract(conversation: dict, version: str, usage: dict, *,
            evaluation_provider: EvaluationProvider | None = None) -> Qualification:
    if version not in {"v1", "v2"}:
        raise ValueError("Unknown prompt version.")
    prompt = (ROOT / "prompts" / f"{version}.txt").read_text(encoding="utf-8")
    content = json.dumps(conversation, ensure_ascii=False)
    providers: dict[EvaluationProvider, tuple[Callable, str, str, str]] = {
        "gemini": (gemini, "Gemini", MODEL, "GEMINI_API_KEY"),
        "openai": (openai, "OpenAI", OPENAI_MODEL, "OPENAI_API_KEY"),
    }
    order = (evaluation_provider,) if evaluation_provider else ("gemini", "openai")
    fallback_key = os.getenv("OPENAI_API_KEY") if evaluation_provider is None else None
    failures = []
    retryable = (ValueError, httpx.TransportError, TimeoutError, OSError)
    for provider_id in order:
        generate, provider, model, key_name = providers[provider_id]
        key = os.getenv(key_name)
        if not key:
            continue
        usage.update(provider=provider, model=model)
        correction = ""
        retry = retry_if_exception(lambda exc: isinstance(exc, retryable)
                                   or provider_status(exc) in TRANSIENT_STATUS)
        try:
            for attempt in Retrying(stop=stop_after_attempt(2 if fallback_key else 3),
                                    wait=wait_exponential(max=2), retry=retry, reraise=True):
                with attempt:
                    raw = generate(key, model, prompt + correction, content, usage)
                    correction = "\nThe previous response was invalid. Return corrected schema-compliant JSON."
                    qualified = Qualification.model_validate_json(raw)
                    if failures:
                        usage["fallback_from"] = failures
                    return qualified
        except (errors.APIError, httpx.HTTPError, *retryable) as exc:
            status = provider_status(exc)
            reason = f"HTTP {status}" if status is not None else type(exc).__name__
            failures.append(f"{provider} ({reason})")
            usage["complete"] = False
    if not failures:
        keys = providers[evaluation_provider][3] if evaluation_provider else "GEMINI_API_KEY or OPENAI_API_KEY"
        raise QualificationUnavailable(f"Configure {keys} to enable qualification.")
    raise QualificationUnavailable("Qualification unavailable: " + ", ".join(failures) + ".")
