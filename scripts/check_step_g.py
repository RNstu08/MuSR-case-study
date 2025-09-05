# scripts/check_step_g.py

from __future__ import annotations
import os                                                        # filesystem
import json                                                      # printing JSON
from datetime import datetime, timezone                          # UTC timestamps

# Optional YAML read (we'll fallback to JSONL if missing)
try:
    import yaml                                                  # YAML loader
    HAS_YAML = True
except Exception:
    HAS_YAML = False

# Pipeline pieces we already built
from musr_case.schemas import Case, Item                         # types
from musr_case.rules.calculator import compute_taxable_income    # Step B
from musr_case.gen.planner import build_plan                     # Step C
from musr_case.gen.cot_generator import generate_trace           # Step D

# Evaluation runner we just created
from musr_case.evaluators.run_all import summarize_batch         # Step G aggregator


def _load_seeds() -> list[Case]:
    """Load seeds from YAML (preferred) or JSONL fallback."""
    ds_dir = os.path.join("src", "musr_case", "datasets")        # dataset folder
    yaml_path = os.path.join(ds_dir, "seeds_autogen.yaml")       # preferred
    jsonl_path = os.path.join(ds_dir, "seeds_autogen.jsonl")     # fallback

    cases: list[Case] = []                                       # collected Case objects

    if HAS_YAML and os.path.exists(yaml_path):                   # prefer YAML if present
        with open(yaml_path, "r", encoding="utf-8") as f:        # open YAML
            data = yaml.safe_load(f)                              # parse
        for raw in data.get("cases", []):                         # iterate entries
            cases.append(Case(**raw))                             # pydantic construction
        return cases                                              # return list

    # Else, try JSONL fallback
    if os.path.exists(jsonl_path):                                # if JSONL exists
        with open(jsonl_path, "r", encoding="utf-8") as f:        # open file
            for line in f:                                        # for each line
                cases.append(Case(**json.loads(line)))            # parse and append
        return cases                                              # return list

    # If neither exists, raise a clear error
    raise FileNotFoundError("No seeds_autogen.yaml or seeds_autogen.jsonl found. Run scripts\\check_step_f.py first.")


# 1) Load cases
cases = _load_seeds()                                            # read from Step F output

# 2) Build Items (calculator → planner → CoT)
items: list[Item] = []                                           # accumulator
for case in cases:                                               # for each Case
    # Calculator (truth)
    _final, calc_trace = compute_taxable_income(case)            # compute expected + trace
    # Planner (skeleton)
    plan = build_plan(calc_trace)                                # step plan
    # CoT generator (mock/deterministic)
    trace = generate_trace(case, calc_trace, plan)               # reasoning steps

    # Bundle into Item for evaluation
    items.append(Item(
        case=case,                                               # original case
        calc_trace=calc_trace,                                   # calculator trace
        plan=plan,                                               # plan steps
        trace=trace,                                             # model steps
        provider_meta={"stage": "eval-demo"},                    # annotate stage
        created_at=datetime.now(timezone.utc).isoformat(),       # timestamp
    ))

# 3) Evaluate batch
report = summarize_batch(items)                                  # aggregate metrics

# 4) Print compact JSON report
print(">>")
print(json.dumps(report, indent=2))                              # pretty-print
