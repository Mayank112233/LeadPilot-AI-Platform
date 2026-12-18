# LeadPilot AI — Agentic Sales Automation & Lead Intelligence Platform

An intelligent multi-channel sales automation platform that automates lead capture, qualification, scoring, CRM management, consultation booking and human handover using agentic AI.

[Product walkthrough](https://github.com/Mayank112233/LeadPilot-AI/releases/download/v1.1.0/LeadPilot_AI_Walkthrough.mp4) · [Evaluation results](#ai-evaluation) · [Run locally](#run-locally)

![LeadPilot dashboard showing lead distribution, lead sources, and synthetic CRM records](docs/images/dashboard.png)

## Business problem and solution

Sales teams receive enquiries with missing budgets and timelines across multiple channels. Manual qualification slows follow-up, and separate inboxes make it easy to contact the same customer twice or miss the history when a case is handed over.

LeadPilot turns those enquiries into a shared, auditable CRM workflow. It combines language-model extraction with deterministic scoring and routing. The model interprets customer messages. Application rules decide what to store, when to follow up, and when to ask a person to intervene.

| Capability | What LeadPilot does |
|---|---|
| Multi-channel intake | Accepts enquiries from the NexaTech website and a simulated Instagram inbox. |
| Conversational qualification | Extracts structured facts in English, Hindi, and Hinglish, and asks up to two rounds of clarifying questions. |
| Explainable lead scoring | Shows a score, confidence, and point breakdown, then routes to booking, follow-up, parking, or review. |
| CRM and booking | Matches known contacts, preserves conversation history, and requires explicit confirmation for simulated appointments. |
| Human handover | Escalates uncertain, conflicting, or sensitive cases and allows operators to accept, resolve, or retry them. |
| Evaluation | Compares two versioned prompts against the same labelled synthetic scenarios. |

## System architecture

- **Frontend** · React, Vite, Tailwind CSS, Lucide, Recharts
- **Backend** · Python, FastAPI, LangGraph, Pydantic, SQLite
- **Model providers** · Gemini by default, optional OpenAI fallback
- **Evaluation** · pandas and scikit-learn

```mermaid
flowchart LR
  W[Website form] --> API[FastAPI]
  I[Simulated Instagram inbox] --> API
  API --> D[Normalize and deduplicate]
  D --> G[Guardrails]
  G --> Q[Model extraction and schema validation]
  Q --> C[(SQLite CRM)]
  C --> S[Deterministic scoring]
  S --> B[Book, follow up, or park]
  S --> A[Clarify missing details]
  A -. Customer reply .-> API
  G --> H[Human review]
  Q --> H
  S --> H
  H --> E[Review or retry in dashboard]
```

LangGraph coordinates the workflow in `workflow.py`. The extraction adapter in `ai_agent.py` validates model output against a typed Pydantic schema. `scoring.py` calculates the score, while the workflow applies the business rules. The React dashboard reads the same FastAPI backend as the customer interfaces.

### Lead scoring

The 100-point rubric allocates points to **service fit** (25), **budget** (25), **timeline** (20), **authority** (15), **intent** (10), and **contactability** (5). Scores of 75–100 are Hot, 40–74 are Warm, and below 40 are Cold. Confidence is evaluated separately and can route an enquiry to review even when its commercial score is high. See the [scoring rubric](docs/SCORING_RUBRIC.md) for thresholds and examples.

### CRM and reliability

- **Leads and events** store contact identifiers, qualification, status, and deduplication keys. Cross-channel matching uses normalized email, phone, or a known channel identifier. Conflicting identifiers go to review.
- **Messages and activities** preserve the conversation and decision audit. Source plus event ID prevents webhook replays from repeating business actions.
- **Appointments and error queue** store simulated bookings and failed operations eligible for recovery. A booking requires acceptance, an available slot, and explicit confirmation.
- **Guardrails** check opt-out and recognizable manipulation before qualification. Schema validation, bounded retries, and optional provider failover handle extraction failures. Raw message text is withheld from audit entries.

## AI evaluation

Gemini 3.5 Flash-Lite and GPT-5.4 mini each ran both prompts against the same **40 labelled synthetic scenarios**, for 160 total case executions. Each run used an isolated SQLite database and a fixed provider, with fallback disabled. Classification uses **31 commercially labelled cases** per run and counts missing predictions as errors.

| Metric | Gemini V1 | Gemini V2 | OpenAI V1 | OpenAI V2 |
|---|---:|---:|---:|---:|
| Classification accuracy | 96.8% | 100.0% | 96.8% | 100.0% |
| Hot-lead recall | 100.0% | 100.0% | 100.0% | 100.0% |
| Routing accuracy | 95.0% | 100.0% | 82.5% | 92.5% |
| Duplicate-scenario correctness | 100.0% | 100.0% | 100.0% | 100.0% |
| Mean end-to-end latency | 4.93 s | 4.90 s | 1.65 s | 1.70 s |
| Incomplete cases | 0 | 0 | 1 | 0 |

Both V2 runs correctly classified all 31 labelled cases. Gemini matched all 40 expected routes with V2; OpenAI matched 37 and was faster in this run. The [evaluation report](docs/EVALUATION_REPORT.md) includes the confusion matrices, routing differences, token usage, and failure analysis. These results describe a synthetic benchmark and a single run.

The included results snapshot populates the dashboard. Run `python evaluate.py` with both provider keys to regenerate the four runs.

<details>
<summary>Evaluation dashboard screenshot from the earlier Gemini-only run</summary>

![Earlier Gemini-only evaluation dashboard showing prompt metrics and confusion matrices](docs/images/evaluation.png)

</details>

## Run locally

Use Python 3.11+ and Node.js 20.19+ or 22.12+. From the repository root in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` in `.env` for live extraction. Set `OPENAI_API_KEY` to enable the optional fallback. The two-provider evaluation requires both keys. Provider models and the database path are configurable in [.env.example](.env.example). SQLite initializes automatically.

```powershell
# Terminal 1
python -m uvicorn main:app --reload --port 8000

# Terminal 2, from the repository root
npm --prefix frontend ci
npm --prefix frontend run dev
```

| Interface | Address |
|---|---|
| Sales dashboard | [Dashboard](http://127.0.0.1:5173/dashboard) |
| Customer website | [NexaTech Solutions](http://127.0.0.1:5173/website) |
| Customer messaging | [Simulated Instagram](http://127.0.0.1:5173/instagram) |
| API documentation | [Swagger](http://127.0.0.1:8000/docs) |

For a quick demo, use the dashboard’s Lead Simulator. A Hot lead can reply **Yes**, choose an IST slot, and confirm. To demonstrate deduplication, use the same synthetic email on both customer channels and search for it in the CRM.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | API health and configured Gemini model |
| POST | `/webhook/instagram`, `/webhook/website` | Enquiry intake |
| POST | `/leads/{id}/reply`, `/leads/{id}/timeout` | Continue or finish qualification |
| GET | `/leads`, `/leads/{id}`, `/dashboard/stats` | CRM data and dashboard totals |
| GET, POST | `GET /appointments/slots`, `POST /appointments/confirm` | Consultations |
| POST | `/leads/{id}/review`, `/errors/{id}/retry` | Review and recovery |
| GET | `/errors`, `/evaluation/results` | Failed operations and evaluation snapshot |

## Scope and roadmap

LeadPilot is a local engineering demonstration. Instagram messages, sales follow-ups, and calendar bookings are simulated. The CRM has no production authentication, matching relies on the supplied identity data, and SQLite serializes writes while workflows execute. Prompt metrics represent synthetic cases rather than production traffic.

Future work includes authenticated role-based access, verified webhook identities, queued model processing, real calendar and messaging integrations, and evaluation on consented representative conversations.

## Developer

**[Mayank Madhukar](https://github.com/Mayank112233)** · AI engineering, agentic workflows, and automation.

[Product requirements](docs/PRD.md) · [Engineering reflection](docs/REFLECTION.md) · [Prompt V1](prompts/v1.txt) · [Prompt V2](prompts/v2.txt)

Implementation and verification included assistance from OpenAI Codex.
