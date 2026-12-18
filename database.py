import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ai_agent import ROOT

IST = timezone(timedelta(hours=5, minutes=30))
DB = ROOT / (os.getenv("DATABASE_PATH") or "leadpilot.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, username TEXT COLLATE NOCASE UNIQUE,
 name TEXT, email TEXT COLLATE NOCASE UNIQUE, phone TEXT UNIQUE,
 qualification TEXT NOT NULL DEFAULT '{}', assessment TEXT NOT NULL DEFAULT '{}',
 status TEXT NOT NULL DEFAULT 'New', owner TEXT, opt_out INTEGER NOT NULL DEFAULT 0,
 asked TEXT NOT NULL DEFAULT '[]', rounds INTEGER NOT NULL DEFAULT 0,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS events (
 source TEXT, event_id TEXT, lead_id INTEGER REFERENCES leads(id),
 status TEXT NOT NULL DEFAULT 'processing', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(source, event_id)
);
CREATE TABLE IF NOT EXISTS activities (
 id INTEGER PRIMARY KEY, lead_id INTEGER NOT NULL REFERENCES leads(id),
 type TEXT NOT NULL, detail TEXT, model TEXT, prompt TEXT, latency_ms REAL,
 usage TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages (
 id INTEGER PRIMARY KEY, lead_id INTEGER NOT NULL REFERENCES leads(id),
 type TEXT NOT NULL, content TEXT NOT NULL, delivery TEXT NOT NULL,
 action_key TEXT NOT NULL UNIQUE, retries INTEGER DEFAULT 0,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS appointments (
 id INTEGER PRIMARY KEY, lead_id INTEGER NOT NULL REFERENCES leads(id) UNIQUE,
 slot TEXT NOT NULL UNIQUE, platform TEXT NOT NULL, status TEXT DEFAULT 'Simulated booking',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS error_queue (
 id INTEGER PRIMARY KEY, lead_id INTEGER REFERENCES leads(id),
 source TEXT, event_id TEXT, operation TEXT, description TEXT,
 retries INTEGER DEFAULT 0, status TEXT DEFAULT 'Pending',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS activities_lead ON activities(lead_id);
CREATE INDEX IF NOT EXISTS messages_lead ON messages(lead_id);
CREATE INDEX IF NOT EXISTS errors_status ON error_queue(status);
"""

TRANSITIONS = {
    "New": {"Qualifying", "Human Review"},
    "Qualifying": {"Awaiting Reply", "Scored", "Human Review"},
    "Scored": {"Booking Pending", "Follow-up Sent", "Parked", "Human Review"},
    "Booking Pending": {"Meeting Booked", "Qualifying", "Human Review"},
    "Meeting Booked": {"Human Review"},
    "Awaiting Reply": {"Qualifying", "Human Review"},
    "Follow-up Sent": {"Qualifying", "Human Review"},
    "Parked": {"Qualifying", "Human Review"},
    "Human Review": {"Qualifying", "Closed"},
    "Closed": set(),
    "Opted Out": set(),
}


def initialize(path: Path = DB) -> None:
    with connect(path) as db:
        db.executescript(SCHEMA)


@contextmanager
def connect(path: Path = DB, write: bool = False):
    db = sqlite3.connect(path, timeout=60)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def rows(db: sqlite3.Connection, sql: str, args: tuple = ()) -> list[dict]:
    return [dict(row) for row in db.execute(sql, args)]


def lead(db: sqlite3.Connection, lead_id: int, detailed: bool = False) -> dict:
    row = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if not row:
        raise LookupError("Lead not found.")
    item = dict(row)
    for field in ("qualification", "assessment", "asked"):
        item[field] = json.loads(item[field])
    if detailed:
        for table in ("messages", "activities", "appointments"):
            item[table] = rows(db, f"SELECT * FROM {table} WHERE lead_id=? ORDER BY id", (lead_id,))
    return item


def activity(db: sqlite3.Connection, lead_id: int, kind: str, detail: str,
             model: str | None = None, prompt: str | None = None,
             elapsed: float | None = None, usage: dict | None = None) -> None:
    db.execute("""INSERT INTO activities(lead_id,type,detail,model,prompt,latency_ms,usage)
                  VALUES(?,?,?,?,?,?,?)""",
               (lead_id, kind, detail, model, prompt, elapsed, json.dumps(usage) if usage else None))


def transition(db: sqlite3.Connection, lead_id: int, status: str) -> None:
    current = lead(db, lead_id)["status"]
    if current == status:
        return
    if status != "Opted Out" and status not in TRANSITIONS[current]:
        raise ValueError(f"Cannot move from {current} to {status}.")
    db.execute("UPDATE leads SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, lead_id))
    activity(db, lead_id, "Status", f"{current} → {status}")


def message(db: sqlite3.Connection, lead_id: int, kind: str, body: str, key: str) -> bool:
    if kind != "customer" and lead(db, lead_id)["opt_out"]:
        return False
    result = db.execute("""INSERT INTO messages(lead_id,type,content,delivery,action_key)
                           VALUES(?,?,?,?,?) ON CONFLICT(action_key) DO NOTHING""",
                        (lead_id, kind, body, "Received" if kind == "customer" else "Simulated", key))
    return result.rowcount == 1


def available_slots(db: sqlite3.Connection) -> list[str]:
    now = datetime.now(IST)
    booked = {row[0] for row in db.execute("SELECT slot FROM appointments")}
    days = [now + timedelta(days=offset) for offset in range(1, 8)]
    slots = [day.replace(hour=hour, minute=0, second=0, microsecond=0).isoformat()
             for day in days if day.weekday() < 5 for hour in (10, 14, 16)]
    return [slot for slot in slots if slot not in booked]


def book(db: sqlite3.Connection, lead_id: int, slot: str, platform: str) -> dict:
    item = lead(db, lead_id, True)
    if item["opt_out"]:
        raise ValueError("This customer has opted out.")
    if item["appointments"]:
        existing = item["appointments"][0]
        if existing["slot"] == slot and existing["platform"] == platform:
            return item
        raise ValueError("This lead already has a consultation.")
    if item["status"] != "Booking Pending" or item["assessment"].get("action") != "offer_slots":
        raise ValueError("The customer must first accept the consultation invitation.")
    if slot not in available_slots(db):
        raise ValueError("This slot is no longer available.")
    db.execute("INSERT INTO appointments(lead_id,slot,platform) VALUES(?,?,?)", (lead_id, slot, platform))
    transition(db, lead_id, "Meeting Booked")
    item["assessment"]["action"] = "confirm_booking"
    db.execute("UPDATE leads SET assessment=? WHERE id=?", (json.dumps(item["assessment"]), lead_id))
    message(db, lead_id, "booking", f"Simulated confirmation: {platform}, {slot} (IST).", f"book:{lead_id}")
    return lead(db, lead_id, True)
