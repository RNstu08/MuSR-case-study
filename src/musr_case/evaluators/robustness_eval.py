# src/musr_case/evaluators/robustness_eval.py

from __future__ import annotations
from typing import Dict, Any, List
from copy import deepcopy                                     # to clone cases safely

from musr_case.schemas import Item, Case                      # use Case to tweak inputs
from musr_case.rules.calculator import compute_taxable_income # recompute on perturbations


def robustness_eval(item: Item, pct_delta: float = 0.01) -> Dict[str, Any]:
    """
    Numeric perturbation sensitivity:
      - Create two perturbed cases: gross_income*(1±pct_delta).
      - Recompute calculator truth for both.
      - Report how much the answer changes relative to original truth.
    This tests monotonic, numerically stable behavior — it’s not 'should stay same', but 'sensible drift'.
    """
    # Get baseline expected from the calculator (not the model).
    base, _ = compute_taxable_income(item.case)               # baseline truth

    # Clone the case and apply ± perturbations to gross_income, if present
    def perturbed(ans: float, factor: float) -> float:
        # Copy the case object
        c2 = Case(**item.case.model_dump())                   # deep copy via pydantic dump/load
        if "gross_income" in c2.inputs:                       # only if input exists
            c2.inputs["gross_income"] = float(c2.inputs["gross_income"]) * factor  # scale income
        # Recompute calculator truth for the perturbed case
        val, _ = compute_taxable_income(c2)                   # compute expected
        return float(val)                                     # return numeric

    up = perturbed(base, 1.0 + pct_delta)                     # +1% gross_income
    dn = perturbed(base, 1.0 - pct_delta)                     # -1% gross_income

    # Compute absolute differences vs baseline
    diff_up = abs(up - base)                                  # magnitude of change for +delta
    diff_dn = abs(dn - base)                                  # magnitude of change for -delta

    return {
        "baseline": base,                                      # original calculator answer
        "delta_pct": pct_delta,                                # perturbation percentage used
        "up_answer": up,                                       # +delta expected
        "down_answer": dn,                                     # -delta expected
        "abs_change_up": diff_up,                              # absolute change up
        "abs_change_down": diff_dn,                            # absolute change down
    }
