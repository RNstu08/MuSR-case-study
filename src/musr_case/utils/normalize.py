# src/musr_case/utils/normalize.py

from __future__ import annotations
from typing import Any


def normalize_result(val: Any) -> float | bool | None:
    """
    Normalize LLM / calculator step results to float or bool where possible.

    Handles:
    - None → None
    - bool → bool
    - dict with 'value' or 'result' → recursive normalize
    - str → try float, else None
    - int/float → float
    """
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, dict):
        if "value" in val:
            return normalize_result(val["value"])
        if "result" in val:
            return normalize_result(val["result"])
        return None
    if isinstance(val, str):
        try:
            return float(val)
        except Exception:
            return None
    if isinstance(val, (int, float)):
        return float(val)
    return None
