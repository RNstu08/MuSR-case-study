# src/musr_case/evaluators/run_all.py

from __future__ import annotations
from typing import Dict, Any, List
from dataclasses import dataclass
from datetime import datetime, timezone
import os

from musr_case.schemas import Item
from musr_case.evaluators.golden_eval import golden_eval
from musr_case.evaluators.soft_score_eval import soft_score_eval
from musr_case.evaluators.structure_eval import structure_eval
from musr_case.evaluators.robustness_eval import robustness_eval
from musr_case.evaluators.calibration_eval import calibration_eval
from musr_case.evaluators.diversity_eval import diversity_eval
from musr_case.evaluators.llm_judge import judge_item   # NEW


@dataclass
class EvalResult:
    """Aggregate structure for one item."""
    golden: Dict[str, Any]
    soft: Dict[str, Any]
    struct: Dict[str, Any]
    robust: Dict[str, Any]
    calib: Dict[str, Any]


def _normalize_final_answer(raw: Any) -> float | None:
    """
    Normalize Groq's final_answer into a float if possible.
    Handles dicts ({"value": ...}), strings, etc.
    """
    val = raw
    if isinstance(val, dict):
        if "value" in val:
            val = val["value"]
        elif "answer" in val:
            val = val["answer"]
        else:
            return None
    if isinstance(val, str):
        try:
            val = float(val)
        except Exception:
            return None
    if isinstance(val, (int, float)):
        return float(val)
    return None


def evaluate_item(item: Item) -> EvalResult:
    """Run all per-item evaluators and return a structured result."""
    return EvalResult(
        golden=golden_eval(item),
        soft=soft_score_eval(item),
        struct=structure_eval(item),
        robust=robustness_eval(item),
        calib=calibration_eval(item),
    )


def summarize_batch(items: List[Item]) -> Dict[str, Any]:
    """
    Summarize a list of items into a compact batch report.
    Includes diversity + optional LLM judge.
    """
    per_item = [evaluate_item(it) for it in items]
    n = len(per_item)

    # --- Golden accuracy ---
    golden_correct = 0
    for it, res in zip(items, per_item):
        expected = res.golden.get("expected")
        pred_raw = it.trace.final_answer if it.trace else None
        pred = _normalize_final_answer(pred_raw)
        if pred is not None and expected is not None and abs(pred - expected) < 1e-6:
            golden_correct += 1
    golden_acc = golden_correct / n if n else 0.0

    # --- Soft score avg ---
    soft_avg = (sum(r.soft["soft_score"] for r in per_item) / n) if n else 0.0

    # --- Calibration avg Brier ---
    brier_avg = (sum(r.calib["brier"] for r in per_item) / n) if n else 0.0

    # --- Structure counts ---
    plan_missing = sum(1 for r in per_item if not r.struct["plan_present"])
    trace_missing = sum(1 for r in per_item if not r.struct["trace_present"])

    # --- Diversity ---
    cases = [it.case for it in items]
    diversity = diversity_eval(cases)

    # --- Optional: LLM judge ---
    judge_enabled = os.getenv("MUSR_USE_LLM_JUDGE", "0").strip() == "1"
    judge_scores = []
    if judge_enabled:
        for it in items:
            j = judge_item(it)
            if j:
                judge_scores.append(j)

    def _avg(key: str) -> float:
        vals = [s[key] for s in judge_scores if key in s]
        return (sum(vals) / len(vals)) if vals else 0.0

    judge_summary = {
        "enabled": judge_enabled,
        "faithfulness_avg": _avg("faithfulness"),
        "relevance_avg": _avg("relevance"),
        "clarity_avg": _avg("clarity"),
        "n_judged": len(judge_scores),
    }

    # --- Final summary dict ---
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "n_items": n,
        "golden_accuracy": golden_acc,
        "soft_score_avg": soft_avg,
        "brier_avg": brier_avg,
        "structure": {
            "plan_missing": plan_missing,
            "trace_missing": trace_missing,
        },
        "diversity": diversity,
        "judge": judge_summary,
        "samples": [
            {
                "title": it.case.title,
                "scenario": it.case.meta.get("scenario"),
                "golden": res.golden,
                "soft": res.soft,
                "calib": res.calib,
                "robust": {
                    "abs_change_up": res.robust["abs_change_up"],
                    "abs_change_down": res.robust["abs_change_down"],
                },
                "predicted_raw": it.trace.final_answer if it.trace else None,
                "predicted_coerced": _normalize_final_answer(
                    it.trace.final_answer if it.trace else None
                ),
            }
            for it, res in zip(items[:3], per_item[:3])
        ],
    }
    return summary
