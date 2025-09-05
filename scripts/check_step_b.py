# scripts/check_step_b.py

from __future__ import annotations
import json                                       # for pretty printing
from datetime import datetime, timezone           # timezone-aware UTC
from musr_case.schemas import Case, Item          # Step A models
from musr_case.rules.calculator import compute_taxable_income  # our Step B function
from musr_case.schemas import Trace, Step, SoftAlternative      # to build a tiny synthetic trace


# 1) Build a simple case that matches our YAML input keys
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

# 2) Run the rule-based calculator
final_number, calc_trace = compute_taxable_income(case)

# 3) Simulate a tiny executed trace that "agrees" with calculator
t_ident = Step(operation="identify", inputs=[calc_trace.nodes[0].id], text="Identify gross income.", result=60000)
t_rule  = Step(operation="apply_rule", inputs=[calc_trace.nodes[1].id], text="Training deductible per rule.", result=True)
t_comp  = Step(operation="compute", inputs=[calc_trace.nodes[2].id], text="Deduct training from income.", result=58000)
t_conc  = Step(operation="conclude", inputs=[calc_trace.final_node_id], text="Apply basic allowance → taxable income.", result=final_number)
trace = Trace(
    steps=[t_ident, t_rule, t_comp, t_conc],
    final_answer=final_number,
    final_confidence=0.92,
    soft_alternatives=[
        SoftAlternative(label="Training not deductible", probability=0.10, justification="If not job-related"),
        SoftAlternative(label="Training capped", probability=0.05, justification="If cap exists"),
    ]
)

# 4) Tie it into an Item and print (mirrors how we’ll store rows later)
item = Item(
    case=case,
    calc_trace=calc_trace,
    trace=trace,
    provider_meta={"provider": "rule-calculator"},
    created_at=datetime.now(timezone.utc).isoformat(),  # timezone-aware UTC (no deprecation warnings)
)

print(">>")
print(json.dumps(item.model_dump(), indent=2))
