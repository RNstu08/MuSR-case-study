# scripts/check_step_c.py

from __future__ import annotations
import json                                        # pretty print JSON
from datetime import datetime, timezone            # timezone-aware timestamps
from musr_case.schemas import Case, Item           # core models
from musr_case.rules.calculator import compute_taxable_income  # Step B calculator
from musr_case.gen.planner import build_plan       # Step C planner


# 1) Build a sample Case (same keys the YAML expects)
case = Case(
    jurisdiction="DE",                              # Germany (matches de_2023.yaml)
    tax_year=2023,                                  # tax year in the rules
    title="Freelancer with training expense",       # short title
    narrative="A freelancer earned €60,000. Training cost €2,000. Are training costs deductible?",
    question="Compute taxable income and state whether training is deductible.",
    inputs={                                        # the input keys must match the YAML config
        "gross_income": 60000,                      # income amount
        "training_cost": 2000,                      # training expense amount
        "is_training_job_related": True             # job-related flag
    },
    meta={"difficulty": "easy", "scenario": "freelancer_training"},  # arbitrary metadata
)

# 2) Compute the programmatic ground truth and the full CalcTrace
final_number, calc_trace = compute_taxable_income(case)

# 3) Build the MuSR Plan (sequence of skeleton Steps) from the CalcTrace
plan = build_plan(calc_trace)

# 4) Package into an Item so it mirrors our repository’s typical row structure
item = Item(
    case=case,                                      # attach the case
    calc_trace=calc_trace,                          # attach the calculator trace
    plan=plan,                                      # <-- the plan we just built (Step C output)
    trace=None,                                     # CoT execution comes later (Steps D/E)
    provider_meta={"stage": "planner"},             # annotate which stage produced this
    created_at=datetime.now(timezone.utc).isoformat(),  # UTC timestamp, no deprecation warnings
)

# 5) Print as JSON for inspection
print(">>")
print(json.dumps(item.model_dump(), indent=2))
