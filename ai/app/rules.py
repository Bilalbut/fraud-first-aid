"""Reads rules.json and checks every rule against the official document.

Run from the ai folder:  python -m app.rules
"""

import json
import re
import sys
from datetime import date
from functools import cache
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.config import settings

OFFICIAL_LINK = re.compile(
    r"https://([\w-]+\.)*(sbp\.org|bankingmohtasib\.gov|pakistancode\.gov)\.pk/"
)
FRAUD_TYPES = (
    "card", "atm", "online_transfer", "phishing_otp",
    "sim_swap", "mobile_wallet", "general",
)  # fmt: skip
BANK_TYPES = ("bank", "microfinance_bank", "emi")  # emi = e-money company
TEXT_TAGS = (
    "id", "title", "text", "source", "url", "date",
    "section", "raw_file", "checked_on",
)  # fmt: skip


def tidy(text: str) -> str:
    """Makes spaces and quote marks the same, so two copies can be compared."""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text).strip()


def without_heading(page: str, number: int) -> str:
    """Removes the heading and page number that are printed on top of a page.

    A sentence that continues on the next page is then in one piece again.
    """
    return re.sub(rf"^(.{{0,200}}?Page )?{number}( of \d+)?\b", "", tidy(page))


@cache
def read_document(path: Path) -> str:
    """Returns the plain text of a saved PDF or web page."""
    if path.suffix.lower() == ".pdf":
        pages = enumerate(PdfReader(path).pages, start=1)
        return tidy(
            " ".join(without_heading(page.extract_text() or "", n) for n, page in pages)
        )
    page = BeautifulSoup(path.read_bytes(), "html.parser")
    for tag in page(["script", "style"]):
        tag.decompose()
    return tidy(page.get_text(" "))


def is_quote(text: str, document: str) -> bool:
    """True if the document has exactly these words, with no word cut in half."""
    return re.search(rf"(?<!\w){re.escape(tidy(text))}(?!\w)", document) is not None


def is_official(url: str) -> bool:
    """True for a secure link to the SBP, the Mohtasib or the Pakistan Code."""
    return OFFICIAL_LINK.match(url) is not None


def is_date(text: str) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def is_list_of(value, allowed: tuple[str, ...]) -> bool:
    """True for a list with at least one item, all of them allowed."""
    return isinstance(value, list) and value != [] and all(v in allowed for v in value)


def problems_in(rule: dict, raw_folder: Path, others: list[str]) -> list[str]:
    """Lists everything wrong with one rule. An empty list means it is fine.

    others: the ids of the other rules in force. Only those can limit this rule.
    """
    missing = [
        tag
        for tag in TEXT_TAGS
        if not isinstance(rule.get(tag), str) or not rule[tag].strip()
    ]
    if missing:
        return [f"missing or not text: {', '.join(missing)}"]

    problems = []
    if not isinstance(rule.get("in_force"), bool):
        problems.append("in_force must be true or false")
    elif not rule["in_force"] and not rule.get("replaced_by"):
        problems.append("an old rule needs replaced_by")
    if not is_list_of(rule.get("fraud_type"), FRAUD_TYPES):
        problems.append(f"fraud_type must be a list from {FRAUD_TYPES}")
    if not is_list_of(rule.get("applies_to"), BANK_TYPES):
        problems.append(f"applies_to must be a list from {BANK_TYPES}")
    if not isinstance(rule.get("limits"), list):
        problems.append("limits must be a list of rule ids, or [] if there are none")
    elif any(limit not in others for limit in rule["limits"]):
        problems.append("limits can only name other rules that are in force")
    elif len(rule["limits"]) != len(set(rule["limits"])):
        problems.append("limits names the same rule twice")
    if not re.fullmatch(r"[\w-]+", rule["id"]):
        problems.append("id can only have letters, digits, - and _")
    if not is_official(rule["url"]):
        problems.append("url is not an https link to an official site")
    if not is_date(rule["date"]) or not is_date(rule["checked_on"]):
        problems.append("dates must look like 2025-10-17")

    document = raw_folder / rule["raw_file"]
    if len(rule["text"].split()) < 5:
        problems.append("text is too short to check")
    elif not document.is_file():
        problems.append(f"document {rule['raw_file']} is not in {raw_folder}")
    elif not is_quote(rule["text"], read_document(document)):
        problems.append(f"text not found in {rule['raw_file']}: {rule['text'][:50]}")
    return problems


def load_rules(
    rules_file: Path = settings.rules_file, raw_folder: Path = settings.raw_folder
) -> list[dict]:
    """Returns all rules, or raises ValueError that lists every problem."""
    rules = json.loads(rules_file.read_text(encoding="utf-8"))
    if not rules or not isinstance(rules, list):
        raise ValueError(f"{rules_file.name} must be a list with at least one rule.")
    if not all(isinstance(rule, dict) for rule in rules):
        raise ValueError(f"{rules_file.name} may only contain rules.")
    in_force = [rule.get("id") for rule in rules if rule.get("in_force") is True]
    problems = []
    seen = []
    for number, rule in enumerate(rules, start=1):
        name = rule.get("id") or f"rule number {number}"
        if name in seen:
            problems.append(f"{name}: this id is used twice")
        seen.append(name)
        others = [rule_id for rule_id in in_force if rule_id != name]
        found = problems_in(rule, raw_folder, others)
        problems += [f"{name}: {problem}" for problem in found]
    if problems:
        raise ValueError("Rules not accepted:\n- " + "\n- ".join(problems))
    return rules


if __name__ == "__main__":
    try:
        found = load_rules()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    in_force = sum(rule["in_force"] for rule in found)
    print(f"{len(found)} rules match their documents. {in_force} are in force.")
