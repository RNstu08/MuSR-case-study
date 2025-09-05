# src/musr_case/gen/cot_generator.py

from __future__ import annotations                               # future typing
import os                                                        # env toggles
from typing import List, Dict                                    # typing
from musr_case.schemas import (                                  # models
    Case, CalcTrace, CalcNode, Plan, Step, Trace, SoftAlternative
)
from musr_case.llm import get_llm                                # unified LLM


# ---------- helpers (fallbacks used if LLM disabled/unavailable) ------------
def _collect_relevant_nodes(trace: CalcTrace) -> List[CalcNode]:
    """Backtrack from final to include only nodes used by the result, keep order."""
    id_to_node: Dict[str, CalcNode] = {n.id: n for n in trace.nodes}
    id_to_index: Dict[str, int] = {n.id: i for i, n in enumerate(trace.nodes)}
    if trace.final_node_id not in id_to_node:
        raise ValueError(f"final_node_id {trace.final_node_id} missing")
    needed: set[str] = set()
    stack: List[str] = [trace.final_node_id]
    while stack:
        nid = stack.pop()
        if nid in needed:
            continue
        needed.add(nid)
        for parent in id_to_node[nid].inputs:
            if parent not in needed:
                stack.append(parent)
    ordered = sorted(list(needed), key=lambda k: id_to_index[k])
    return [id_to_node[k] for k in ordered]


def _op_to_default_text(op: str, node_name: str) -> str:
    """Deterministic line for each operation (used if LLM disabled)."""
    if op == "identify":   return f"Identify {node_name} from provided records."
    if op == "apply_rule": return f"Apply rule logic for {node_name}."
    if op == "compute":    return f"Compute {node_name} based on the prior values."
    if op == "conclude":   return f"Conclude {node_name} from the computed components."
    return f"Process {node_name}."


# --------------------------- LLM path ---------------------------------------

# Map calc/LLM ops → allowed Step ops
_OP_NORMALIZE = {
    "input": "identify",
    "rule": "apply_rule",
    "add": "compute",
    "subtract": "compute",
    "multiply": "compute",
    "divide": "compute",
    "final": "conclude",
}


def _cot_with_llm(case: Case, calc_trace: CalcTrace, plan: Plan) -> Trace:
    """Ask the LLM to write step texts/results aligned to the plan, and soft alternatives."""
    llm = get_llm()

    nodes_preview = [
        {"id": n.id, "name": n.name, "op": n.op, "inputs": n.inputs, "value": n.value}
        for n in calc_trace.nodes
    ]

    plan_preview = [
        {"operation": s.operation, "inputs": s.inputs}
        for s in plan.steps
    ]

    schema_hint = {
        "type": "object",
        "properties": {
            "steps": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "inputs": {"type": "array", "items": {"type": "string"}},
                        "text": {"type": "string"},
                        "result": {},
                        "confidence": {"type": "number"}
                    },
                    "required": ["operation", "inputs", "text", "result"]
                }
            },
            "final_answer": {},
            "final_confidence": {"type": "number"},
            "soft_alternatives": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "label": {"type": "string"},
                        "probability": {"type": "number"},
                        "justification": {"type": "string"},
                    },
                    "required": ["label", "probability", "justification"]
                }
            }
        },
        "required": ["steps", "final_answer", "soft_alternatives"]
    }

    prompt = (
        "You are a tax law reasoning model. Use the calculator trace (truth) and the step plan.\n"
        "Write concise chain-of-thought steps with:\n"
        "- operation exactly as given in the plan\n"
        "- short text (1 line)\n"
        "- result (copy from calculator if numeric/boolean)\n"
        "- confidence in [0,1]\n\n"
        f"Case: title={case.title}\n"
        f"Narrative: {case.narrative}\n"
        f"Question: {case.question}\n\n"
        f"Plan: {plan_preview}\n"
        f"Calculator nodes: {nodes_preview}\n"
        f"Final node id: {calc_trace.final_node_id}\n\n"
        "Return ONLY JSON with keys: steps, final_answer, final_confidence, soft_alternatives."
    )

    try:
        if hasattr(llm, "generate_json"):
            data = llm.generate_json(prompt=prompt, json_schema=schema_hint)
        else:
            text = llm.generate_text(prompt)
            import json, re
            match = re.search(r'\{.*\}', text, flags=re.S)
            data = json.loads(match.group(0)) if match else {}
    except Exception:
        data = {}

    if not data or "steps" not in data:
        return _cot_fallback(case, calc_trace, plan)

    out_steps: List[Step] = []
    for ps in data.get("steps", []):
        op_raw = str(ps.get("operation", "compute"))
        operation = _OP_NORMALIZE.get(op_raw, op_raw)  # normalize op

        out_steps.append(
            Step(
                operation=operation,
                inputs=[str(x) for x in ps.get("inputs", [])],
                text=str(ps.get("text", "")),
                result=ps.get("result", None),
                confidence=float(ps.get("confidence", 0.9)),
                weight=1.0,
            )
        )

    soft: List[SoftAlternative] = []
    for alt in data.get("soft_alternatives", []):
        soft.append(
            SoftAlternative(
                label=str(alt.get("label", "")),
                probability=float(alt.get("probability", 0.05)),
                justification=str(alt.get("justification", "")),
            )
        )

    final_answer = data.get("final_answer", None)
    final_conf = float(data.get("final_confidence", 0.9))

    return Trace(
        steps=out_steps,
        final_answer=final_answer,
        final_confidence=final_conf,
        soft_alternatives=soft,
    )


# --------------------------- deterministic fallback -------------------------
def _cot_fallback(case: Case, calc_trace: CalcTrace, plan: Plan) -> Trace:
    """Previous deterministic behavior (Step D baseline)."""
    id_to_node: Dict[str, CalcNode] = {n.id: n for n in calc_trace.nodes}
    relevant_nodes: List[CalcNode] = _collect_relevant_nodes(calc_trace)
    out_steps: List[Step] = []
    for idx, plan_step in enumerate(plan.steps):
        node = None
        if plan_step.inputs:
            node = id_to_node.get(plan_step.inputs[-1])
        if node is None and idx < len(relevant_nodes):
            node = relevant_nodes[idx]
        name = node.name if node else "value"
        text = _op_to_default_text(plan_step.operation, name)
        result = node.value if node is not None else None
        out_steps.append(
            Step(
                operation=plan_step.operation,
                inputs=list(plan_step.inputs),
                text=text,
                result=result,
                confidence=plan_step.confidence,
                weight=plan_step.weight,
            )
        )
    final_answer = id_to_node[calc_trace.final_node_id].value
    soft = [
        SoftAlternative(label="Training not deductible", probability=0.10,
                        justification="If training were not job-related."),
        SoftAlternative(label="Training capped", probability=0.05,
                        justification="If a yearly cap applied."),
    ]
    return Trace(
        steps=out_steps,
        final_answer=final_answer,
        final_confidence=0.90,
        soft_alternatives=soft,
    )


# --------------------------- public API -------------------------------------
def generate_trace_from_plan(case: Case, calc_trace: CalcTrace, plan: Plan) -> Trace:
    """Switch between LLM CoT and deterministic CoT via env flag."""
    use_llm = os.getenv("MUSR_USE_LLM_COT", "0").strip() == "1"
    if use_llm:
        return _cot_with_llm(case, calc_trace, plan)
    return _cot_fallback(case, calc_trace, plan)


def generate_trace(case: Case, calc_trace: CalcTrace, plan: Plan) -> Trace:
    """Legacy alias."""
    return generate_trace_from_plan(case, calc_trace, plan)
