# scripts/check_step_e.py

from __future__ import annotations
import json                                               # pretty console output
from datetime import datetime, timezone                   # UTC timestamps

from musr_case.schemas import Case, Item                  # core models (Step A)
from musr_case.rules.calculator import compute_taxable_income  # calculator (Step B)
from musr_case.gen.planner import build_plan             # planner (Step C)
from musr_case.gen.cot_generator import generate_trace   # plan-aligned CoT (Step D)
from musr_case.gen.critique import (                     # NEW: Step E critique/repair
    validate_trace,
    soft_score,
    repair_trace,
)

# 1) Define a sample case (same one we’ve been using)
case = Case(
    jurisdiction="DE",
    tax_year=2023,
    title="Freelancer with training expense",
    narrative="A freelancer earned €60,000. Training cost €2,000. Are training costs deductible?",
    question="Compute taxable income and state whether training is deductible.",
    inputs={
        "gross_income": 60000,
        "training_cost": 2000,
        "is_training_job_related": True
    },
    meta={"difficulty": "easy", "scenario": "freelancer_training"},
)

# 2) Ground truth via calculator (Step B)
final_value, calc_trace = compute_taxable_income(case)

# 3) Planner skeleton (Step C)
plan = build_plan(calc_trace)

# 4) Generate a plan-aligned reasoning trace (Step D)
trace = generate_trace(case, calc_trace, plan)

# 5) -- DEMO: Intentionally inject a small error into one step & the final answer --
#    Pick a mid-computation step (e.g., the "intermediate_income" step at index 4 in our examples)
if len(trace.steps) >= 5:
    trace.steps[4].result = 57000.0                           # wrong value on purpose (should be 58000.0)

#    Also corrupt the final answer to demonstrate that the repair always re-syncs it.
trace.final_answer = 48000.0                                  # wrong final answer on purpose

# 6) Validate & score BEFORE repair
mismatches_before = validate_trace(trace, calc_trace)         # list of (index, expected, actual)
score_before = soft_score(trace, calc_trace)                  # fraction of matching steps

# 7) Apply one-step repair (surgical correction)
repaired = repair_trace(trace, calc_trace, max_fixes=1)       # fix only one mismatch

# 8) Validate & score AFTER repair
mismatches_after = validate_trace(repaired, calc_trace)       # re-check mismatches post-fix
score_after = soft_score(repaired, calc_trace)                # new fraction of matching steps

# 9) Wrap the repaired result as an Item for inspection/saving
item = Item(
    case=case,                                               # original case
    calc_trace=calc_trace,                                   # ground-truth calculator trace
    plan=plan,                                               # plan skeleton
    trace=repaired,                                          # repaired reasoning trace
    provider_meta={
        "stage": "critique-repair",
        "mismatches_before": mismatches_before,              # for auditability
        "score_before": score_before,                        # soft score prior to fix
        "mismatches_after": mismatches_after,                # residual issues (if any)
        "score_after": score_after,                          # improved score
    },
    created_at=datetime.now(timezone.utc).isoformat(),       # UTC timestamp
)

# 10) Print a concise summary + the final Item JSON
print(">>")
print(json.dumps({
    "summary": {
        "mismatches_before": mismatches_before,
        "score_before": score_before,
        "mismatches_after": mismatches_after,
        "score_after": score_after,
        "final_answer": repaired.final_answer,
    },
    "item": item.model_dump()
}, indent=2))
