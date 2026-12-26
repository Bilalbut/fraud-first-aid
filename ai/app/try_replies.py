"""Tests with the real model whether bank replies are understood.

Run from the ai folder:
  python -m app.try_replies          reads every test reply
  python -m app.try_replies --full   also searches rules for the refusals (slow)
"""

import json
import sys
from datetime import date

from app import case, replies
from app.config import AI_FOLDER
from app.redact import redact


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tests = json.loads((AI_FOLDER / "tests" / "reply_cases.json").read_text(encoding="utf-8"))
    report = case.Report(
        what_happened="A caller asked for my code and then Rs 40,000 left my account.",
        bank="Example Bank", bank_type="bank", reported_on=date.today(),
    )  # fmt: skip
    passed = 0
    for test in tests:
        if "--full" in sys.argv:
            result = replies.handle(report, test["text"], date.today())
        else:
            state = {"report": report, "reply": redact(test["text"])}
            result = replies.read_reply(state)["reading"].model_dump() | {"trace": []}
        ok = result["kind"] == test["kind"] and result["complaint_number"] == test.get("number", "")
        passed += ok
        print(f"{'ok  ' if ok else 'MISS'} {test['kind']}, got {result['kind']} {result['complaint_number']}: {test['text'][:70]}")
        for step in result["trace"]:
            print(f"       {step['tool']}: {step['detail']}")
    print(f"\n{passed} of {len(tests)} replies understood")
    return 0


if __name__ == "__main__":
    sys.exit(main())
