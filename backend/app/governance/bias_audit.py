"""Bias / adverse-impact audit (NYC Local Law 144 style).

Protected attributes are NEVER used by the agents in decisions. A bias audit is a
SEPARATE, explicit process over an audit dataset that pairs outcomes with
demographic labels, computing selection rates and the four-fifths (80%) rule.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def compute_bias_audit(records: list[dict[str, Any]]) -> dict[str, Any]:
    """records: [{"group": "<demographic>", "selected": bool}]. Returns selection
    rate per group, four-fifths impact ratios vs the most-selected group, and
    a pass/fail flag (LL144 four-fifths rule)."""
    totals: dict[str, int] = defaultdict(int)
    selected: dict[str, int] = defaultdict(int)
    for r in records:
        g = str(r.get("group", "unknown"))
        totals[g] += 1
        if r.get("selected"):
            selected[g] += 1

    rates = {g: (selected[g] / totals[g] if totals[g] else 0.0) for g in totals}
    if not rates:
        return {"groups": {}, "impact_ratios": {}, "passes_four_fifths": True, "n": 0}
    max_rate = max(rates.values()) or 1.0

    groups = {
        g: {"n": totals[g], "selected": selected[g], "selection_rate": round(rates[g], 3)}
        for g in totals
    }
    impact = {g: round(rates[g] / max_rate, 3) for g in rates}
    failing = [g for g, ratio in impact.items() if ratio < 0.8]
    return {
        "groups": groups,
        "impact_ratios": impact,
        "passes_four_fifths": len(failing) == 0,
        "failing_groups": failing,
        "n": sum(totals.values()),
        "rule": "four-fifths (80%) — impact ratio = group rate / highest group rate",
        "note": "Protected attributes are excluded from all automated decisions; "
                "this audit is a separate compliance measurement.",
    }


# A small bundled audit dataset so the endpoint demonstrates the calculation offline.
SAMPLE_AUDIT = [
    *[{"group": "Group A", "selected": s} for s in [True] * 18 + [False] * 7],
    *[{"group": "Group B", "selected": s} for s in [True] * 12 + [False] * 8],
    *[{"group": "Group C", "selected": s} for s in [True] * 6 + [False] * 14],
]
