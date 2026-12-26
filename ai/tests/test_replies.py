"""Reply agent tests with a scripted model. The inbox is a folder of files."""

from datetime import date
from email.message import EmailMessage

import pytest
from langchain_core.messages import AIMessage

from app import agent, case, fake_bank, replies, search, send
from tests.test_agent import RULE, SEARCH, FakeModel, call
from tests.test_send import LETTER, case_id, client, inbox, press_send  # noqa: F401

REFUSAL = fake_bank.REPLIES["refusal"]


def reading(kind, quote="we cannot accept your claim", documents=(), number="FB-20417"):
    return replies.Reading(kind=kind, quote=quote, documents=list(documents), complaint_number=number)


@pytest.fixture
def bank(monkeypatch, tmp_path, case_id, inbox):  # noqa: F811
    monkeypatch.setattr(agent.settings, "log_file", tmp_path / "steps.log")
    monkeypatch.setattr(search, "search_rules", lambda *args: [RULE])
    message_id = press_send(case_id).json()["message_id"]

    def answer(text, read, sender=send.TEST_BANK, reply_to=message_id):
        model = FakeModel([SEARCH, call("done")], None)
        chosen = agent.Choice(rule_ids=["R1"])
        model.with_structured_output = lambda schema, **_: type("S", (), {
            "invoke": lambda self, messages: {
                "raw": AIMessage(""), "parsed": read if schema is replies.Reading else chosen}})()
        for module in (agent, replies):
            monkeypatch.setattr(module, "get_chat_model", lambda **_: model)
        email = EmailMessage()
        email["From"], email["In-Reply-To"] = sender, reply_to
        email.set_content(text)
        file = tmp_path / "inbox" / "9999999999999999999.eml"
        file.write_bytes(email.as_bytes())
        replies.process(file)
        replies.process(file)  # reading it twice must change nothing
        return client.get(f"/cases/{case_id}").json()

    return answer


def test_refusal_leads_to_a_mohtasib_draft(bank):
    found = bank(REFUSAL, reading("refusal"))
    [reply] = found["replies"]
    assert reply["draft_to"] == send.TEST_MOHTASIB
    assert "Money was taken." in reply["draft"] and "Example circular" in reply["draft"]
    assert found["complaint_number"] == "FB-20417"
    assert (date.fromisoformat(found["dates"]["mohtasib_by"]) - date.today()).days == 30
    assert reply["sent"] is None  # it waits for the customer


def test_draft_is_sent_only_to_its_own_address(bank, case_id, inbox):  # noqa: F811
    reply = bank(REFUSAL, reading("refusal"))["replies"][0]
    before = len(inbox())
    assert press_send(case_id, reply_id=reply["id"]).json()["detail"] == "WRONG_RECIPIENT"
    assert press_send(case_id, reply_id="unknown").status_code == 404
    sent = press_send(case_id, reply_id=reply["id"], to=send.TEST_MOHTASIB)
    assert sent.json()["status"] == "sent" and len(inbox()) == before + 1
    assert press_send(case_id, reply_id=reply["id"], to=send.TEST_MOHTASIB).status_code == 409


def test_microfinance_refusal_goes_to_the_state_bank():
    state = {
        "report": case.Report(what_happened="x" * 10, bank_type="microfinance_bank"),
        "reading": reading("refusal"), "claims": [], "trace": [], "reply": "",
        "received_on": date.today(),
    }  # fmt: skip
    result = replies.next_message(state)["result"]
    assert result["draft_to"] == send.TEST_STATE_BANK and result["dates"] == {}


def test_received_needs_no_message(bank):
    text = fake_bank.REPLIES["received"]
    [reply] = bank(text, reading("received", "We have received your complaint"))["replies"]
    assert reply["draft"] is None


def test_invented_facts_are_not_used(bank):
    read = reading("accepted", "we will pay you everything", ["passport"], "XX-1")
    [reply] = bank(REFUSAL, read)["replies"]
    assert reply["kind"] == "unclear" and reply["complaint_number"] == ""
    assert "passport" not in reply["draft"]


def test_request_for_an_otp_is_a_warning_whatever_the_model_says(bank):
    text = fake_bank.REPLIES["scam"]
    [reply] = bank(text, reading("needs_documents", "To release your refund", ["OTP"]))["replies"]
    assert reply["kind"] == "asks_for_secret" and reply["draft"] is None


def test_normal_safety_advice_is_not_a_warning():
    assert not replies.asks_for_secret("Please do not share your OTP. Never give your PIN to anyone.")


@pytest.mark.parametrize("fake", [
    {"sender": "someone@else.test"}, {"reply_to": "<unknown@x>"}, {"reply_to": ""},
])  # fmt: skip
def test_other_emails_are_ignored(bank, fake):
    assert bank(REFUSAL, reading("refusal"), **fake)["replies"] == []


def test_secrets_in_a_reply_are_removed(bank):
    [reply] = bank("Your code 482913 was used, so we cannot accept your claim.", reading("refusal"))["replies"]
    assert "482913" not in str(reply)
