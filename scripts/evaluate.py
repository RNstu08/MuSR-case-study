# scripts/evaluate.py
from __future__ import annotations                         # modern typing
import json                                                # read/write json
import os                                                  # filesystem ops
from statistics import mean                                # quick stats
from typing import List, Dict, Any                         # type hints
from musr_case.schemas import Item                         # pydantic models
from musr_case.rules.calculator import compute_taxable_income  # ground truth


def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    """Read a JSONL into a list of dicts."""
    rows: List[Dict[str, Any]] = []                        # accumulator
    with open(path, "r", encoding="utf-8") as f:           # open file
        for line in f:                                     # iterate lines
            line = line.strip()                            # trim whitespace
            if line:                                       # skip blanks
                rows.append(json.loads(line))              # parse and add
    return rows                                            # return list


def _brier_score(confidences: List[float], corrects: List[int]) -> float:
    """Simple mean Brier for binary outcomes from confidences."""
    vals = []                                              # list of squared errors
    for p, y in zip(confidences, corrects):                # pair conf with 0/1 truth
        vals.append((p - y) ** 2)                          # squared error
    return mean(vals) if vals else 0.0                     # mean or 0


def main() -> None:
    # Paths
    in_path = os.path.join("outputs", "dataset.jsonl")     # default dataset location
    out_path = os.path.join("outputs", "report.json")      # where we write metrics
    os.makedirs("outputs", exist_ok=True)                  # ensure outputs folder

    # Load items
    raw = _read_jsonl(in_path)                             # read dataset
    items = [Item(**r) for r in raw]                       # pydantic validate

    # Global collectors
    golden_hits = []                                       # true/false per item
    soft_scores = []                                       # soft score per item
    briers = []                                            # brier per item
    plan_missing = 0                                       # count missing plans
    trace_missing = 0                                      # count missing traces

    samples = []                                           # small sample dump

    for it in items:                                       # iterate dataset
        # --- Golden accuracy ---
        expected, _ = compute_taxable_income(it.case)      # numeric truth
        pred_raw = it.trace.final_answer if it.trace else None  # keep raw
        pred = pred_raw                                    # working copy

        # normalize pred → float if possible
        if isinstance(pred, dict):
            if "value" in pred:
                pred = pred["value"]
            elif "answer" in pred:
                pred = pred["answer"]
            else:
                pred = None
        if isinstance(pred, str):
            try:
                pred = float(pred)
            except Exception:
                pred = None

        correct = (pred is not None and abs(pred - expected) < 1e-6)
        golden_hits.append(1.0 if correct else 0.0)

        # --- Soft score ---
        soft_correct = 0.0
        soft_total = 0.0
        if it.trace and it.plan:
            for idx, st in enumerate(it.trace.steps, start=1):
                if st.inputs:
                    last = st.inputs[-1]
                    truth = None
                    for n in it.calc_trace.nodes:
                        if n.id == last:
                            truth = n.value
                            break
                    if truth is not None:
                        soft_total += st.weight
                        if st.result == truth:
                            soft_correct += st.weight
        soft = (soft_correct / soft_total) if soft_total else 0.0
        soft_scores.append(soft)

        # --- Calibration proxy (Brier) ---
        confs: List[float] = []
        outs: List[int] = []
        if it.trace and it.plan:
            for st in it.trace.steps:
                if st.inputs:
                    last = st.inputs[-1]
                    truth = None
                    for n in it.calc_trace.nodes:
                        if n.id == last:
                            truth = n.value
                            break
                    if truth is not None:
                        outs.append(1 if st.result == truth else 0)
                        confs.append(float(st.confidence or 0.5))
        briers.append(_brier_score(confs, outs))

        # --- Structure presence ---
        if not it.plan:
            plan_missing += 1
        if not it.trace:
            trace_missing += 1

        # --- Sample dump (first 3 only) ---
        if len(samples) < 3:
            samples.append({
                "title": it.case.title,
                "scenario": it.case.meta.get("scenario") if it.case.meta else None,
                "golden": {
                    "correct": bool(correct),
                    "expected": expected,
                    "predicted_raw": pred_raw,             # keep raw from Groq
                    "predicted_coerced": pred,             # coerced numeric
                    "abs_err": abs(pred - expected) if pred is not None else None,
                },
                "soft": {
                    "soft_score": soft,
                    "checked_steps": soft_total or 0.0,
                },
                "calib": {
                    "brier": briers[-1],
                    "avg_confidence": mean(confs) if confs else None,
                    "accuracy": mean(outs) if outs else None,
                    "n_scored": len(outs),
                }
            })

    # --- Final report dict ---
    report = {
        "created_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
        "n_items": len(items),
        "golden_accuracy": mean(golden_hits) if golden_hits else 0.0,
        "soft_score_avg": mean(soft_scores) if soft_scores else 0.0,
        "brier_avg": mean(briers) if briers else 0.0,
        "structure": {
            "plan_missing": plan_missing,
            "trace_missing": trace_missing,
        },
        "samples": samples,
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # quick console summary
    print(">>")
    print(json.dumps({
        "written": out_path,
        "n_items": len(items),
        "golden_accuracy": report["golden_accuracy"],
        "soft_score_avg": report["soft_score_avg"],
        "brier_avg": report["brier_avg"],
    }, indent=2))


if __name__ == "__main__":
    main()
