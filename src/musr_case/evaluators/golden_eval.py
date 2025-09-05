# src/musr_case/evaluators/golden_eval.py

from __future__ import annotations
from typing import Dict, Any
from math import isclose

from musr_case.schemas import Item
from musr_case.rules.calculator import compute_taxable_income
from musr_case.utils.normalize import normalize_result   # NEW


def golden_eval(item: Item, atol: float = 1e-6) -> Dict[str, Any]:
    """
    Compare the model's final answer against the calculator's ground truth.
    Returns a dict with fields: correct(bool), expected(float), predicted(float), abs_err(float).
    """
    # Recompute ground-truth from the case
    expected, _trace = compute_taxable_income(item.case)

    # Normalize model prediction
    predicted_raw = item.trace.final_answer if item.trace else None
    predicted_norm = normalize_result(predicted_raw)
    predicted = float(predicted_norm) if predicted_norm is not None else float("nan")

    # Absolute error
    abs_err = abs(predicted - expected) if predicted == predicted else float("inf")

    # Boolean correctness with tolerance
    correct = isclose(predicted, expected, rel_tol=0.0, abs_tol=atol)

    return {
        "correct": correct,
        "expected": expected,
        "predicted": predicted,
        "abs_err": abs_err,
    }
