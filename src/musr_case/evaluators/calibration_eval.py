# src/musr_case/evaluators/calibration_eval.py

from __future__ import annotations
from typing import Dict, Any, List
from math import isclose

from musr_case.schemas import Item
from musr_case.evaluators.soft_score_eval import _calc_value_lookup
from musr_case.utils.normalize import normalize_result   # NEW


def calibration_eval(item: Item, atol: float = 1e-6) -> Dict[str, Any]:
    """
    Calibration proxy:
    - For each step with confidence p, compare result to referenced calc node.
    - Brier score = mean((p - y)^2).
    """
    calc_values = _calc_value_lookup(item)

    preds: List[float] = []
    trues: List[float] = []

    for st in item.trace.steps:
        if not st.inputs:
            continue
        cid = st.inputs[0]
        if cid not in calc_values:
            continue

        expected = calc_values[cid]
        predicted = normalize_result(st.result)  # normalize here

        ok = False
        if isinstance(expected, bool):
            ok = (bool(predicted) == expected)
        else:
            try:
                ok = isclose(float(predicted), float(expected), rel_tol=0.0, abs_tol=atol)
            except Exception:
                ok = False

        p = float(st.confidence or 0.5)
        preds.append(p)
        trues.append(1.0 if ok else 0.0)

    if preds:
        mse = sum((p - y) ** 2 for p, y in zip(preds, trues)) / len(preds)
        avg_p = sum(preds) / len(preds)
        acc = sum(trues) / len(trues)
    else:
        mse, avg_p, acc = 0.0, 0.0, 0.0

    return {
        "brier": mse,
        "avg_confidence": avg_p,
        "accuracy": acc,
        "n_scored": len(preds),
    }


























