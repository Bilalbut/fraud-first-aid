"""The parts of a case that plain code decides: dates, contacts, letter, storage."""

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.config import settings

TO_CHECK = "TO CHECK"


class Report(BaseModel):
    """What the person fills in."""

    what_happened: str = Field(min_length=10, max_length=3000)
    bank: str = Field(default="", max_length=80)
    bank_type: Literal["bank", "microfinance_bank", "emi", "unsure"] = "unsure"
    occurred_on: date | None = None
    reported_on: date | None = None
    language: Literal["en", "ur"] = "en"

    @model_validator(mode="after")
    def dates_make_sense(self):
        for day in (self.occurred_on, self.reported_on):
            if day and day > date.today():
                raise ValueError("a date is in the future")
        if self.occurred_on and self.reported_on and self.reported_on < self.occurred_on:
            raise ValueError("reported before it happened")
        return self


def deadlines(report: Report) -> dict:
    """30 days for the bank, then 30 more for the Banking Mohtasib (banks only)."""
    if not report.reported_on or report.bank_type not in ("bank", "microfinance_bank"):
        return {}
    answer_by = report.reported_on + timedelta(days=30)
    dates = {"bank_answers_by": answer_by.isoformat()}
    if report.bank_type == "bank":
        dates["mohtasib_by"] = (answer_by + timedelta(days=30)).isoformat()
    return dates


def checked_detail(name: str, detail: str) -> str | None:
    """A contact counts only if we know where and when it was checked."""
    for bank in json.loads(settings.banks_file.read_text(encoding="utf-8")):
        if name.strip().lower() == bank["name"].lower():
            if bank["source_url"] and bank["checked_on"]:
                return bank[detail]
    return None


def bank_contact(name: str) -> str:
    return checked_detail(name, "helpline") or TO_CHECK


def missing(report: Report) -> list[str]:
    gaps = []
    if not report.bank.strip():
        gaps.append("the name of your bank")
    if report.bank_type == "unsure":
        gaps.append("whether it is a bank, a microfinance bank or an e-money company")
    if not report.occurred_on:
        gaps.append("the date the money was taken")
    if not report.reported_on:
        gaps.append("the date you reported it to the bank")
    return gaps


def next_step(report: Report) -> str:
    if not report.reported_on:
        return "Report it to your bank now and ask for a complaint number."
    if report.bank_type == "bank":
        return (
            "Send the letter to your bank. If it does not answer in time or the answer "
            "is not satisfactory, you can go to the Banking Mohtasib. Do not go to the "
            "State Bank or a court first without advice: that can close this way."
        )
    if report.bank_type == "microfinance_bank":
        return (
            "Send the letter to your bank. If that does not solve it, complain to the "
            "State Bank of Pakistan. The Banking Mohtasib does not cover microfinance banks."
        )
    return "Send the letter to the company and ask for a complaint number and a final reply date."


def letter(report: Report, claims: list[dict]) -> str:
    """A draft to check and send. It uses the person's own words and checked rules,
    because the model added accusations that the person never made."""
    lines = [
        f"Date: {date.today().isoformat()}",
        f"To: Complaint Management Unit, {report.bank.strip() or '[name of your bank]'}",
        "Subject: Complaint about money taken from my account by fraud",
        "",
        "Dear Sir or Madam,",
        "",
        report.what_happened,
        "",
        f"Date of the event: {report.occurred_on or '[date]'}",
        f"Date I reported it: {report.reported_on or '[date]'}",
        "Complaint number: [your complaint number]",
        "",
    ]
    if claims:
        lines.append("I ask you to consider these official rules:")
        lines += [f"- {c['title']} ({c['source']}, section {c['section']})" for c in claims]
        lines.append("")
    lines += [
        "Please investigate, tell me your findings in writing, and tell me what you "
        "will do about my loss.",
        "",
        "Yours faithfully,",
        "[your name]",
    ]
    return "\n".join(lines)


def _open():
    settings.cases_file.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.cases_file)
    connection.execute("CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, data TEXT)")
    return connection


def save_case(data: dict) -> str:
    case_id = str(uuid.uuid4())  # random, because the id is the only key to a case
    with closing(_open()) as connection, connection:
        connection.execute(
            "INSERT INTO cases VALUES (?, ?)",
            (case_id, json.dumps(data, ensure_ascii=False)),
        )
    return case_id


def read_case(case_id: str) -> dict | None:
    with closing(_open()) as connection:
        row = connection.execute(
            "SELECT data FROM cases WHERE id = ?", (case_id,)
        ).fetchone()
    return json.loads(row[0]) if row else None
