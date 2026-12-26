"""Sends the letter after the customer's yes, and prepares the WhatsApp link.

The model has no part in this. It cannot send, and it cannot choose a recipient.
"""

import json
import re
import smtplib
import sqlite3
from contextlib import closing
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid
from urllib.parse import quote

from pydantic import BaseModel, Field

from app import case
from app.config import settings
from app.redact import redact

# The only possible recipients. All of them end in the fake inbox on this computer.
# Real addresses may come only from banks.json, after a person has checked them.
TEST_BANK = "complaints@fake-bank.test"
TEST_MOHTASIB = "complaints@fake-mohtasib.test"
TEST_STATE_BANK = "complaints@fake-state-bank.test"
APP = "app@fraud-first-aid.test"
BLANK = re.compile(r"\[(your [^\]]*|date|name of your bank)\]")


class SendRefused(Exception):
    """The message is a short code that the website explains."""


class Approval(BaseModel):
    """Exactly what the customer saw when they said yes."""

    to: str = Field(max_length=200)
    reply_to: str = Field(max_length=200, pattern=r"^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$")
    letter: str = Field(min_length=50, max_length=10_000)
    reply_id: str | None = None  # set when it answers a bank's reply


def _open():
    connection = sqlite3.connect(settings.cases_file)
    # key: the case id for the first letter, the reply id for a later message
    connection.execute(
        "CREATE TABLE IF NOT EXISTS outbox (key TEXT PRIMARY KEY, case_id TEXT, data TEXT)"
    )
    return connection


def _one(where: str, *values: str) -> dict | None:
    with closing(_open()) as connection:
        row = connection.execute(
            f"SELECT case_id, data FROM outbox WHERE {where} ORDER BY rowid DESC LIMIT 1", values
        ).fetchone()
    return {"case_id": row[0], **json.loads(row[1])} if row else None


def sent_email(key: str) -> dict | None:
    return _one("key = ?", key)


def find_by_message_id(message_id: str) -> dict | None:
    return _one("json_extract(data, '$.message_id') = ?", message_id)


def last_email_to(address: str) -> dict | None:
    return _one("json_extract(data, '$.to') = ?", address)


def send_email(case_id: str, approval: Approval, allowed_to: str = TEST_BANK) -> dict:
    if approval.to != allowed_to:
        raise SendRefused("WRONG_RECIPIENT")
    if BLANK.search(approval.letter):
        raise SendRefused("BLANKS_LEFT")
    if redact(approval.letter) != approval.letter:
        # Do not change it silently: they approved this text, not another one.
        raise SendRefused("SECRET_FOUND")

    key = approval.reply_id or case_id
    message = EmailMessage()
    message["From"] = f"Fraud First Aid <{APP}>"
    message["Reply-To"] = approval.reply_to
    message["To"] = approval.to
    message["Subject"] = "Complaint about money taken from my account by fraud"
    message["Message-ID"] = make_msgid(domain="fraud-first-aid.test")
    message.set_content(approval.letter)
    record = {
        "status": "unsure",  # until the inbox confirms it
        "to": approval.to,
        "letter": approval.letter,
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "message_id": message["Message-ID"],
    }
    try:
        server = smtplib.SMTP("127.0.0.1", settings.smtp_port, timeout=10)
    except OSError:
        raise SendRefused("INBOX_OFF") from None  # nothing was sent, so try again
    with server, closing(_open()) as connection:
        # Written before sending: a double click cannot send it twice.
        try:
            with connection:
                connection.execute(
                    "INSERT INTO outbox VALUES (?, ?, ?)", (key, case_id, json.dumps(record))
                )
        except sqlite3.IntegrityError:
            raise SendRefused("ALREADY_SENT") from None
        server.send_message(message)
        record["status"] = "sent"
        with connection:
            connection.execute(
                "UPDATE outbox SET data = ? WHERE key = ?", (json.dumps(record), key),
            )
    return record


def whatsapp_link(report: dict) -> str:
    """Opens WhatsApp with a short message. The customer picks the chat and sends.

    The full story stays out, because a link can end up in the browser history.
    """
    lines = [f"Hello, I am a customer of {report['bank'].strip() or 'your bank'}."]
    if report["reported_on"]:
        lines.append(f"I reported fraud on my account on {report['reported_on']}.")
    else:
        lines.append("I want to report fraud on my account.")
    lines.append(
        "Please block my cards and digital banking, and give me my complaint number."
    )
    number = case.checked_detail(report["bank"], "whatsapp") or ""
    return f"https://wa.me/{number}?text={quote(' '.join(lines))}"
