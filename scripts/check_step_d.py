# scripts/check_step_d.py

from __future__ import annotations
import json                                       # pretty print to console
from datetime import datetime, timezone           # UTC timestamps
from musr_case.schemas import Case, Item          # core models
from musr_case.rules.calculator import compute_taxable_income  # Step B
from musr_case.gen.planner import build_plan      # Step C
from musr_case.gen.cot_generator import generate_trace  # Step D

# 1) Define a sample case (same as before for consistency)
case = Case(
    jurisdiction="DE",                             # jurisdiction: Germany
    tax_year=2023,                                 # year supported in our de_2023.yaml
    title="Freelancer with training expense",      # title
    narrative="A freelancer earned €60,000. Training cost €2,000. Are training costs deductible?",
    question="Compute taxable income and state whether training is deductible.",
    inputs={                                       # inputs the calculator expects
        "gross_income": 60000,
        "training_cost": 2000,
        "is_training_job_related": True
    },
    meta={"difficulty": "easy", "scenario": "freelancer_training"},  # arbitrary metadata
)

# 2) Ground truth via calculator (Step B)
final_value, calc_trace = compute_taxable_income(case)

# 3) Planner skeleton (Step C)
plan = build_plan(calc_trace)

# 4) CoT generator fills the plan into an executable reasoning trace (Step D)
trace = generate_trace(case, calc_trace, plan)

# 5) Wrap as an Item (as our repo’s typical artifact structure)
item = Item(
    case=case,                                   # attach case
    calc_trace=calc_trace,                       # attach calculator trace
    plan=plan,                                   # attach plan skeleton
    trace=trace,                                 # <-- new: full reasoning trace
    provider_meta={"stage": "cot-generator"},    # simple provenance tag
    created_at=datetime.now(timezone.utc).isoformat(),  # UTC timestamp
)

# 6) Print JSON for inspection (this is what we would save to dataset.jsonl)
print(">>")
print(json.dumps(item.model_dump(), indent=2))
