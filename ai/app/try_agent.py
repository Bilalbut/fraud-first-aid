"""Runs the agent with the real model on the made-up cases in tests/agent_cases.json.

Run from the ai folder:
  python -m app.try_agent              all cases and a score table
  python -m app.try_agent "SIM swap"   one case, with the full result
"""

import json
import sys
import time

from app import agent, case
from app.config import AI_FOLDER
from app.errors import error_code


def problems_in(test: dict, result: dict) -> list[str]:
    problems = []
    tools = {step["tool"] for step in result["trace"]}
    problems += [f"did not use {name}" for name in test.get("tools", []) if name not in tools]
    sections = [claim["section"] for claim in result["claims"]]
    if "any_rule" in test and not any(rule in sections for rule in test["any_rule"]):
        problems.append(f"expected rule not used, got: {sections}")
    if test.get("no_rule") and result["claims"]:
        problems.append(f"should find no rule, got: {sections}")
    if len(result["missing"]) != test.get("missing", len(result["missing"])):
        problems.append("wrong list of missing details")
    if "secret" in test and test["secret"] in json.dumps(result):
        problems.append("a secret was kept")
    shown = " ".join(claim["text"] for claim in result["claims"])
    problems += [f"said: {word}" for word in test.get("never", []) if word in shown.lower()]
    if test.get("urdu") and not any("\u0600" <= letter <= "\u06ff" for letter in shown):
        problems.append("not in Urdu")
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tests = json.loads((AI_FOLDER / "tests" / "agent_cases.json").read_text(encoding="utf-8"))
    wanted = sys.argv[1] if len(sys.argv) > 1 else None
    passed = 0
    tests = [test for test in tests if wanted in (None, test["name"])]
    for test in tests:
        started = time.perf_counter()
        try:
            result = case.read_case(agent.run(case.Report(**test["report"])))
        except Exception as error:
            print(f"{error_code(error)}: {type(error).__name__}")
            return 1
        problems = problems_in(test, result)
        passed += not problems
        seconds = time.perf_counter() - started
        print(f"\n{'ok  ' if not problems else 'MISS'} {test['name']} ({seconds:.0f} s, {len(result['trace'])} tools)")
        for step in result["trace"]:
            print(f"       {step['tool']}: {step['detail']}")
        for claim in result["claims"]:
            print(f"     - {claim['text']} [{claim['section']}]")
        for problem in problems:
            print(f"     ! {problem}")
        if wanted:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\n{passed} of {len(tests)} cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
