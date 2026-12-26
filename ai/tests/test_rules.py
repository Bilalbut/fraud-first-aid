"""Checks on the rules file. All rules here are made up."""

import json
from pathlib import Path

import pytest

from app import rules
from app.rules import load_rules, read_document, without_heading

RAW = Path(__file__).parent / "fixtures" / "raw"


def make_rule(**changes):
    rule = {
        "id": "ONE",
        "title": "Block a stolen card",
        "text": "a bank must block a stolen card.",
        "source": "Example Authority",
        "url": "https://www.sbp.org.pk/example",
        "date": "2025-01-31",
        "section": "1",
        "fraud_type": ["card"],
        "applies_to": ["bank"],
        "limits": [],
        "in_force": True,
        "replaced_by": None,
        "raw_file": "example.html",
        "checked_on": "2025-02-01",
    }
    return rule | changes


def load(tmp_path, content):
    file = tmp_path / "rules.json"
    file.write_text(json.dumps(content), encoding="utf-8")
    return load_rules(file, RAW)


def test_good_rule_is_accepted(tmp_path):
    assert load(tmp_path, [make_rule()])[0]["id"] == "ONE"


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"section": ""}, "missing or not text: section"),
        ({"checked_on": None}, "missing or not text: checked_on"),
        ({"id": 5}, "missing or not text: id"),
        ({"id": "ONE TWO"}, "id can only have"),
        ({"text": "a bank must pay double."}, "text not found"),
        ({"text": "a bank must [...] a stolen card."}, "text not found"),
        ({"text": "a bank must block a stolen car"}, "text not found"),
        ({"text": "a"}, "too short"),
        ({"in_force": "yes"}, "in_force"),
        ({"in_force": False}, "needs replaced_by"),
        ({"fraud_type": ["magic"]}, "fraud_type"),
        ({"fraud_type": [["card"]]}, "fraud_type"),
        ({"fraud_type": []}, "fraud_type"),
        ({"applies_to": ["everyone"]}, "applies_to"),
        ({"limits": None}, "limits must be a list"),
        ({"limits": ["ONE"]}, "limits can only name other rules"),
        ({"limits": ["NOTHING"]}, "limits can only name other rules"),
        ({"url": "https://sbp.org.pk.example.com/x"}, "official site"),
        ({"url": "https://sbp.org.pk@example.com/x"}, "official site"),
        ({"url": "https://example.com/https://www.sbp.org.pk/x"}, "official site"),
        ({"url": "http://www.sbp.org.pk/x"}, "https link"),
        ({"url": "javascript://www.sbp.org.pk/x"}, "https link"),
        ({"url": "https://[broken/x"}, "official site"),
        ({"date": "17 October 2025"}, "dates must look like"),
        ({"date": "20251017"}, "dates must look like"),
        ({"raw_file": "nothing.pdf"}, "is not in"),
    ],
)
def test_bad_rule_is_refused(tmp_path, changes, message):
    with pytest.raises(ValueError, match=message):
        load(tmp_path, [make_rule(**changes)])


def test_same_id_twice_is_refused(tmp_path):
    with pytest.raises(ValueError, match="used twice"):
        load(tmp_path, [make_rule(), make_rule()])


@pytest.mark.parametrize("content", [[], {}, None, "text", ["text"], [None]])
def test_wrong_kind_of_file_is_refused(tmp_path, content):
    with pytest.raises(ValueError):
        load(tmp_path, content)


def test_limit_must_be_a_rule_in_force(tmp_path):
    limited = make_rule(limits=["TWO"])
    assert load(tmp_path, [limited, make_rule(id="TWO")])
    with pytest.raises(ValueError, match="same rule twice"):
        load(tmp_path, [make_rule(limits=["TWO", "TWO"]), make_rule(id="TWO")])
    old = make_rule(id="TWO", in_force=False, replaced_by="ONE")
    with pytest.raises(ValueError, match="limits can only name"):
        load(tmp_path, [limited, old])


@pytest.mark.parametrize(
    "page, number, words",
    [
        ("Annex A (May 2, 2023) Page 2 of 9 within one day", 2, " within one day"),
        ("49 denied and explained", 49, " denied and explained"),
        ("30 days are allowed", 3, "30 days are allowed"),
        ("The bank has 5 days", 5, "The bank has 5 days"),
    ],
)
def test_only_the_page_heading_is_removed(page, number, words):
    assert without_heading(page, number) == words


def test_sentence_over_two_pages_is_in_one_piece(monkeypatch):
    class Page:
        def __init__(self, words):
            self.extract_text = lambda: words

    class Reader:
        def __init__(self, path):
            self.pages = [Page("1 a bank must\nreply"), Page("2 within one day")]

    monkeypatch.setattr(rules, "PdfReader", Reader)
    assert read_document(Path("made-up.pdf")) == "a bank must reply within one day"
