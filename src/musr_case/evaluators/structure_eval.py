# src/musr_case/evaluators/structure_eval.py

from __future__ import annotations
from typing import Dict, Any, List

from musr_case.schemas import Item                          # schema for input item


def structure_eval(item: Item) -> Dict[str, Any]:
    """
    Lightweight structural sanity checks:
      - plan exists and has steps
      - trace exists and has steps
      - each trace step has an operation and (if applicable) inputs list (can be empty)
      - plan referenced calc IDs exist in calc_trace
    Produces simple booleans and counts.
    """
    ok_plan = bool(item.plan and item.plan.steps)           # plan should exist and be non-empty
    ok_trace = bool(item.trace and item.trace.steps)        # trace should exist and be non-empty

    # Build a set of known calc IDs to validate references
    calc_ids = {node.id for node in item.calc_trace.nodes}  # set of all calc node ids

    bad_plan_inputs = 0                                     # count of invalid ids in plan steps
    if ok_plan:
        for st in item.plan.steps:                          # iterate plan steps
            for cid in st.inputs:                           # iterate each input string id
                if cid and cid not in calc_ids:             # if non-empty and unknown
                    bad_plan_inputs += 1                    # increment invalid count

    # Basic per-step operation presence
    missing_ops = sum(1 for st in item.trace.steps if not st.operation) if ok_trace else 0

    return {
        "plan_present": ok_plan,                             # True if plan exists
        "trace_present": ok_trace,                           # True if trace exists
        "bad_plan_inputs": bad_plan_inputs,                  # how many plan input ids are invalid
        "missing_operations_in_trace": missing_ops,          # how many trace steps lack an operation label
        "step_count": len(item.trace.steps) if ok_trace else 0,  # number of steps in trace
        "plan_step_count": len(item.plan.steps) if ok_plan else 0,  # number of steps in plan
    }
