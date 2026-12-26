"""Agent tests with a scripted model and a fake search. No Ollama needed."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app import agent, case, main, search
from app.redact import REMOVED, redact

RULE = {
    "id": "R1", "title": "Bank must act in 30 minutes", "text": "The bank must act within 30 minutes.",
    "source": "Example circular", "section": "1", "url": "https://www.sbp.org.pk/x", "limits": [],
}  # fmt: skip


def call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": "1"}])


SEARCH = call("search_rules", query="who pays", fraud_type="card")


class FakeModel:
    def __init__(self, replies, draft):
        self.replies, self.draft, self.seen = list(replies), draft, []

    def bind_tools(self, tools):
        return self

    def with_structured_output(self, *args, **kwargs):
        model = self

        class Structured:
            def invoke(self, messages):
                model.seen += messages
                return {"raw": AIMessage(""), "parsed": model.draft}

        return Structured()

    def invoke(self, messages):
        self.seen += messages
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


@pytest.fixture
def go(monkeypatch, tmp_path):
    monkeypatch.setattr(agent.settings, "cases_file", tmp_path / "cases.db")
    monkeypatch.setattr(agent.settings, "log_file", tmp_path / "steps.log")

    def start(replies, claims=(("R1", "The bank must act fast."),), found=(RULE,), **fields):
        draft = None if claims is None else agent.Explanation(
            claims=[agent.Claim(rule_id=r, text=t) for r, t in claims]
        )
        model = FakeModel(replies, draft)
        monkeypatch.setattr(agent, "get_chat_model", lambda **_: model)
        monkeypatch.setattr(search, "search_rules", lambda *args: list(found))
        fields = {"what_happened": "Someone used my card in a shop"} | fields
        return case.read_case(agent.run(case.Report(**fields))), model

    return start


def test_runs_to_a_saved_case_without_stopping(go):
    result, _ = go([SEARCH, AIMessage("DONE")])
    assert result["claims"][0]["source"] == "Example circular"
    assert "Example circular" in result["letter"]
    assert [step["tool"] for step in result["trace"]] == ["search_rules"]


def test_never_more_than_six_tools(go):
    result, _ = go([SEARCH])  # this model never stops by itself
    assert len(result["trace"]) == 6 and result["claims"]


def test_only_the_first_of_several_tool_calls_runs(go):
    many = AIMessage("", tool_calls=SEARCH.tool_calls + call("get_bank_contact", bank="x").tool_calls)
    result, _ = go([many, AIMessage("DONE")])
    assert len(result["trace"]) == 1


def test_done_ends_the_search(go):
    result, _ = go([SEARCH, call("done")])
    assert len(result["trace"]) == 1 and result["claims"]


def test_in_english_the_model_only_picks_rules():
    assert set(agent.Choice.model_fields) == {"rule_ids"}


def test_searches_by_code_if_the_model_does_not(go):
    result, _ = go([AIMessage("DONE")])
    assert result["claims"]


def test_bad_queries_do_not_end_in_no_rule(go, monkeypatch):
    def only_the_story(query, *_):
        return [RULE] if "Someone used my card" in query else []

    real = agent.find
    monkeypatch.setattr(agent, "find", lambda state, query, kind: (
        monkeypatch.setattr(search, "search_rules", only_the_story), real(state, query, kind))[1])
    result, _ = go([SEARCH, AIMessage("DONE")])
    assert result["claims"]


def test_no_rule_found(go):
    result, _ = go([SEARCH, AIMessage("DONE")], claims=(), found=())
    assert result["no_rule"] == "I couldn't find an official rule for this."
    assert result["letter"] is None


def test_invented_rule_is_dropped(go):
    result, _ = go([SEARCH, AIMessage("DONE")], claims=(("1024", "Made up"), ("R1", "Fine")))
    assert [c["text"] for c in result["claims"]] == ["Fine"]


@pytest.mark.parametrize("text", ["Call 021111", "You will get your money back", "It takes 45 days", ""])
def test_unsafe_wording_becomes_the_checked_title(go, text):
    result, _ = go([SEARCH, AIMessage("DONE")], claims=(("R1", text),))
    assert result["claims"][0]["text"] == RULE["title"]


def test_broken_json_still_shows_the_rules(go):
    result, _ = go([SEARCH, AIMessage("DONE")], claims=None)
    assert result["claims"][0]["text"] == RULE["title"]


def test_letter_uses_the_persons_own_words(go):
    result, _ = go([SEARCH, AIMessage("DONE")])
    assert "Someone used my card in a shop" in result["letter"]


def test_deadline_uses_the_date_from_the_form(go):
    wrong = call("calculate_deadline", reported_date="2020-01-01")
    result, _ = go([wrong, AIMessage("DONE")], bank_type="bank", reported_on=date(2026, 1, 1))
    assert result["dates"] == {"bank_answers_by": "2026-01-31", "mohtasib_by": "2026-03-02"}


def test_mohtasib_date_is_for_banks_only():
    report = case.Report(what_happened="x" * 10, bank_type="microfinance_bank", reported_on=date(2026, 1, 1))
    assert "mohtasib_by" not in case.deadlines(report)
    assert case.deadlines(report.model_copy(update={"bank_type": "emi"})) == {}


def test_secrets_reach_nothing(go, tmp_path):
    _, model = go(
        [SEARCH, AIMessage("DONE")],
        what_happened="I gave my OTP 482913 and card 4111 1111 1111 1111, my PIN is 7391",
    )
    everything = str(model.seen) + "".join(
        file.read_bytes().decode("utf-8", "ignore") for file in tmp_path.iterdir()
    )
    for secret in ("482913", "4111", "7391"):
        assert secret not in everything
    json.loads((tmp_path / "steps.log").read_text().splitlines()[0])


@pytest.mark.parametrize("text", [
    "my pin is 1234", "OTP: 48 29 13", "4821 was the code", "cvv 123", "password is hunter2",
    "35202-1234567-1", "PK36SCBL0000001123456702", "میرا کوڈ ۴۸۲۹ تھا", "mera pin 1234 hai",
])  # fmt: skip
def test_secret_is_removed(text):
    cleaned = redact(text)
    assert REMOVED in cleaned and redact(cleaned) == cleaned
    assert not any(part in cleaned for part in ("1234", "4829", "4821", "123", "hunter2"))


@pytest.mark.parametrize("text", [
    "They took Rs 50000 after I gave the code", "50,000 rupees gone", "my password was stolen",
    "complaint number 778812", "I shared the OTP and lost Rs. 45000",
])  # fmt: skip
def test_normal_facts_stay(text):
    assert redact(text) == text


def test_routes(monkeypatch, tmp_path):
    client = TestClient(main.app)
    monkeypatch.setattr(case.settings, "cases_file", tmp_path / "cases.db")

    def off(report):
        raise ConnectionError("private words")

    monkeypatch.setattr(agent, "run", off)
    reply = client.post("/cases", json={"what_happened": "money was stolen"})
    assert (reply.status_code, reply.json()) == (503, {"detail": "OLLAMA_OFF"})
    assert client.get("/cases/unknown").status_code == 404
    assert client.post("/cases", json={"what_happened": "money was stolen", "reported_on": "2999-01-01"}).status_code == 422
