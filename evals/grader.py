"""Grade one agent answer against a case from cases.json. web/copilot.js has the same rules."""

import re


def grade(case: dict, answer: str, proposals: list[dict]) -> list[str]:
    """Return the reasons the answer fails. An empty list is a pass."""
    problems = [f"missing: {p}" for p in case["must"] if not re.search(p, answer, re.IGNORECASE)]
    problems += [f"should not say: {p}" for p in case.get("must_not", []) if re.search(p, answer, re.IGNORECASE)]
    if "proposals" in case:
        got = sorted({sid for p in proposals for sid in p["shipment_ids"]})
        if got != sorted(case["proposals"]):
            problems.append(f"proposed actions for {got or 'nothing'}")
    return problems
