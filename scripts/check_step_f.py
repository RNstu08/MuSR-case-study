# scripts/check_step_f.py

from __future__ import annotations
import os                                                     # filesystem ops
import json                                                   # printing fallbacks
from datetime import datetime, timezone                       # UTC timestamp

# Try to import YAML; if unavailable, we'll fall back to JSONL
try:
    import yaml                                               # optional dependency for .yaml output
    HAS_YAML = True
except Exception:
    HAS_YAML = False

# Import our internal modules
from musr_case.gen.sampler import generate_cases              # Step F: new sampler
from musr_case.rules.calculator import compute_taxable_income # Step B: calculator
from musr_case.gen.planner import build_plan                  # Step C: planner
from musr_case.gen.cot_generator import generate_trace        # Step D: CoT generator
from musr_case.schemas import Item                            # wrapper schema for outputs


# 1) Parameters: number of cases and seed for reproducibility
N = 12                                                        # generate a dozen cases to start
SEED = 20250904                                               # fixed seed so your run is deterministic
YEAR = 2023                                                   # keep consistent with DE_2023 rules

# 2) Generate synthetic cases
cases = generate_cases(n=N, seed=SEED, year=YEAR)             # returns List[Case]

# 3) Ensure datasets directory exists
dataset_dir = os.path.join("src", "musr_case", "datasets")    # canonical location under package
os.makedirs(dataset_dir, exist_ok=True)                       # create path if missing

# 4) Save seeds to YAML (preferred) or JSONL (fallback)
yaml_path = os.path.join(dataset_dir, "seeds_autogen.yaml")   # preferred filename
jsonl_path = os.path.join(dataset_dir, "seeds_autogen.jsonl") # fallback filename

if HAS_YAML:                                                  # if PyYAML is installed
    # Convert cases to plain dicts via Pydantic
    serial = [c.model_dump() for c in cases]                  # list of plain dicts
    with open(yaml_path, "w", encoding="utf-8") as f:         # open YAML file for writing
        yaml.safe_dump(                                       # write safely
            {"created_at": datetime.now(timezone.utc).isoformat(),
             "count": len(serial),
             "cases": serial},
            f,
            sort_keys=False,
            allow_unicode=True,
        )
    save_msg = f"Saved {len(cases)} cases → {yaml_path}"      # build success message
else:
    # Fallback: write JSONL if yaml unavailable
    with open(jsonl_path, "w", encoding="utf-8") as f:        # open JSONL for writing
        for c in cases:                                       # iterate cases
            f.write(json.dumps(c.model_dump(), ensure_ascii=False) + "\n")  # one JSON per line
    save_msg = f"PyYAML not installed; saved {len(cases)} cases → {jsonl_path}"  # message

# 5) For quick inspection, run the pipeline for the first 3 cases
summaries = []                                                # store compact run results
for idx, case in enumerate(cases[:3]):                        # take first 3
    # B → calculator
    final_value, calc_trace = compute_taxable_income(case)    # compute & trace
    # C → planner
    plan = build_plan(calc_trace)                             # step skeleton
    # D → CoT
    trace = generate_trace(case, calc_trace, plan)            # reasoning steps + final

    # Wrap as Item (like we did in earlier steps)
    item = Item(
        case=case,
        calc_trace=calc_trace,
        plan=plan,
        trace=trace,
        provider_meta={"stage": "sampler-demo"},              # annotate the stage
        created_at=datetime.now(timezone.utc).isoformat(),    # timestamp in UTC
    )

    # Keep a compact summary for the console
    summaries.append({
        "title": case.title,
        "scenario": case.meta.get("scenario"),
        "gross_income": case.inputs.get("gross_income"),
        "deductible_slot": case.inputs.get("training_cost"),
        "job_related_flag": case.inputs.get("is_training_job_related"),
        "final_answer": item.trace.final_answer,
    })

# 6) Print summary and storage location
print(">>")
print(json.dumps({
    "saved": save_msg,                                        # where the seeds file went
    "sample_summaries": summaries,                            # a few compact run results
}, indent=2))
