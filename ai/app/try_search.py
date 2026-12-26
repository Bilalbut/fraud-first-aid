"""Stage 2 check: does the search find the right rule for real questions?

Run from the ai folder:  python -m app.try_search

The questions are in tests/search_questions.json, in four groups:
- used_while_building: used to choose the search method and MAX_DISTANCE, so a
  good score proves little
- new, independent: written later, but their results were seen in reviews that
  led to changes
- fresh: written for the last review. The questions and the right answers were
  fixed before the first search. This is the fair score.
"""

import json
import sys
from pathlib import Path

from app.errors import error_code
from app.search import RulesNotLoaded, search_rules

QUESTIONS = Path(__file__).parent.parent / "tests" / "search_questions.json"


def score(group: str, questions: list[dict]) -> str:
    """Asks every question, prints the misses and returns one line of results."""
    print(f"\n{group}")
    in_best_4 = first = refused = 0
    for row in questions:
        answers = row["answers"]  # any of these is right; none = find nothing
        rules = search_rules(row["question"], row["fraud_type"])
        found = [rule["id"] for rule in rules]
        hits = [rule_id in answers for rule_id in found]
        in_best_4 += any(hits)
        first += hits[:1] == [True]
        refused += not answers and not found
        if not any(hits) and (answers or found):
            print(f"MISS  {row['question']}")
            print(f"      expected {answers or 'nothing'}, found {found}")
    real = sum(1 for row in questions if row["answers"])
    return (
        f"{group:<20} right rule in the best 4: {in_best_4} of {real}, "
        f"in first place: {first} of {real}, "
        f"no rule when none fits: {refused} of {len(questions) - real}"
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    groups = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    try:
        results = [score(group, questions) for group, questions in groups.items()]
    except RulesNotLoaded as error:
        print(error)
        return 1
    except Exception as error:
        print(f"Search failed: {error_code(error)}")
        return 1
    print("\n" + "\n".join(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
