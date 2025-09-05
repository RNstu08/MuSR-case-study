# scripts/qa_leakage.py

from __future__ import annotations  # allow forward type refs on old Python
import os                           # filesystem ops
import re                           # regex search for numbers
import json                         # print JSON to console
from typing import List, Dict, Any  # type hints

# We try to use YAML if available (our seeds are YAML).
try:
    import yaml                     # YAML loader
    HAS_YAML = True                 # flag for availability
except Exception:
    HAS_YAML = False                # fall back if missing

# Import our schemas & calculator so we can recompute true answers.
from musr_case.schemas import Case  # pydantic Case model
from musr_case.rules.calculator import compute_taxable_income  # ground truth engine


def _load_cases() -> List[Case]:
    """Load autogen seeds from YAML (preferred) or JSONL as fallback."""
    # Path to datasets dir relative to project root
    ds_dir = os.path.join("src", "musr_case", "datasets")  # datasets folder
    yaml_path = os.path.join(ds_dir, "seeds_autogen.yaml") # preferred seed file
    jsonl_path = os.path.join(ds_dir, "seeds_autogen.jsonl") # fallback seed file

    cases: List[Case] = []           # accumulate Case objects

    # Prefer YAML if library + file present
    if HAS_YAML and os.path.exists(yaml_path):   # check YAML path
        with open(yaml_path, "r", encoding="utf-8") as f:  # open file
            data = yaml.safe_load(f)            # parse YAML to dict
        for raw in data.get("cases", []):       # iterate raw dicts
            cases.append(Case(**raw))           # construct pydantic Case
        return cases                            # return list

    # Try JSONL fallback
    if os.path.exists(jsonl_path):              # if JSONL exists
        with open(jsonl_path, "r", encoding="utf-8") as f:  # open file
            for line in f:                      # each line is one case JSON
                cases.append(Case.model_validate_json(line)) # pydantic parse
        return cases                            # return list

    # If neither exists, guide the user
    raise FileNotFoundError("No seeds found. Run scripts\\check_step_f.py first to generate seeds_autogen.yaml.")


def _n_number_forms(x: float) -> List[str]:
    """Return number string variants we’ll search for (e.g., 47,092 / 47092 / 47 092)."""
    # Canonical integer form (we use int for taxes here)
    n = int(round(float(x)))                  # normalize to int
    s = str(n)                                # plain digits
    # Build common variants that might appear in text
    return list({
        s,                                    # 47092
        f"{n:,}".replace(",", ","),           # 47,092 (US)
        f"{n:,}".replace(",", " "),           # 47 092 (space)
        f"{n:,}".replace(",", "."),           # 47.092 (EU thousands dot)
    })


def main() -> None:
    """Load cases, recompute truths, and scan for leakage in narrative/question."""
    cases = _load_cases()                     # read autogen seeds
    flagged: List[Dict[str, Any]] = []        # where we store leakage hits

    for c in cases:                           # iterate each Case
        # Compute the expected final numeric answer from rules
        expected, _ = compute_taxable_income(c)  # numeric + trace (unused here)

        # Create number variants to search for inside text fields
        variants = _n_number_forms(expected)     # list of numeric strings

        # Build the concatenated prompt-like text we want to audit
        text = f"{c.title}\n{c.narrative}\n{c.question}"  # full concatenation
        # Normalize to a gentle form: strip currency symbols to reduce false negatives
        norm = text.replace("€", "").replace("EUR", "").lower()  # strip EUR markers

        # Check if any number variant appears in the text
        hit_variants = [v for v in variants if v.lower() in norm]  # simple substring match

        # Heuristic keyword hints that would be suspicious as leakage
        keyword_hits = [kw for kw in ["final answer", "answer:", "solution:", "is "] if kw in norm]  # crude hints

        # If suspicious, record details
        if hit_variants or keyword_hits:        # any hit triggers a flag
            flagged.append({
                "title": c.title,               # case title for context
                "scenario": c.meta.get("scenario"),  # scenario id
                "expected": expected,           # numeric expected
                "found_numbers": hit_variants,  # which number strings were found
                "keyword_hits": keyword_hits,   # which leakage keywords appeared
            })

    # Ensure outputs folder exists
    os.makedirs("outputs", exist_ok=True)       # create outputs if missing
    # Write a machine-readable report you can attach in submissions
    out_path = os.path.join("outputs", "qa_leakage_report.json")  # file path
    with open(out_path, "w", encoding="utf-8") as f:  # open for write
        json.dump({"flagged": flagged, "n_cases": len(cases)}, f, indent=2)  # dump JSON

    # Print summary for terminal
    print(">>")                                 # delimiter like prior steps
    print(json.dumps({"n_cases": len(cases), "n_flagged": len(flagged)}, indent=2))  # quick summary
    if flagged:                                 # if any leakage found
        print("\nSome cases may leak the final numeric answer in the text. See outputs\\qa_leakage_report.json")  # hint


if __name__ == "__main__":                      # script entry point
    main()                                      # run main
