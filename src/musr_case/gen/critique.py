from __future__ import annotations
import os
from typing import List, Tuple
from copy import deepcopy

from musr_case.schemas import Case, CalcTrace, Plan, Trace, Step
from musr_case.llm import get_llm


def _normalize(val):
    """Normalize values for comparison (handles str numbers)."""
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    try:
        return float(val)
    except Exception:
        return val


# -------- deterministic numeric comparator --------------
def _soft_score_vs_calc(calc: CalcTrace, trace: Trace) -> Tuple[float, List[Tuple[int, object, object]]]:
    id_to_node = {n.id: n for n in calc.nodes}
    mismatches: List[Tuple[int, object, object]] = []
    correct = 0
    total = 0

    for i, s in enumerate(trace.steps, 1):
        total += 1
        expected = None
        if s.inputs:
            ref = s.inputs[-1]
            if ref in id_to_node:
                expected = _normalize(id_to_node[ref].value)

        predicted = _normalize(s.result)

        if expected is None or predicted is None:
            continue

        if expected == predicted:
            correct += 1
        else:
            mismatches.append((i, s.result, expected))

    score = (correct / total) if total else 0.0
    return score, mismatches


def _numeric_repair(calc: CalcTrace, trace: Trace) -> Trace:
    """Patch the first mismatched step by replacing its result with calc's value."""
    score, mismatches = _soft_score_vs_calc(calc, trace)
    if not mismatches:
        return trace
    i, got, exp = mismatches[0]
    new = deepcopy(trace)
    new.steps[i - 1].result = exp
    if new.steps[i - 1].text:
        new.steps[i - 1].text += " (corrected)"
    return new


# ------------------ LLM critique path -------------------
def _llm_critique_and_repair(case: Case, calc: CalcTrace, plan: Plan, trace: Trace) -> Trace:
    llm = get_llm()
    nodes_preview = [
        {"id": n.id, "name": n.name, "op": n.op, "inputs": n.inputs, "value": n.value}
        for n in calc.nodes
    ]
    plan_preview = [{"operation": s.operation, "inputs": s.inputs} for s in plan.steps]
    steps_preview = [
        {"i": i + 1, "operation": s.operation, "inputs": s.inputs, "text": s.text, "result": s.result}
        for i, s in enumerate(trace.steps)
    ]

    schema_hint = {
        "type": "object",
        "properties": {
            "index_to_fix": {"type": "integer"},
            "new_step": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "result": {}
                },
                "required": ["text", "result"]
            }
        },
        "required": ["index_to_fix", "new_step"]
    }

    prompt = (
        "You are a tax-law critic. Compare the CoT steps to the calculator truth.\n"
        "Identify the FIRST incorrect step and propose a corrected one.\n"
        "Return ONLY JSON: {\"index_to_fix\": <1-based>, \"new_step\": {\"text\": \"...\", \"result\": ...}}.\n\n"
        f"Case: title={case.title}\n"
        f"Plan: {plan_preview}\n"
        f"Calculator nodes: {nodes_preview}\n"
        f"Trace steps: {steps_preview}\n"
    )

    try:
        if hasattr(llm, "generate_json"):
            data = llm.generate_json(prompt=prompt, json_schema=schema_hint)
        else:
            text = llm.generate_text(prompt)
            import json, re
            m = re.search(r'\{.*\}', text, flags=re.S)
            data = json.loads(m.group(0)) if m else {}
    except Exception:
        return _numeric_repair(calc, trace)

    if not data or "index_to_fix" not in data:
        return _numeric_repair(calc, trace)

    idx = int(data.get("index_to_fix", 0))
    if idx <= 0 or idx > len(trace.steps):
        return _numeric_repair(calc, trace)

    new = deepcopy(trace)
    new_text = str(data["new_step"].get("text", new.steps[idx - 1].text))
    new_result = _normalize(data["new_step"].get("result", new.steps[idx - 1].result))
    new.steps[idx - 1].text = new_text + " (corrected)"
    new.steps[idx - 1].result = new_result
    return new


# ------------------- public API -------------------------
def critique_and_repair(case: Case, calc_trace: CalcTrace, plan: Plan, trace: Trace) -> Trace:
    use_llm = os.getenv("MUSR_USE_LLM_CRITIQUE", "0").strip() == "1"
    if use_llm:
        return _llm_critique_and_repair(case, calc_trace, plan, trace)
    return _numeric_repair(calc_trace, trace)
