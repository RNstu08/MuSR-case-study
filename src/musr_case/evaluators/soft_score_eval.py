from __future__ import annotations
from typing import Dict, Any, List, Tuple
from math import isclose

from musr_case.schemas import Item, Step  # item & step models


def _calc_value_lookup(item: Item) -> Dict[str, float | bool]:
    """
    Build a quick lookup from calc node id → value, so we can compare each step's result
    against the ground-truth calc node it references.
    """
    lookup: Dict[str, float | bool] = {}
    for node in item.calc_trace.nodes:
        lookup[node.id] = node.value
    return lookup


def _normalize(val: Any) -> float | bool | None:
    """
    Try to normalize step results into a numeric or bool for comparison.
    If not possible, return None.
    """
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    try:
        return float(val)  # works for int, float, numeric strings
    except Exception:
        return None


def soft_score_eval(item: Item, atol: float = 1e-6) -> Dict[str, Any]:
    """
    Step-level partial credit:
    - Compare each step.result to its first referenced calc node's value.
    - Normalize values so "58000" and 58000.0 both match.
    - Score = sum(weight * correct_step) / sum(weights).
    """
    calc_values = _calc_value_lookup(item)

    total_w = 0.0
    gained = 0.0
    mismatches: List[Tuple[int, Any, Any]] = []

    for idx, st in enumerate(item.trace.steps):
        if not st.inputs:
            continue
        calc_id = st.inputs[0]
        if calc_id not in calc_values:
            continue

        expected = _normalize(calc_values[calc_id])
        predicted = _normalize(st.result)

        if expected is None or predicted is None:
            continue

        ok = False
        if isinstance(expected, bool):
            ok = (bool(predicted) == expected)
        else:
            ok = isclose(float(predicted), float(expected), rel_tol=0.0, abs_tol=atol)

        w = float(st.weight or 1.0)
        total_w += w
        if ok:
            gained += w
        else:
            mismatches.append((idx, st.result, expected))

    soft = gained / total_w if total_w > 0 else 0.0

    return {
        "soft_score": soft,
        "checked_steps": total_w,
        "mismatches": mismatches,
    }
