"""Day-end summary tests."""

from datetime import date, datetime

from app import fake_bank, summary
from tests.test_replies import bank, reading  # noqa: F401
from tests.test_send import case_id, client, inbox, press_send  # noqa: F401


def test_no_response(case_id, inbox):  # noqa: F811
    press_send(case_id)
    [line] = summary.make(date.today())["cases"]
    assert line["status"] == "No response yet" and not line["new_today"]


def test_refusal(bank):  # noqa: F811
    bank(fake_bank.REPLIES["refusal"], reading("refusal"))
    [line] = summary.make(date.today())["cases"]
    assert line["status"] == "Refused" and line["new_today"] and line["draft_waiting"]
    assert line["days_left"] == 30


def test_unsent_cases_are_left_out(case_id):  # noqa: F811
    assert summary.make(date.today())["cases"] == []


def test_one_summary_a_day_that_stays_up_to_date(case_id, inbox, monkeypatch):  # noqa: F811
    monkeypatch.setattr(summary.settings, "summary_hour", 18)
    assert not summary.save_if_due(datetime(2026, 1, 1, 17, 59))
    assert summary.save_if_due(datetime(2026, 1, 1, 18, 0))
    press_send(case_id)
    assert summary.save_if_due(datetime(2026, 1, 1, 23, 0))
    [day] = client.get("/summaries").json()["saved"]
    assert day["day"] == "2026-01-01" and len(day["cases"]) == 1
