# LeadPilot AI — Agentic Sales Automation & Lead Intelligence Platform

An intelligent multi-channel sales automation platform that automates lead capture, qualification, scoring, CRM management, consultation booking and human handover using agentic AI.

[Watch the demo on Google Drive](https://drive.google.com/file/d/1ln5NGMfSxLNq_oHoGqsUZ30b5-QLXFI0/view?usp=drivesdk) · [Evaluation results](#ai-evaluation) · [Run locally](#run-locally)

![LeadPilot dashboard showing lead distribution, lead sources, and synthetic CRM records](docs/images/dashboard.png)

## Live demonstration

| Surface | Link |
|---|---|
| Live sales dashboard | [Open the reviewer demo](https://leadpilot-ai-platform.onrender.com/dashboard) |
| NexaTech customer website | [Try a website enquiry](https://leadpilot-ai-platform.onrender.com/website) |
| Simulated Instagram | [Open the message simulator](https://leadpilot-ai-platform.onrender.com/instagram) |
| Backend documentation | [Swagger API](https://leadpilot-ai-platform-production.up.railway.app/docs) |
| Backend status | [Railway health check](https://leadpilot-ai-platform-production.up.railway.app/health) |
| Recorded product walkthrough | [Watch on Google Drive](https://drive.google.com/file/d/1ln5NGMfSxLNq_oHoGqsUZ30b5-QLXFI0/view?usp=drivesdk) · [Download MP4](https://github.com/Mayank112233/LeadPilot-AI/releases/download/v1.1.0/LeadPilot_AI_Walkthrough.mp4) |

The live site opens to a reviewer access screen. Request the demo key from Mayank Madhukar and use synthetic contact details only. The Railway backend may take a moment to wake after idle time.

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

## Cloud deployment

Render serves the Vite build as a static site. The browser calls the FastAPI service on Railway over HTTPS. Railway starts one Uvicorn process, checks `/health`, and mounts a volume at `/persist` for SQLite. Neither host runs the evaluation script on startup. The evaluation dashboard reads the checked-in results.

1. On Railway, connect this repository's `main` branch at the repository root. Use Railpack's Python build with no frontend build override. In the service settings, set the start command to `python -m uvicorn main:app --host 0.0.0.0 --port $PORT` and the health check to `/health`. Attach a persistent volume at `/persist`, use one replica, and generate a public HTTPS domain for the service.
2. On Render, use [render.yaml](render.yaml) or create a Static Site from `main` with root directory `frontend`, build command `npm ci && npm run build`, and publish directory `dist`. The live site uses Render's public-repository connection and can be redeployed manually from the Render dashboard. Set `VITE_API_BASE_URL` to the Railway HTTPS origin. Rewrite `/*` to `/index.html` for direct navigation or refresh at `/dashboard`, `/website`, and `/instagram`.
3. Set the following Railway service variables before opening the live demo. Then verify `/health`, the browser routes, synthetic enquiry processing, and persistence after a service restart.

| Railway variable | Value |
|---|---|
| `GEMINI_API_KEY` | Set privately in the Railway service variables |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` |
| `PROMPT_VERSION` | `v2` |
| `DATABASE_PATH` | `/persist/leadpilot.db` |
| `CORS_ORIGINS` | Exact Render HTTPS origin, with comma-separated origins if needed |
| `LEADPILOT_DEMO_ACCESS_KEY` | Random reviewer access key of at least 24 characters, shared privately |

Railway's environment automatically enables hosted protections. To test those protections locally, set `LEADPILOT_PUBLIC_DEMO=1`, supply a demo key, and configure an HTTPS frontend origin. Ordinary localhost development needs neither a demo key nor a CORS override. In Swagger, use **Authorize** with the reviewer key. The site accepts the same key and remembers it for the browser tab session.

Only use synthetic contact details in the shared demo. Anonymous visitors can load the interface and API documentation, but accessing CRM data or triggering writes requires the reviewer key. The hosted backend accepts up to 32 KiB per POST and allows 12 writes per rolling minute and 120 per rolling day across the single backend process. These counters reset on restart. Deploy with a fresh volume and keep the real CRM database local.

[Railway Free](https://docs.railway.com/pricing/free-plan) provides limited usage and a small persistent volume. The service may sleep or stop when its allowance is exhausted. [Render Static Sites](https://render.com/docs/static-sites) have included bandwidth and build limits. The hosted demo remains a single shared workspace for invited reviewers.

## Scope and roadmap

LeadPilot is a local engineering demonstration. Instagram messages, sales follow-ups, and calendar bookings are simulated. The CRM has no production authentication, matching relies on the supplied identity data, and SQLite serializes writes while workflows execute. Prompt metrics represent synthetic cases rather than production traffic.

Future work includes authenticated role-based access, verified webhook identities, queued model processing, real calendar and messaging integrations, and evaluation on consented representative conversations.

## Developer

**[Mayank Madhukar](https://github.com/Mayank112233)** · AI engineering, agentic workflows, and automation.

[Product requirements](docs/PRD.md) · [Engineering reflection](docs/REFLECTION.md) · [Prompt V1](prompts/v1.txt) · [Prompt V2](prompts/v2.txt)

Implementation and verification included assistance from OpenAI Codex.
