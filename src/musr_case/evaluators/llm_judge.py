# src/musr_case/evaluators/llm_judge.py

from __future__ import annotations                              # typing
import os                                                       # env toggle
from typing import Dict, Any, List                              # typing
from musr_case.schemas import Item                              # dataset item
from musr_case.llm import get_llm                               # LLM provider

def judge_item(item: Item) -> Dict[str, Any]:
    """Ask an LLM to rate faithfulness/relevance/clarity of the reasoning."""
    # If judge disabled, return empty (caller will skip aggregating it)
    if os.getenv("MUSR_USE_LLM_JUDGE", "0").strip() != "1":     # toggle
        return {}                                               # no-op

    llm = get_llm()                                             # provider

    # Build compact context to avoid long prompts
    steps_preview: List[Dict[str, Any]] = [
        {"operation": s.operation, "text": s.text, "result": s.result}
        for s in (item.trace.steps if item.trace else [])
    ]                                                            # steps

    prompt = (
        "You are a strict tax-law reviewer. Rate this solution on 3 aspects (0..1):\n"
        "- faithfulness: Do steps follow from calculator truth and stay on-topic?\n"
        "- relevance: Do steps contribute to answering the question?\n"
        "- clarity: Are steps concise and readable?\n"
        "Return ONLY JSON: {\"faithfulness\": <0..1>, \"relevance\": <0..1>, \"clarity\": <0..1>, \"justification\": \"...\"}.\n\n"
        f"Title: {item.case.title}\n"
        f"Question: {item.case.question}\n"
        f"Steps: {steps_preview}\n"
        f"Final answer: {item.trace.final_answer if item.trace else None}\n"
    )

    schema_hint = {
        "type": "object",
        "properties": {
            "faithfulness": {"type": "number"},
            "relevance": {"type": "number"},
            "clarity": {"type": "number"},
            "justification": {"type": "string"}
        },
        "required": ["faithfulness", "relevance", "clarity", "justification"]
    }

    try:
        if hasattr(llm, "generate_json"):                         # prefer JSON
            data = llm.generate_json(prompt=prompt, json_schema=schema_hint)
        else:
            text = llm.generate_text(prompt)                      # text
            import json, re
            m = re.search(r'\{.*\}', text, flags=re.S)            # crude parse
            data = json.loads(m.group(0)) if m else {}            # dict
    except Exception:
        data = {}                                                 # failure → no-op

    # Basic post-validate and clamp 0..1
    def clamp(x: Any) -> float:
        try:
            v = float(x)
        except Exception:
            v = 0.0
        return max(0.0, min(1.0, v))

    return {
        "faithfulness": clamp(data.get("faithfulness", 0.0)),
        "relevance": clamp(data.get("relevance", 0.0)),
        "clarity": clamp(data.get("clarity", 0.0)),
        "justification": str(data.get("justification", "")),
    }
