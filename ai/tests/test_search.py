"""Search tests with made-up rules. A simple word count replaces the model."""

import pytest

from app import search

WORDS = ("card", "transfer", "complaint")


def fake_embed(texts):
    return [[text.lower().count(word) + 0.01 for word in WORDS] for text in texts]


def make_rule(number, text, fraud_type="general", in_force=True, limits=()):
    return {
        "id": f"R{number}",
        "title": "Example",
        "text": text,
        "source": "Example Authority",
        "url": "https://example.com",
        "date": "2025-01-31",
        "section": str(number),
        "fraud_type": [fraud_type],
        "applies_to": ["bank"],
        "limits": list(limits),
        "in_force": in_force,
    }


@pytest.fixture(autouse=True)
def small_database(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "embed", fake_embed)
    monkeypatch.setattr(search.settings, "chroma_folder", tmp_path)


def ids(found):
    return [rule["id"] for rule in found]


# Finding rules


def test_finds_the_right_rule_with_its_tags():
    rule = make_rule(1, "stolen card")
    search.load([rule, make_rule(2, "bank transfer")])
    assert rule.items() <= search.search_rules("card")[0].items()


def test_old_rule_is_never_returned_even_for_its_exact_text():
    old = make_rule(1, "old card rule", in_force=False)
    search.load([old, make_rule(2, "card transfer")])
    assert ids(search.search_rules("old card rule")) == ["R2"]


def test_rule_brings_its_limits_along():
    limited = make_rule(1, "card", limits=["R3", "R2"])
    search.load([limited, make_rule(2, "transfer"), make_rule(3, "complaint")])
    first = search.search_rules("card")[0]
    assert first["id"] == "R1"
    assert [limit["text"] for limit in first["limits"]] == ["complaint", "transfer"]


def test_never_more_than_four():
    search.load([make_rule(n, "card") for n in range(12)])
    assert len(search.search_rules("card")) == 4


def test_only_the_ten_closest_are_considered():
    closest = [make_rule(n, "card") for n in range(10)]
    # A little further away, but the bonus for its fraud type would put it first.
    another = make_rule(99, "card card card transfer", "atm")
    search.load([*closest[:9], another])
    assert ids(search.search_rules("card", "atm"))[0] == "R99"
    search.load([*closest, another])
    assert "R99" not in ids(search.search_rules("card", "atm"))


# Fraud type


def test_same_fraud_type_comes_first():
    search.load([make_rule(1, "card"), make_rule(2, "card", "atm")])
    assert ids(search.search_rules("card", "atm"))[0] == "R2"


def test_words_of_the_fraud_type_help_to_order():
    search.load([make_rule(1, "card"), make_rule(2, "card transfer")])
    assert ids(search.search_rules("card"))[0] == "R1"
    assert ids(search.search_rules("card", "online_transfer"))[0] == "R2"


def test_fraud_type_cannot_rescue_an_unrelated_question():
    search.load([make_rule(1, "card", "card")])
    assert ids(search.search_rules("card", "card")) == ["R1"]
    assert search.search_rules("transfer", "card") == []


def test_fraud_type_cannot_hide_a_rule(monkeypatch):
    monkeypatch.setattr(search, "MAX_DISTANCE", 0.1)
    search.load([make_rule(1, "card")])
    assert ids(search.search_rules("card", "online_transfer")) == ["R1"]


# Loading


def test_loading_twice_does_not_double_the_rules():
    rules = [make_rule(1, "card"), make_rule(2, "transfer")]
    assert search.load(rules) == 2
    assert search.load(rules) == 2


def test_removed_rule_disappears():
    search.load([make_rule(1, "card"), make_rule(2, "card")])
    search.load([make_rule(2, "card")])
    assert ids(search.search_rules("card")) == ["R2"]


@pytest.mark.parametrize(
    "bad_rules",
    [[], [make_rule(2, "card") | {"id": 5}], [make_rule(2, "card")] * 2],
    ids=["no rules", "id is a number", "same id twice"],
)
def test_failed_load_keeps_the_old_rules(bad_rules):
    search.load([make_rule(1, "card")])
    with pytest.raises(Exception):
        search.load(bad_rules)
    assert ids(search.search_rules("card")) == ["R1"]
    assert search.load([make_rule(3, "card")]) == 1
    assert ids(search.search_rules("card")) == ["R3"]


# Problems must never look like "no rule exists"


def test_database_that_was_never_loaded_is_an_error():
    with pytest.raises(search.RulesNotLoaded):
        search.search_rules("card")


def test_empty_database_is_an_error():
    search.database().create_collection(
        search.COLLECTION,
        metadata={"embed_model": search.settings.embed_model},
        embedding_function=None,
    )
    with pytest.raises(search.RulesNotLoaded):
        search.search_rules("card")


def test_missing_limit_is_an_error():
    search.load([make_rule(1, "card", limits=["R9"])])
    with pytest.raises(KeyError):
        search.search_rules("card")


def test_another_embedding_model_is_an_error(monkeypatch):
    search.load([make_rule(1, "card")])
    monkeypatch.setattr(search.settings, "embed_model", "another-model")
    with pytest.raises(search.RulesNotLoaded):
        search.search_rules("card")


def test_only_old_rules_is_an_error():
    search.load([make_rule(1, "card", in_force=False)])
    with pytest.raises(search.RulesNotLoaded):
        search.search_rules("card")


def test_ollama_off_is_an_error_and_keeps_the_old_rules(monkeypatch):
    search.load([make_rule(1, "card")])

    def off(texts):
        raise ConnectionError

    monkeypatch.setattr(search, "embed", off)
    with pytest.raises(ConnectionError):
        search.search_rules("card")
    with pytest.raises(ConnectionError):
        search.load([make_rule(2, "card")])
    monkeypatch.setattr(search, "embed", fake_embed)
    assert ids(search.search_rules("card")) == ["R1"]


@pytest.mark.parametrize("question", ["", "  ", "?"])
def test_empty_question_is_an_error(question):
    with pytest.raises(ValueError):
        search.search_rules(question)


def run_with(monkeypatch, question):
    """Prepares search.main() as if this question was typed in a terminal."""
    monkeypatch.setattr(search.sys, "argv", ["search", question])
    screen = search.sys.stdout
    monkeypatch.setattr(screen, "reconfigure", lambda **_: None, raising=False)


@pytest.mark.parametrize(
    "loaded, exit_code, message",
    [(True, 0, search.NO_RULE), (False, 1, "The rules are not loaded")],
)
def test_command_line_message(monkeypatch, capsys, loaded, exit_code, message):
    if loaded:
        search.load([make_rule(1, "card")])
    run_with(monkeypatch, "transfer")
    assert search.main() == exit_code
    assert capsys.readouterr().out.startswith(message)


def test_command_line_shows_the_limits(monkeypatch, capsys):
    search.load([make_rule(1, "card", limits=["R2"]), make_rule(2, "transfer")])
    run_with(monkeypatch, "card")
    assert search.main() == 0
    assert "BUT: Example (section 2)" in capsys.readouterr().out
