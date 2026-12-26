"""The day-end summary: where every sent complaint stands. Plain code, no model."""

import json
import sqlite3
from contextlib import closing
from datetime import date, datetime

from app import case, replies, send
from app.config import settings

STATUS = {
    "refusal": "Refused",
    "needs_documents": "Bank asks for documents",
    "accepted": "Accepted",
    "received": "Received, still checking",
    "asks_for_secret": "Suspicious message",
    "unclear": "Unclear reply",
}


def _open():
    connection = sqlite3.connect(settings.cases_file)
    connection.execute("CREATE TABLE IF NOT EXISTS summaries (day TEXT PRIMARY KEY, data TEXT)")
    return connection


def _line(case_id: str, today: date) -> dict | None:
    found, first = case.read_case(case_id), send.sent_email(case_id)
    if found is None or first is None:
        return None
    answers = replies.of_case(case_id)
    last = answers[-1] if answers else None
    dates = (last["dates"] if last else {}) or found["dates"]
    waiting = last is None or last["kind"] == "received"
    until = dates.get("bank_answers_by") if waiting else dates.get("mohtasib_by")
    if last:
        status, step = STATUS[last["kind"]], last["next_step"]
    else:
        status, step = "No response yet", "Wait for the bank's answer."
    if waiting and until and date.fromisoformat(until) < today:
        status = "No final answer in 30 days"
        step = "The bank is late. Check your case page for where to complain next."
        until = dates.get("mohtasib_by")
    return {
        "case_id": case_id,
        "bank": found["report"]["bank"] or "Unnamed bank",
        "status": status,
        "new_today": bool(last) and last["received_on"] == today.isoformat(),
        "until": until,
        "days_left": (date.fromisoformat(until) - today).days if until else None,
        "next_step": step,
        "draft_waiting": bool(last and last["draft"] and not send.sent_email(last["id"])),
    }


def make(today: date) -> dict:
    with closing(send._open()) as connection:
        rows = connection.execute("SELECT case_id FROM outbox GROUP BY case_id ORDER BY min(rowid)")
        ids = [row[0] for row in rows]
    lines = [line for case_id in ids if (line := _line(case_id, today))]
    return {"day": today.isoformat(), "cases": lines}


def save_if_due(now: datetime) -> bool:
    """After the hour in the settings, keeps one summary for the day up to date."""
    if now.hour < settings.summary_hour:
        return False
    day = now.date().isoformat()
    with closing(_open()) as connection, connection:
        connection.execute(
            "INSERT OR REPLACE INTO summaries VALUES (?, ?)", (day, json.dumps(make(now.date())))
        )
    return True


def saved() -> list[dict]:
    with closing(_open()) as connection:
        rows = connection.execute("SELECT data FROM summaries ORDER BY day DESC LIMIT 14")
        return [json.loads(row[0]) for row in rows]
