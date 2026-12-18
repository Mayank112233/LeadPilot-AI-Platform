import json
import os
import sqlite3
from collections import deque
from contextlib import asynccontextmanager
from secrets import compare_digest
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from pydantic import BaseModel, Field, StringConstraints

from ai_agent import MODEL, ROOT, Qualification
from database import DB, activity, available_slots, book, connect, initialize, lead, rows, transition
from workflow import graph, process

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Service = Qualification.model_fields["service"].annotation

RAILWAY = bool(os.getenv("RAILWAY_ENVIRONMENT_ID"))
PUBLIC_DEMO = RAILWAY or os.getenv("LEADPILOT_PUBLIC_DEMO") == "1"
DEMO_KEY = os.getenv("LEADPILOT_DEMO_ACCESS_KEY", "")
CONFIGURED_ORIGINS = [value.strip().rstrip("/") for value in os.getenv("CORS_ORIGINS", "").split(",")
                      if value.strip()]
demo_bearer = HTTPBearer(auto_error=False, scheme_name="DemoAccess",
                         description="Reviewer access key for the hosted synthetic workspace.")
request_times: deque[float] = deque()
quota_lock = Lock()


def require_demo_access(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(demo_bearer)],
) -> None:
    if not PUBLIC_DEMO:
        return
    supplied = credentials.credentials if credentials else ""
    if not DEMO_KEY or not compare_digest(supplied.encode(), DEMO_KEY.encode()):
        raise HTTPException(401, "A valid demo access key is required.",
                            headers={"WWW-Authenticate": "Bearer"})
    if request.method != "POST":
        return
    now = monotonic()
    with quota_lock:
        while request_times and now - request_times[0] >= 86400:
            request_times.popleft()
        if len(request_times) >= 120:
            delay = 86400 - (now - request_times[0])
        elif len(request_times) >= 12 and now - request_times[-12] < 60:
            delay = 60 - (now - request_times[-12])
        else:
            request_times.append(now)
            return
    raise HTTPException(429, "The demo request limit was reached. Try again later.",
                        headers={"Retry-After": str(int(delay) + 1)})


class RequestSizeLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            chunk = part.get("body", b"")
            if len(body) + len(chunk) > 32768:
                await JSONResponse({"detail": "Request body exceeds 32 KiB."}, status_code=413)(
                    scope, receive, send
                )
                return
            body.extend(chunk)
            if not part.get("more_body"):
                break
        complete = False

        async def replay() -> Message:
            nonlocal complete
            if complete:
                return await receive()
            complete = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


class Instagram(BaseModel):
    event_id: Identifier
    username: Identifier
    message: Text
    email: Identifier | None = None


class Website(BaseModel):
    submission_id: Identifier
    full_name: Identifier | None = None
    email: Identifier | None = None
    phone: Identifier | None = None
    service: Service = None
    enquiry: Text


class Reply(BaseModel):
    event_id: Identifier
    message: Text


class Booking(BaseModel):
    lead_id: int
    slot: Identifier
    platform: Literal["Google Meet", "Microsoft Teams"]
    confirmed: Literal[True]


class Review(BaseModel):
    action: Literal["accept", "resolve", "close"]
    owner: Identifier = "Sales team"
    feedback: str = Field(default="", max_length=500)


class CaptureResult(BaseModel):
    lead: dict
    duplicate: bool
    error: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    if PUBLIC_DEMO:
        if len(DEMO_KEY) < 24 or not os.getenv("GEMINI_API_KEY"):
            raise RuntimeError("Hosted mode requires GEMINI_API_KEY and a private demo access key of at least 24 characters.")
        origins = [urlsplit(origin) for origin in CONFIGURED_ORIGINS]
        if not origins or any(origin.scheme != "https" or not origin.hostname or origin.username
                              or origin.path or origin.query or origin.fragment for origin in origins):
            raise RuntimeError("Hosted mode requires explicit HTTPS frontend origins in CORS_ORIGINS.")
    if RAILWAY:
        if (DB.as_posix() != "/persist/leadpilot.db"
                or os.getenv("RAILWAY_VOLUME_MOUNT_PATH") != "/persist"
                or not DB.parent.is_dir()):
            raise RuntimeError("Mount a Railway volume at /persist and set DATABASE_PATH=/persist/leadpilot.db.")
    try:
        initialize()
    except (OSError, sqlite3.Error) as exc:
        raise RuntimeError("Could not initialize SQLite. Check DATABASE_PATH and volume permissions.") from exc
    yield


app = FastAPI(
    title="LeadPilot AI — Agentic Sales Automation & Lead Intelligence Platform",
    description="Multi-channel lead qualification, scoring, CRM, consultation booking, and human review.",
    lifespan=lifespan,
)
app.add_middleware(RequestSizeLimit)
app.add_middleware(CORSMiddleware, allow_origins=CONFIGURED_ORIGINS or [
    "http://localhost:5173", "http://127.0.0.1:5173",
], allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
api = APIRouter(dependencies=[Depends(require_demo_access)])


@app.exception_handler(LookupError)
@app.exception_handler(ValueError)
async def domain_error(request: Request, exc: Exception):
    return JSONResponse({"detail": str(exc)}, status_code=404 if isinstance(exc, LookupError) else 409)


@app.exception_handler(sqlite3.OperationalError)
async def storage_error(request: Request, exc: sqlite3.OperationalError):
    return JSONResponse(
        {"detail": "CRM storage is temporarily unavailable. Retry with the same event ID."},
        status_code=503, headers={"Retry-After": "2"},
    )


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse("/docs")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": MODEL, "demo_access_required": PUBLIC_DEMO}


@api.post("/webhook/instagram", response_model=CaptureResult)
def instagram(body: Instagram):
    return process({"source": "instagram", **body.model_dump()})


@api.post("/webhook/website", response_model=CaptureResult)
def website(body: Website):
    e = body.model_dump()
    return process(dict(e, source="website", event_id=e.pop("submission_id"), name=e.pop("full_name"),
                        message=e.pop("enquiry")))


@api.post("/leads/{lead_id}/reply", response_model=CaptureResult)
def reply(lead_id: int, body: Reply):
    return process(dict(body.model_dump(), source="reply", lead_id=lead_id,
                        event_id=f"{lead_id}:{body.event_id}"))


@api.post("/leads/{lead_id}/timeout", response_model=CaptureResult)
def timeout(lead_id: int):
    return process({"source": "timeout", "lead_id": lead_id, "event_id": uuid4().hex,
                    "message": "Customer reply timed out."})


@api.get("/leads")
def leads(source: str = "", classification: str = "", status: str = "", search: str = "") -> list[dict]:
    with connect() as db:
        items = [lead(db, row[0]) for row in db.execute("SELECT id FROM leads ORDER BY updated_at DESC,id DESC")]
    return [x for x in items if (not source or x["source"] == source)
            and (not classification or x["assessment"].get("classification") == classification)
            and (not status or x["status"] == status)
            and search.casefold() in " ".join(str(x[k] or "") for k in ("name", "username", "email", "phone")).casefold()]


@api.get("/leads/{lead_id}")
def details(lead_id: int) -> dict:
    with connect() as db:
        return lead(db, lead_id, True)


@api.get("/dashboard/stats")
def stats() -> dict:
    items = leads()
    with connect() as db:
        return {
            "total": len(items),
            "distribution": {key: sum(x["assessment"].get("classification") == key for x in items)
                             for key in ("Hot", "Warm", "Cold")},
            "sources": {key: sum(x["source"] == key for x in items) for key in ("instagram", "website")},
            "booked": db.execute("SELECT count(*) FROM appointments").fetchone()[0],
            "reviews": sum(x["status"] == "Human Review" for x in items),
            "recent": items[:6],
            "activities": rows(db, "SELECT * FROM activities ORDER BY id DESC LIMIT 8"),
        }


@api.get("/appointments/slots")
def slots() -> dict:
    with connect() as db:
        return {"slots": available_slots(db), "appointments": rows(db, """
            SELECT a.*,l.name,l.username,l.email FROM appointments a JOIN leads l ON l.id=a.lead_id
            WHERE replace(substr(a.slot,1,19),'T',' ') > datetime('now','+5 hours','+30 minutes') ORDER BY a.slot
        """)}


@api.post("/appointments/confirm")
def confirm(body: Booking) -> dict:
    with connect(write=True) as db:
        return book(db, body.lead_id, body.slot, body.platform)


@api.post("/leads/{lead_id}/review")
def review(lead_id: int, body: Review) -> dict:
    with connect(write=True) as db:
        if lead(db, lead_id)["status"] != "Human Review":
            raise ValueError("This lead is not awaiting human review.")
        db.execute("UPDATE leads SET owner=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (body.owner, lead_id))
        if body.action in {"resolve", "close"}:
            transition(db, lead_id, "Closed")
        activity(db, lead_id, "Review", f"{body.action.capitalize()}. " +
                 ("Reviewer feedback recorded." if body.feedback else ""))
        if body.feedback:
            db.execute("""INSERT INTO messages(lead_id,type,content,delivery,action_key)
                          VALUES(?,'review_note',?,'Internal',?)""", (lead_id, body.feedback, uuid4().hex))
        return lead(db, lead_id, True)


@api.get("/errors")
def error_list() -> list[dict]:
    with connect() as db:
        return rows(db, "SELECT * FROM error_queue ORDER BY id DESC")


@api.post("/errors/{error_id}/retry", response_model=CaptureResult)
def retry_error(error_id: int):
    with connect(write=True) as db:
        error = db.execute("SELECT * FROM error_queue WHERE id=?", (error_id,)).fetchone()
        if not error:
            raise LookupError("Error record not found.")
        item = lead(db, error["lead_id"], True)
        if (error["status"] != "Pending" or error["retries"] >= 3
                or item["status"] != "Human Review" or item["opt_out"]):
            raise ValueError("This operation is no longer eligible for recovery.")
        customer = [m for m in item["messages"] if m["type"] == "customer"]
        if not customer:
            raise ValueError("No customer message is available to retry.")
        transition(db, item["id"], "Qualifying")
        state = graph.invoke({"db": db, "version": os.getenv("PROMPT_VERSION", "v2"), "event": {
            "source": "recovery", "event_id": uuid4().hex, "lead_id": item["id"],
            "message": customer[-1]["content"]}})
        db.execute("UPDATE error_queue SET status=?, retries=retries+1 WHERE id=?",
                   (("Exhausted" if error["retries"] == 2 else "Pending") if state.get("error") else "Recovered", error_id))
        return {"lead": lead(db, item["id"], True), "duplicate": False, "error": state.get("error")}


@api.get("/evaluation/results")
def evaluation() -> dict:
    path = ROOT / "data" / "evaluation_results.json"
    if not path.exists():
        raise HTTPException(404, "Run python evaluate.py with Gemini credentials to generate results.")
    return json.loads(path.read_text(encoding="utf-8"))


app.include_router(api)
