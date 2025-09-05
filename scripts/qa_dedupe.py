# scripts/qa_dedupe.py

from __future__ import annotations           # future typing
import os                                    # filesystem ops
import json                                  # write JSON
from typing import List, Dict, Any, Tuple    # type hints
from difflib import SequenceMatcher          # stdlib fuzzy ratio

# YAML is optional; we fall back to JSONL
try:
    import yaml                              # YAML loader
    HAS_YAML = True
except Exception:
    HAS_YAML = False

from musr_case.schemas import Case           # our Case schema


def _load_cases() -> List[Case]:
    """Load autogen seeds from YAML (preferred) or JSONL fallback."""
    ds_dir = os.path.join("src", "musr_case", "datasets")     # datasets folder
    yaml_path = os.path.join(ds_dir, "seeds_autogen.yaml")    # YAML seeds
    jsonl_path = os.path.join(ds_dir, "seeds_autogen.jsonl")  # JSONL seeds

    cases: List[Case] = []                                    # accumulation list

    if HAS_YAML and os.path.exists(yaml_path):                # prefer YAML
        with open(yaml_path, "r", encoding="utf-8") as f:     # open YAML
            data = yaml.safe_load(f)                          # parse to dict
        for raw in data.get("cases", []):                     # iterate stored cases
            cases.append(Case(**raw))                         # pydantic Case
        return cases                                          # return list

    if os.path.exists(jsonl_path):                            # fallback JSONL
        with open(jsonl_path, "r", encoding="utf-8") as f:    # open file
            for line in f:                                    # iterate lines
                cases.append(Case.model_validate_json(line))  # parse pydantic
        return cases                                          # return list

    raise FileNotFoundError("No seeds found. Run scripts\\check_step_f.py first.")


def _norm(s: str) -> str:
    """Normalize strings to improve dedupe robustness."""
    return " ".join((s or "").lower().split())                # lowercase + compress spaces


def main(threshold: float = 0.9) -> None:
    """Pairwise compare cases; report pairs whose combined text is > threshold similar."""
    cases = _load_cases()                                     # load cases
    N = len(cases)                                            # count cases
    pairs: List[Dict[str, Any]] = []                          # similar pairs found

    # Precompute normalized text per case
    texts: List[str] = []                                     # normalized strings
    for c in cases:
        blob = f"{c.title}\n{c.narrative}\n{c.question}"      # key texts
        texts.append(_norm(blob))                             # normalized blob

    # Compare every i<j pair (O(N^2) is fine for small N)
    for i in range(N):                                        # first index
        for j in range(i + 1, N):                             # second index
            r = SequenceMatcher(None, texts[i], texts[j]).ratio()  # similarity in [0,1]
            if r >= threshold:                                # flag when above threshold
                pairs.append({
                    "i": i,                                   # left index
                    "j": j,                                   # right index
                    "similarity": round(r, 3),                # rounded similarity
                    "title_i": cases[i].title,                # titles for context
                    "title_j": cases[j].title,
                    "scenario_i": cases[i].meta.get("scenario"),  # scenarios
                    "scenario_j": cases[j].meta.get("scenario"),
                })

    # Ensure outputs folder exists
    os.makedirs("outputs", exist_ok=True)                     # create outputs dir
    out_path = os.path.join("outputs", "qa_dedupe_report.json")   # output file path
    with open(out_path, "w", encoding="utf-8") as f:          # open file
        json.dump({"pairs": pairs, "n_cases": N, "threshold": threshold}, f, indent=2)  # dump report

    # Print terminal summary
    print(">>")                                               # delimiter
    print(json.dumps({"n_cases": N, "n_pairs": len(pairs), "threshold": threshold}, indent=2))  # quick summary
    if pairs:                                                 # if any duplicates found
        print("\nNear-duplicates detected. See outputs\\qa_dedupe_report.json for details.")     # pointer


if __name__ == "__main__":                                    # entry point
    main()                                                    # run with default threshold
