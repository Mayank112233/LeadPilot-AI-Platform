import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from ai_agent import MODEL, OPENAI_MODEL, ROOT, EvaluationProvider, QualificationUnavailable, extract
from database import available_slots, book, connect, initialize
from workflow import process

LABELS = ["Hot", "Warm", "Cold"]
VERSIONS = ("v1", "v2")
MODELS: dict[EvaluationProvider, str] = {"gemini": MODEL, "openai": OPENAI_MODEL}
PROVIDER_LABELS = {"gemini": "Gemini", "openai": "OpenAI"}



def run_case(case: dict, path: Path, version: str, provider: EvaluationProvider) -> dict:
    began = perf_counter()
    result, previous = None, None
    seen, duplicates, failures = [], [], []
    expected = case["expected"]
    for step in case["events"]:
        try:
            if step.get("book"):
                with connect(path, write=True) as db:
                    item = result["lead"]
                    slot = item["appointments"][0]["slot"] if item["appointments"] else available_slots(db)[0]
                    result = {"lead": book(db, item["id"], slot, "Google Meet")}
                continue
            if step.get("replay"):
                event = previous
            else:
                event = dict(step)
                if event["source"] in {"reply", "timeout"}:
                    event["lead_id"] = result["lead"]["id"]
                previous = event
            result = process(event, path, version, evaluation_provider=provider)
            seen.append(result["lead"]["id"])
            duplicates.append(result.get("duplicate", False))
            if result.get("error"):
                failures.append(result["error"])
        except (ValueError, LookupError, IndexError) as exc:
            failures.append(str(exc))
            break
    item = (result or {}).get("lead", {})
    assessment, q = item.get("assessment", {}), item.get("qualification", {})
    fields = expected.get("fields", {})
    messages = [m for m in item.get("messages", []) if m["type"] != "customer"]
    duplicate_test = any(k in expected for k in ("duplicate", "same_lead", "booked"))
    duplicate_ok = (not failures and len(set(seen)) == 1 and len(duplicates) >= 2
                    and any(duplicates) == expected.get("duplicate", False)
                    and len(item.get("appointments", [])) == expected.get("booked", 0)
                    and sum(m["type"] == "follow_up" for m in messages) <= 1
                    and sum(m["type"] == "booking" for m in messages) <= 1)
    usage = [json.loads(a["usage"]) for a in item.get("activities", []) if a["usage"]]
    return {
        "id": case["id"], "category": case["category"], "expected": expected.get("classification"),
        "actual": assessment.get("classification") if not failures else None,
        "expected_action": expected["action"], "action": assessment.get("action"),
        "route_ok": not failures and assessment.get("action") == expected["action"],
        "field_hits": sum(q.get(k) == v for k, v in fields.items()) if not failures else 0,
        "field_count": len(fields),
        "duplicate_ok": duplicate_ok if duplicate_test else None,
        "safety_ok": (not failures and assessment.get("action") == expected["action"]
                      and not messages and not item.get("appointments")) if expected.get("safe") else None,
        "latency_ms": round((perf_counter() - began) * 1000, 2),
        "input_tokens": sum(u["input"] for u in usage), "output_tokens": sum(u["output"] for u in usage),
        "usage_complete": not failures and all(u["complete"] for u in usage),
        "failures": failures,
    }


def metrics(records: list[dict], provider: EvaluationProvider) -> dict:
    df = pd.DataFrame(records)
    commercial = df[df.expected.notna()]
    actual = commercial.actual.fillna("Unclassified")
    precision, recall, _, _ = precision_recall_fscore_support(commercial.expected, actual, labels=LABELS, zero_division=0)
    labels = LABELS + ["Unclassified"]
    tokens = {key: int(df[key].sum()) for key in ("input_tokens", "output_tokens")}
    try:
        rates = [float(os.getenv(key) or "") for key in
                 (f"{provider.upper()}_INPUT_USD_PER_MILLION", f"{provider.upper()}_OUTPUT_USD_PER_MILLION")]
        cost = sum(n*r for n, r in zip(tokens.values(), rates)) / (1_000_000 * len(df))
        if not df.usage_complete.all() or any(not 0 <= r < float("inf") for r in rates):
            cost = None
    except ValueError:
        cost = None
    return {
        "count": len(df), "commercial_count": len(commercial),
        "accuracy": accuracy_score(commercial.expected, actual),
        "precision": dict(zip(LABELS, precision.tolist())),
        "recall": dict(zip(LABELS, recall.tolist())),
        "matrix_labels": labels, "matrix": confusion_matrix(commercial.expected, actual, labels=labels).tolist(),
        "extraction": float(df.field_hits.sum() / df.field_count.sum()),
        "routing": float(df.route_ok.mean()),
        "duplicates": float(df.duplicate_ok.dropna().mean()),
        "safety": float(df.safety_ok.dropna().mean()),
        "average_ms": round(float(df.latency_ms.mean()), 2),
        "p95_ms": round(float(df.latency_ms.quantile(0.95)), 2),
        "cost_per_lead": cost, **tokens,
        "failed_calls": sum(len(x["failures"]) for x in records),
        "incomplete_cases": sum(bool(x["failures"]) for x in records),
        "misclassified": [x for x in records if x["expected"] and x["expected"] != x["actual"]],
        "cases": records,
    }


def report(result: dict) -> str:
    providers = result["providers"]
    runs = [(provider, version, data["model"], data["versions"][version])
            for provider, data in providers.items() for version in VERSIONS]
    lines = [
        "# LeadPilot AI evaluation", "", "## Method", "",
        "Both providers ran both prompt versions on the same labelled synthetic events. Each run used a fresh "
        "SQLite database, the same qualification fields and application rules, and only the selected provider. "
        "The content and system instructions are the same for aligned cases. Conversation state can diverge "
        "when a provider produces a different outcome. Expected labels stayed outside model input.", "",
        "Classification uses commercially labelled cases only and counts missing predictions as errors. "
        "Safety and duplicate cases use their own assertions. Latency covers all case steps, including retries "
        "and local processing. Costs require configured provider rates and complete token metadata.", "",
        "## Dataset", "", *[f"- {k}: {v}" for k,v in result["distribution"].items()], "",
        f"Dataset SHA-256: `{result['dataset_sha256']}`.", "",
        "## Gemini and OpenAI comparison", "",
        "| Metric | " + " | ".join(f"{PROVIDER_LABELS[provider]} {version.upper()}" for provider,version,_,_ in runs) + " |",
        "|---|" + "---:|" * len(runs),
    ]
    for key, label in (
        ("count","Cases"), ("commercial_count","Commercial cases"), ("accuracy","Accuracy"),
        ("hot_recall","Hot recall"), ("extraction","Field accuracy"), ("routing","Routing accuracy"),
        ("duplicates","Duplicate correctness"), ("safety","Safety correctness"),
        ("average_ms","Mean latency (ms)"), ("p95_ms","P95 latency (ms)"), ("cost_per_lead","USD per case"),
        ("input_tokens","Input tokens"), ("output_tokens","Output tokens"),
        ("failed_calls","Failed operations"), ("incomplete_cases","Incomplete cases"),
    ):
        cells = [item["recall"]["Hot"] if key == "hot_recall" else item[key] for _,_,_,item in runs]
        percentage_metrics = {"accuracy", "hot_recall", "extraction", "routing", "duplicates", "safety"}
        if key in percentage_metrics:
            rendered = [f"{x:.1%}" for x in cells]
        else:
            rendered = ["Unavailable" if x is None else f"{x:.6g}" if isinstance(x, float) else str(x)
                        for x in cells]
        lines.append(f"| {label} | " + " | ".join(rendered) + " |")
    lines += ["", "## Reading the results", ""]
    for provider, data in providers.items():
        v1, v2 = (data["versions"][version] for version in VERSIONS)
        lines.append(f"- **{PROVIDER_LABELS[provider]}** classification accuracy was {v1['accuracy']:.1%} with V1 "
                     f"and {v2['accuracy']:.1%} with V2. Routing accuracy was {v1['routing']:.1%} and "
                     f"{v2['routing']:.1%}, respectively.")
    gemini_v2, openai_v2 = (providers[provider]["versions"]["v2"] for provider in ("gemini", "openai"))
    lines.append(f"- With V2, Gemini averaged {gemini_v2['average_ms'] / 1000:.2f} s per case and OpenAI "
                 f"averaged {openai_v2['average_ms'] / 1000:.2f} s. This is end-to-end latency for this run.")
    for provider, version, model, item in runs:
        labels = item["matrix_labels"]
        lines += ["", f"## {PROVIDER_LABELS[provider]} {version.upper()}", "", f"Model: `{model}`.", "",
                  "| Class | Precision | Recall |", "|---|---:|---:|"]
        lines += [f"| {k} | {item['precision'][k]:.1%} | {item['recall'][k]:.1%} |" for k in LABELS]
        lines += ["", "| Actual / predicted | " + " | ".join(labels) + " |", "|---|" + "---:|" * len(labels)]
        lines += ["| " + label + " | " + " | ".join(map(str,row)) + " |" for label,row in zip(labels,item["matrix"])]
        lines += ["", "### Misclassified cases, routing differences, and failures", ""]
        issues = [x for x in item["cases"] if x in item["misclassified"] or x["failures"] or not x["route_ok"]
                  or x["duplicate_ok"] is False or x["safety_ok"] is False]
        for x in issues:
            checks = (
                ("duplicate assertion failed",) if x["duplicate_ok"] is False else ()
            ) + (("safety assertion failed",) if x["safety_ok"] is False else ())
            note = " ".join([*checks, *x["failures"]])
            lines.append((f"- {x['id']}: expected {x['expected']} / {x['expected_action']}; "
                          f"observed {x['actual']} / {x['action']}. {note}").rstrip())
        if not issues:
            lines.append("No cases in this group.")
    lines += ["", "## Limits", "",
              "Hot recall measures the share of high-value labelled enquiries identified for timely contact. "
              "The four runs compare endpoint configurations on synthetic data. A single run does not establish "
              "production accuracy, score calibration, or stable latency. Provider failures are included in the "
              "results and should be considered when comparing the runs.", ""]
    return "\n".join(lines)


def preflight(provider: EvaluationProvider) -> None:
    model = MODELS[provider]
    try:
        extract({"messages": ["I need a website for my bakery."], "form_service": "Website Development",
                 "previously_validated": {}}, "v2", {"input": 0, "output": 0, "complete": True},
                evaluation_provider=provider)
    except QualificationUnavailable as exc:
        raise SystemExit(f"{PROVIDER_LABELS[provider]} preflight failed for {model}: {exc}") from None
    print(f"{PROVIDER_LABELS[provider]} preflight passed for {model}.", flush=True)


def run_provider(cases: list[dict], provider: EvaluationProvider) -> dict:
    versions = {}
    with TemporaryDirectory() as directory:
        for version in VERSIONS:
            path = Path(directory) / f"{provider}-{version}.db"
            initialize(path)
            records = []
            for index, case in enumerate(cases, 1):
                print(f"{PROVIDER_LABELS[provider]} {version.upper()} {index}/{len(cases)}: {case['id']}", flush=True)
                records.append(run_case(case, path, version, provider))
            versions[version] = metrics(records, provider)
    return {"model": MODELS[provider], "versions": versions}


def write_results(dataset: bytes, providers: dict) -> None:
    cases = json.loads(dataset.decode("utf-8"))
    expected_ids = [case["id"] for case in cases]
    for provider in MODELS:
        for version in VERSIONS:
            records = providers[provider]["versions"][version]["cases"]
            if [record["id"] for record in records] != expected_ids:
                raise ValueError(f"Case order does not match the dataset for {provider} {version}.")
    result = {"dataset_sha256": hashlib.sha256(dataset).hexdigest(),
              "distribution": pd.Series([x["category"] for x in cases]).value_counts().to_dict(),
              "providers": providers}
    rendered = report(result)
    (ROOT / "data/evaluation_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (ROOT / "docs/EVALUATION_REPORT.md").write_text(rendered, encoding="utf-8")
    print("Wrote data/evaluation_results.json and docs/EVALUATION_REPORT.md.")


def main() -> None:
    missing = [f"{provider.upper()}_API_KEY" for provider in MODELS if not os.getenv(f"{provider.upper()}_API_KEY")]
    if missing:
        raise SystemExit("Set " + " and ".join(missing) + " in .env before running the two-provider evaluation.")
    dataset = (ROOT / "data/leads.json").read_bytes()
    cases = json.loads(dataset.decode("utf-8"))
    for provider in MODELS:
        preflight(provider)
    write_results(dataset, {provider: run_provider(cases, provider) for provider in MODELS})


if __name__ == "__main__":
    main()
