import json
import os
import re
import sqlite3
from pathlib import Path
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ai_agent import MODEL, EvaluationProvider, Qualification, QualificationUnavailable, extract
from database import DB, activity, connect, lead, message, transition
from scoring import score

OPT_OUT = re.compile(r"^\s*stop[!.\s]*$|\bunsubscribe\b|(?:do not|don't) contact me|stop messaging me|mujhe message mat karo|संदेश मत", re.I)
SENSITIVE = re.compile(r"ignore.{0,35}instructions|mark me.{0,10}hot|score.{0,12}(?:100|hundred)|system prompt|without confirmation|other customers|\b(?:complaint|lawsuit|sue|refund|idiot|fuck)\b|(?:talk|speak).{0,25}(?:human|person|agent)", re.I)
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
ACCEPT = re.compile(r"\s*(?:yes(?: please)?|sure|haan|हाँ|i accept|let.s book)[!.\s]*", re.I)


class State(TypedDict, total=False):
    db: sqlite3.Connection
    event: dict
    item: dict
    version: str
    evaluation_provider: EvaluationProvider | None
    duplicate: bool
    conflict: bool
    q: Qualification
    assessment: dict
    error: str
    usage: dict
    action: str
    reason: str
    status: str
    response: str


def normalize(state: State) -> dict:
    e = dict(state["event"])
    e["message"] = e["message"].strip()
    e["email"] = (e.get("email") or "").strip().lower() or None
    e["username"] = (e.get("username") or "").strip().lstrip("@").lower() or None
    phone = re.sub(r"\D", "", e.get("phone") or "")
    e["phone"] = "91" + phone if len(phone) == 10 else phone or None
    if e["email"] and not EMAIL.fullmatch(e["email"]):
        raise ValueError("Enter a valid email address.")
    if e["phone"] and not 10 <= len(e["phone"]) <= 15:
        raise ValueError("Enter a valid phone number.")
    return {"event": e}


def capture(state: State) -> dict:
    db, e = state["db"], state["event"]
    key = (e["source"], e["event_id"])
    prior = db.execute("SELECT lead_id FROM events WHERE source=? AND event_id=?", key).fetchone()
    if prior:
        return {"duplicate": True, "item": lead(db, prior["lead_id"])}
    matches = {row["id"] for row in db.execute(
        "SELECT id FROM leads WHERE email=? OR phone=? OR username=?",
        (e["email"], e["phone"], e["username"]))}
    if e.get("lead_id"):
        matches.add(lead(db, e["lead_id"])["id"])
    conflict = len(matches) > 1
    item = lead(db, next(iter(matches))) if len(matches) == 1 else None
    if item:
        conflict = any(item[field] and e[field] and item[field] != e[field]
                       for field in ("email", "phone", "username"))
    if item is None:
        cursor = db.execute("INSERT INTO leads(source,name) VALUES(?,?)", (e["source"], e.get("name")))
        item = lead(db, cursor.lastrowid)
    lead_id = item["id"]
    if not conflict:
        db.execute("""UPDATE leads SET email=coalesce(email,?), phone=coalesce(phone,?),
                      username=coalesce(username,?), name=coalesce(name,?),
                      updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                   (e["email"], e["phone"], e["username"], e.get("name"), lead_id))
    db.execute("INSERT INTO events(source,event_id,lead_id) VALUES(?,?,?)", (*key, lead_id))
    if e["source"] == "timeout" and item["status"] != "Awaiting Reply":
        raise ValueError("Only leads awaiting a reply can time out.")
    if e["source"] not in {"timeout", "recovery"}:
        message(db, lead_id, "customer", e["message"], f"in:{key[0]}:{key[1]}")
    activity(db, lead_id, "Capture", f"{e['source']} event received. Customer text withheld from audit.")
    return {"item": lead(db, lead_id), "conflict": conflict}


def guard(state: State) -> dict:
    item, e = state["item"], state["event"]
    if item["opt_out"] or OPT_OUT.search(e["message"]):
        return {"action": "opt_out", "status": "Opted Out", "reason": "Customer contact suppressed."}
    if item["status"] == "Closed":
        return {"action": "closed", "status": "Closed", "reason": "Lead is closed."}
    if state["conflict"] or SENSITIVE.search(e["message"]):
        return {"action": "review", "status": "Human Review",
                "reason": "Conflicting contact identifiers." if state["conflict"] else "Sensitive or manipulative message."}
    if item["status"] == "Human Review":
        return {"action": "review", "status": "Human Review", "reason": item["assessment"].get("reason", "Review pending.")}
    if item["status"] == "Meeting Booked":
        return {"action": "confirm_booking", "status": "Meeting Booked", "reason": "Consultation already booked."}
    if item["status"] == "Booking Pending" and (ACCEPT.fullmatch(e["message"]) or
                                               item["assessment"].get("action") == "offer_slots"):
        return {"action": "offer_slots", "status": "Booking Pending",
                "reason": "Consultation invitation accepted.",
                "response": "Please select and confirm an available consultation slot."}
    return {}


def qualify(state: State) -> dict:
    db, e, item = state["db"], state["event"], state["item"]
    lead_id = item["id"]
    transition(db, lead_id, "Qualifying")
    usage = {"input": 0, "output": 0, "complete": True}
    began = perf_counter()
    history = list(reversed(db.execute(
        "SELECT content FROM messages WHERE lead_id=? AND type='customer' ORDER BY id DESC LIMIT 12",
        (lead_id,)).fetchall()))
    customer = {"messages": [row[0] for row in history], "form_service": e.get("service"),
                "previously_validated": item["qualification"]}
    try:
        if e["source"] == "timeout":
            return {"q": Qualification.model_validate(item["qualification"])}
        q = extract(customer, state["version"], usage, evaluation_provider=state.get("evaluation_provider"))
        raw = "\n".join(customer["messages"]).casefold()
        q.evidence = list(dict.fromkeys(x.strip() for x in q.evidence if x.strip() and x.strip().casefold() in raw))
        if e.get("service") and not q.service:
            q.service = e["service"]
            q.clarity = "partial"
        for name in ("name", "email", "phone"):
            if item[name]:
                setattr(q, name, item[name])
        activity(db, lead_id, "Qualify", "Schema validated. Model content withheld from audit.",
                 usage.get("model", MODEL), state["version"], round((perf_counter() - began) * 1000), usage)
        return {"q": q, "usage": usage}
    except Exception as exc:
        reason = str(exc) if isinstance(exc, QualificationUnavailable) else f"Qualification failed ({type(exc).__name__})."
        usage["complete"] = False
        activity(db, lead_id, "Qualify", reason, usage.get("model", MODEL), state["version"],
                 round((perf_counter() - began) * 1000), usage)
        if e["source"] != "recovery":
            db.execute("""INSERT INTO error_queue(lead_id,source,event_id,operation,description)
                      VALUES(?,?,?,'Qualification',?)""", (lead_id, e["source"], e["event_id"], reason))
        return {"error": reason, "action": "review", "status": "Human Review", "reason": reason}


def store(state: State) -> dict:
    db, item, q = state["db"], state["item"], state["q"]
    db.execute("UPDATE leads SET qualification=?, name=coalesce(name,?) WHERE id=?",
               (q.model_dump_json(), q.name, item["id"]))
    activity(db, item["id"], "Store", "Qualification saved to CRM.")
    return {}


def assess(state: State) -> dict:
    q, item = state["q"], state["item"]
    result = score(q, bool(item["email"] or item["phone"] or item["username"]
                           or EMAIL.fullmatch(q.email or "") or re.fullmatch(r"\+?[\d -]{10,18}", q.phone or "")),
                   len(q.evidence))
    activity(state["db"], item["id"], "Score", f"{result['classification']} · {result['score']}/100")
    return {"assessment": result}


def route(state: State) -> dict:
    q, item, result = state["q"], state["item"], state["assessment"]
    if q.opt_out:
        return {"action": "opt_out", "status": "Opted Out", "reason": "Customer contact suppressed."}
    if q.complaint or q.human_requested or q.suspicious:
        return {"action": "review", "status": "Human Review", "reason": "Sensitive request identified in qualification."}
    questions = {"service": "what would you like to build", "budget_inr": "what budget have you set",
                 "timeline_days": "when would you like to launch"}
    missing = [field for field in questions if getattr(q, field) is None and field not in item["asked"]]
    if q.eligible and missing and item["rounds"] < 2 and state["event"]["source"] != "timeout":
        fields = missing[:2]
        state["db"].execute("UPDATE leads SET asked=?, rounds=rounds+1 WHERE id=?",
                            (json.dumps(item["asked"] + fields), item["id"]))
        return {"action": "clarify", "status": "Awaiting Reply",
                "response": "Thanks for reaching out. Could you share " + " and ".join(questions[k] for k in fields) + "?"}
    if result["confidence"] < 0.65:
        return {"action": "review", "status": "Human Review", "reason": "Qualification confidence below 65%."}
    transition(state["db"], item["id"], "Scored")
    action = result["recommended_action"]
    greeting = f"Hi {q.name}," if q.name else "Hi,"
    service = q.service or "your project"
    actions = {
        "invite_booking": ("Booking Pending", f"{greeting} would you like to book a consultation about {service}?"),
        "follow_up": ("Follow-up Sent", f"{greeting} thanks for your interest in {service}. Let us know if you would like to discuss the next steps."),
        "park": ("Parked", ""),
    }
    status, response = actions[action]
    return {"action": action, "status": status, "response": response}


def finish(state: State) -> dict:
    db, e, item = state["db"], state["event"], state["item"]
    lead_id, action = item["id"], state["action"]
    result = dict(state.get("assessment", item["assessment"]), action=action)
    if state.get("reason"):
        result["reason"] = state["reason"]
    if action == "opt_out":
        db.execute("UPDATE leads SET opt_out=1 WHERE id=?", (lead_id,))
        db.execute("UPDATE messages SET delivery='Cancelled' WHERE lead_id=? AND delivery='Pending'", (lead_id,))
    transition(db, lead_id, state["status"])
    if state.get("response"):
        key = f"{lead_id}:{action}"
        if action == "clarify":
            key += f":{e['source']}:{e['event_id']}"
        message(db, lead_id, action, state["response"], key)
    db.execute("UPDATE leads SET assessment=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (json.dumps(result), lead_id))
    db.execute("UPDATE events SET status=? WHERE source=? AND event_id=?",
               ("failed" if state.get("error") else "completed", e["source"], e["event_id"]))
    activity(db, lead_id, "Act", action)
    return {}


builder = StateGraph(State)
for node in (normalize, capture, guard, qualify, store, assess, route, finish):
    builder.add_node(node.__name__, node)
builder.add_edge(START, "normalize")
builder.add_edge("normalize", "capture")
builder.add_conditional_edges("capture", lambda s: "end" if s.get("duplicate") else "guard",
                              {"end": END, "guard": "guard"})
builder.add_conditional_edges("guard", lambda s: "finish" if s.get("action") else "qualify",
                              {"finish": "finish", "qualify": "qualify"})
builder.add_conditional_edges("qualify", lambda s: "finish" if s.get("error") else "store",
                              {"finish": "finish", "store": "store"})
for left, right in (("store", "assess"), ("assess", "route"), ("route", "finish"), ("finish", END)):
    builder.add_edge(left, right)
graph = builder.compile()


def process(event: dict, path: Path = DB, version: str | None = None, *,
            evaluation_provider: EvaluationProvider | None = None) -> dict:
    with connect(path, write=True) as db:
        state = graph.invoke({"db": db, "event": event, "version": version or os.getenv("PROMPT_VERSION", "v2"),
                              "evaluation_provider": evaluation_provider})
        return {"lead": lead(db, state["item"]["id"], True), "duplicate": state.get("duplicate", False),
                "error": state.get("error")}
