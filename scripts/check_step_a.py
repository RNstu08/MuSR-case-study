# scripts/check_step_a.py

from __future__ import annotations
from musr_case.schemas import (         # import our Step A models from musr_case
    Case, CalcNode, CalcTrace,
    Step, Plan, SoftAlternative,
    Trace, Item
)
import json                             # pretty print as JSON
from datetime import datetime           # timestamp


# --- Build a tiny demo case ---
case = Case(
    jurisdiction="DE",                  # Germany demo
    tax_year=2023,
    title="Freelancer with training expense",
    narrative="A freelancer earned €60,000. Training cost €2,000. Are training costs deductible?",
    question="Compute taxable income and state whether training is deductible.",
    inputs={"gross_income": 60000, "training_cost": 2000, "is_training_job_related": True},
    meta={"difficulty": "easy", "scenario": "freelancer_training"},
)

# --- Build a minimal calculator trace ---
n_gross = CalcNode(name="gross_income", op="input", inputs=[], value=60000, unit="EUR")
n_rule = CalcNode(name="training_cost_allowed", op="rule", inputs=[n_gross.id], value=True, notes="Job-related")
n_train = CalcNode(name="training_expense", op="input", inputs=[], value=2000, unit="EUR")
n_inter = CalcNode(name="intermediate", op="subtract", inputs=[n_gross.id, n_train.id], value=58000, unit="EUR")
n_final = CalcNode(name="taxable_income", op="final", inputs=[n_inter.id], value=58000, unit="EUR")
calc = CalcTrace(nodes=[n_gross, n_rule, n_train, n_inter, n_final], final_node_id=n_final.id)

# --- Plan (MuSR skeleton) ---
p1 = Step(operation="identify", inputs=[n_gross.id], text=None)
p2 = Step(operation="apply_rule", inputs=[n_rule.id], text=None)
p3 = Step(operation="compute", inputs=[n_gross.id, n_train.id], text=None)
p4 = Step(operation="conclude", inputs=[n_final.id], text=None)
plan = Plan(steps=[p1, p2, p3, p4])

# --- Executed trace (as if a model ran it) ---
t1 = Step(operation="identify", inputs=[n_gross.id], text="Identify gross income from records.", result=60000)
t2 = Step(operation="apply_rule", inputs=[n_rule.id], text="Training is job-related, so deductible.", result=True)
t3 = Step(operation="compute", inputs=[n_gross.id, n_train.id], text="Taxable base = 60000 - 2000.", result=58000)
t4 = Step(operation="conclude", inputs=[n_final.id], text="Taxable income is €58,000.", result=58000)
trace = Trace(
    steps=[t1, t2, t3, t4],
    final_answer=58000,
    final_confidence=0.93,
    soft_alternatives=[
        SoftAlternative(label="Training not deductible", probability=0.12, justification="If not job-related."),
        SoftAlternative(label="Cap on training applies", probability=0.08, justification="If annual cap exists."),
    ],
)

# --- Dataset item tying it all together ---
item = Item(
    case=case,
    calc_trace=calc,
    plan=plan,
    trace=trace,
    provider_meta={"provider": "mock"},
    created_at=datetime.utcnow().isoformat() + "Z",
)

# Print as pretty JSON to verify ALL defaults & ids render correctly
print(">>")
print(json.dumps(item.model_dump(), indent=2))
