"""Sending tests with a real fake inbox on a free port."""

import socket
from email import message_from_bytes, policy
from urllib.parse import unquote

import pytest
from aiosmtpd.controller import Controller
from fastapi.testclient import TestClient

from app import case, main, send
from app.fake_inbox import Inbox

LETTER = "Dear Sir or Madam, money was taken from my account. Yours faithfully, Test Person"
REPORT = {"bank": "HBL", "bank_type": "bank", "what_happened": "Money was taken.", "reported_on": None}
client = TestClient(main.app)


@pytest.fixture
def case_id(monkeypatch, tmp_path):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    monkeypatch.setattr(case.settings, "cases_file", tmp_path / "cases.db")
    monkeypatch.setattr(case.settings, "inbox_folder", tmp_path / "inbox")
    monkeypatch.setattr(case.settings, "smtp_port", port)
    return case.save_case({"report": REPORT, "letter": LETTER, "dates": {}, "next_step": ""})


@pytest.fixture
def inbox(case_id, tmp_path):
    server = Controller(Inbox(), hostname="127.0.0.1", port=case.settings.smtp_port)
    server.start()
    yield lambda: list((tmp_path / "inbox").glob("*.eml"))
    server.stop()


def press_send(case_id, **changes):
    body = {"to": send.TEST_BANK, "reply_to": "me@example.com", "letter": LETTER} | changes
    return client.post(f"/cases/{case_id}/send", json=body)


def test_sends_exactly_the_approved_text_once(case_id, inbox):
    assert press_send(case_id).json()["status"] == "sent"
    again = press_send(case_id)
    assert (again.status_code, again.json()["detail"]) == (409, "ALREADY_SENT")
    [file] = inbox()
    email = message_from_bytes(file.read_bytes(), policy=policy.default)
    assert email.get_content().strip() == LETTER
    assert email["To"] == send.TEST_BANK and email["Reply-To"] == "me@example.com"
    assert client.get(f"/cases/{case_id}").json()["email"]["status"] == "sent"


@pytest.mark.parametrize("changes, code", [
    ({"to": "someone@real-bank.com"}, "WRONG_RECIPIENT"),
    ({"letter": LETTER + " [your name]"}, "BLANKS_LEFT"),
    ({"letter": LETTER + " my PIN is 4821"}, "SECRET_FOUND"),
])  # fmt: skip
def test_refuses_and_sends_nothing(case_id, inbox, changes, code):
    assert press_send(case_id, **changes).json()["detail"] == code
    assert inbox() == [] and send.sent_email(case_id) is None


def test_bad_reply_address(case_id, inbox):
    assert press_send(case_id, reply_to="a@b.com\nBcc: x@y.com").status_code == 422
    assert inbox() == []


def test_inbox_off_can_be_tried_again(case_id):
    assert press_send(case_id).json()["detail"] == "INBOX_OFF"
    assert send.sent_email(case_id) is None


def test_opening_a_case_sends_nothing(case_id, inbox):
    assert client.get(f"/cases/{case_id}").json()["email"] is None
    assert inbox() == []


def test_whatsapp_link_has_no_unchecked_number():
    link = send.whatsapp_link(REPORT)
    assert link.startswith("https://wa.me/?text=")
    assert "I want to report fraud" in unquote(link)
