"""Run every case in cases.json through the live agent. Uses your API key and costs money.

Usage: python -m evals.agent_eval
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from copilot.agent import MODEL, Agent
from copilot.database import build
from copilot.tools import Toolbox

from .grader import grade

HERE = Path(__file__).parent


def run_case(case: dict) -> dict:
    agent = Agent(Toolbox(build()))
    events = list(agent.ask(case["question"]))
    answer = events[-1].get("text", "")
    problems = grade(case, answer, agent.toolbox.proposals)
    if events[-1]["type"] == "stopped":
        problems.append(f"stopped: {events[-1]['reason']}")
    return {"id": case["id"], "passed": not problems, "problems": problems, "answer": answer,
            "tools": [e["name"] for e in events if e["type"] == "tool"], "tokens": agent.usage}


def main() -> None:
    cases = json.loads((HERE / "cases.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(run_case, cases))
    for r in results:
        print(("pass " if r["passed"] else "FAIL ") + r["id"], "; ".join(r["problems"]))
    passed = sum(r["passed"] for r in results)
    print(f"{passed} of {len(results)} passed with {MODEL}")
    (HERE / "agent_results.json").write_text(json.dumps({"model": MODEL, "results": results}, indent=2) + "\n")


if __name__ == "__main__":
    main()
