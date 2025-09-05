# src/musr_case/gen/planner.py

from __future__ import annotations                     # future typing support
import os                                              # read env toggles
from typing import Dict, List, Set                     # typing helpers
from musr_case.schemas import (                        # Pydantic models
    CalcTrace, CalcNode, Plan, Step,
)
from musr_case.llm import get_llm                      # unified LLM client

# ---------------------------
# Operation mapping (fallback)
# ---------------------------
OP_MAP: Dict[str, str] = {                             # map calc ops → step.operation
    "input": "identify",
    "rule": "apply_rule",
    "add": "compute",
    "subtract": "compute",
    "multiply": "compute",
    "divide": "compute",
    "final": "conclude",
}

ALLOWED_OPS = {"identify", "apply_rule", "compute", "conclude", "exception", "aggregate"}

def _collect_relevant_nodes(trace: CalcTrace) -> List[CalcNode]:
    """Backtrack from final to include only nodes used by the result, keep stable order."""
    id_to_node: Dict[str, CalcNode] = {n.id: n for n in trace.nodes}           # id -> node
    id_to_index: Dict[str, int] = {n.id: i for i, n in enumerate(trace.nodes)} # id -> order
    if trace.final_node_id not in id_to_node:                                   # sanity
        raise ValueError(f"final_node_id {trace.final_node_id} not in nodes")
    needed: Set[str] = set()                                                    # required ids
    stack: List[str] = [trace.final_node_id]                                    # DFS seed
    while stack:                                                                # DFS
        nid = stack.pop()                                                       # node id
        if nid in needed:                                                       # skip dup
            continue                                                            # continue
        needed.add(nid)                                                         # mark
        for parent_id in id_to_node[nid].inputs:                                # parents
            if parent_id not in needed:                                         # unseen
                stack.append(parent_id)                                         # enqueue
    ordered_ids = sorted(needed, key=lambda k: id_to_index[k])                  # stable
    return [id_to_node[k] for k in ordered_ids]                                 # nodes

# ---------------------------
# Deterministic fallback plan
# ---------------------------
def build_plan(calc_trace: CalcTrace, default_confidence: float = 0.90, default_weight: float = 1.0) -> Plan:
    """Rule-derived, deterministic plan (no LLM)."""
    relevant: List[CalcNode] = _collect_relevant_nodes(calc_trace)              # nodes
    steps: List[Step] = []                                                      # out steps
    for node in relevant:                                                       # each node
        steps.append(                                                           # add step
            Step(
                operation=OP_MAP.get(node.op, "compute"),                       # mapped op
                inputs=list(node.inputs),                                       # keep graph refs
                text=None,                                                      # CoT fills
                result=None,                                                    # CoT fills
                confidence=default_confidence,                                  # default conf
                weight=default_weight,                                          # eval weight
            )
        )
    return Plan(steps=steps)                                                    # wrap plan

# ---------------------------
# LLM-backed plan (enabled via MUSR_USE_LLM_PLANNER)
# ---------------------------
def build_plan_llm(calc_trace: CalcTrace) -> Plan:
    """Ask the LLM to produce a MuSR plan (operation+inputs) from the calculator trace."""
    llm = get_llm()                                                             # provider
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
                    },
                    "required": ["operation", "inputs"]
                }
            }
        },
        "required": ["steps"]
    }
    nodes_preview = [
        {"id": n.id, "name": n.name, "op": n.op, "inputs": n.inputs}
        for n in calc_trace.nodes
    ]
    prompt = (
        "You are a planning assistant. Given a calculator trace (nodes with ops and inputs),\n"
        "produce a MuSR-style step plan that will guide a chain-of-thought. Each step should have:\n"
        "- operation ∈ {identify, apply_rule, compute, conclude}\n"
        "- inputs: list of calc node ids the step reads from.\n\n"
        f"Final node id: {calc_trace.final_node_id}\n"
        f"Nodes: {nodes_preview}\n\n"
        "Return ONLY compact JSON with the shape {\"steps\": [{\"operation\":..., \"inputs\": [...]}, ...]}."
    )
    try:
        if hasattr(llm, "generate_json"):
            data = llm.generate_json(prompt=prompt, json_schema=schema_hint)
        else:
            text = llm.generate_text(prompt)
            import json, re
            match = re.search(r'\{.*\}', text, flags=re.S)
            data = json.loads(match.group(0)) if match else {"steps": []}
    except Exception:
        return build_plan(calc_trace)                                           # fallback

    steps: List[Step] = []
    for s in data.get("steps", []):
        raw_op = str(s.get("operation", "compute")).lower()
        # normalize through OP_MAP first
        op = OP_MAP.get(raw_op, raw_op)
        # if still invalid, fallback to compute
        if op not in ALLOWED_OPS:
            op = "compute"
        steps.append(
            Step(
                operation=op,
                inputs=[str(x) for x in s.get("inputs", [])],
                text=None,
                result=None,
                confidence=0.90,
                weight=1.0,
            )
        )
    return Plan(steps=steps or build_plan(calc_trace).steps)

# ---------------------------
# Public entry points
# ---------------------------
def build_plan_from_calc_trace(calc_trace: CalcTrace) -> Plan:
    """Back-compat name kept for imports used in scripts."""
    return plan_from_calc_trace(calc_trace)

def plan_from_calc_trace(calc_trace: CalcTrace) -> Plan:
    """Switch between LLM plan and deterministic plan via env flag."""
    use_llm = os.getenv("MUSR_USE_LLM_PLANNER", "0").strip() == "1"
    if use_llm:
        return build_plan_llm(calc_trace)
    return build_plan(calc_trace)
