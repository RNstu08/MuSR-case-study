# scripts/dataset_card.py

from __future__ import annotations         # future typing
import os                                  # filesystem ops
import json                                # JSON dump
from typing import List, Dict, Any         # type hints
from datetime import datetime, timezone    # UTC timestamp

# Optional YAML loader; we fall back to JSONL if needed
try:
    import yaml                            # YAML loader
    HAS_YAML = True
except Exception:
    HAS_YAML = False

from musr_case.schemas import Case         # Case schema
from musr_case.rules.calculator import compute_taxable_income  # for example rows


def _load_cases() -> List[Case]:
    """Load generated seeds for documentation stats."""
    ds_dir = os.path.join("src", "musr_case", "datasets")      # datasets dir
    yaml_path = os.path.join(ds_dir, "seeds_autogen.yaml")     # YAML seeds
    jsonl_path = os.path.join(ds_dir, "seeds_autogen.jsonl")   # JSONL seeds

    cases: List[Case] = []                                     # accumulator

    if HAS_YAML and os.path.exists(yaml_path):                 # prefer YAML
        with open(yaml_path, "r", encoding="utf-8") as f:      # open YAML
            data = yaml.safe_load(f)                           # parse dict
        for raw in data.get("cases", []):                      # iterate
            cases.append(Case(**raw))                          # build Case
        return cases                                           # return list

    if os.path.exists(jsonl_path):                             # fallback JSONL
        with open(jsonl_path, "r", encoding="utf-8") as f:     # open file
            for line in f:                                     # iterate lines
                cases.append(Case.model_validate_json(line))   # parse pydantic
        return cases                                           # return list

    raise FileNotFoundError("No seeds found. Run scripts\\check_step_f.py first to generate seeds_autogen.yaml.")


def main() -> None:
    """Create a dataset card with automatically filled stats and 3 example rows."""
    cases = _load_cases()                                      # load cases
    n = len(cases)                                             # number of cases
    scenarios: Dict[str, int] = {}                             # scenario histogram
    for c in cases:                                            # build histogram
        sc = str(c.meta.get("scenario", "unknown"))            # scenario label
        scenarios[sc] = scenarios.get(sc, 0) + 1               # increment count

    # Make a few example rows with expected answers
    examples: List[Dict[str, Any]] = []                        # list to render
    for c in cases[:3]:                                        # first three examples
        expected, _ = compute_taxable_income(c)                # compute truth
        examples.append({
            "title": c.title,                                  # title of case
            "scenario": c.meta.get("scenario"),                # scenario id
            "jurisdiction": c.jurisdiction,                    # DE etc.
            "tax_year": c.tax_year,                            # year
            "question": c.question,                            # question text
            "expected_answer": expected,                       # numeric expected
        })

    # Ensure outputs dir
    os.makedirs("outputs", exist_ok=True)                      # create outputs folder
    path = os.path.join("outputs", "dataset_card.md")          # target markdown path

    # Build markdown content
    md = []
    md.append(f"# MuSR Tax Law Synthetic Dataset\n")            # title
    md.append(f"_Generated: {datetime.now(timezone.utc).isoformat()}_\n")  # timestamp
    md.append("\n## Motivation\n")                              # section: motivation
    md.append("This dataset supports evaluation of **multistep soft reasoning** (MuSR) ")
    md.append("in complex **Tax Law** scenarios. Each case includes a programmatic ")
    md.append("ground-truth calculator and a planner-aligned chain-of-thought to enable ")
    md.append("partial-credit scoring and surgical repair of reasoning steps.\n")

    md.append("\n## Composition\n")                             # section: composition
    ds_path = os.path.join("outputs", "dataset.jsonl")          # generated items
    n_items = 0
    if os.path.exists(ds_path):
        with open(ds_path, "r", encoding="utf-8") as f:
            n_items = sum(1 for line in f if line.strip())
    md.append(f"- **Seed cases** (`src/musr_case/datasets/seeds_autogen.yaml`): {n}\n")
    md.append(f"- **Generated items** (`outputs/dataset.jsonl`): {n_items}\n")
    md.append("- **Scenarios** (seed cases):\n")                             # scenarios list
    for k, v in scenarios.items():                              # walk histogram
        md.append(f"  - {k}: {v}\n")                            # bullet
    md.append("- **Jurisdiction:** DE (extensible)\n")          # jurisdiction
    md.append("- **Year(s):** 2023 (extensible)\n")             # years

    md.append("\n## Data Fields\n")                             # section: fields
    md.append("- `Case`: `id`, `jurisdiction`, `tax_year`, `title`, `narrative`, `question`, `inputs`, `meta`\n")
    md.append("- `CalcTrace`: list of `CalcNode{ id, name, op, inputs, value, unit, notes }`\n")
    md.append("- `Plan`: list of `Step{ operation, inputs, confidence, weight }`\n")
    md.append("- `Trace`: list of `Step{ operation, inputs, text, result, confidence, weight }`, `final_answer`, `soft_alternatives`\n")

    md.append("\n## Intended Use\n")                             # section: use
    md.append("Benchmarking and improving GenAI reasoning systems for tax law, focusing on ")
    md.append("faithfulness, partial credit, repairability, and calibration.\n")

    md.append("\n## Generation Pipeline\n")                      # section: pipeline
    md.append("1. Rules-based **calculator** (ground truth)\n")
    md.append("2. **Planner** maps calculator trace → step plan\n")
    md.append("3. **CoT generator** produces reasoning aligned to plan\n")
    md.append("4. **Soft alternatives** capture MuSR-style uncertainty\n")
    md.append("5. **Critique/repair** fixes small errors automatically\n")

    md.append("\n## Quality Assurance\n")                        # section: QA
    md.append("- **Leakage check:** `scripts/qa_leakage.py` ensures final numeric answers are not present in prompts.\n")
    md.append("- **Dedup check:** `scripts/qa_dedupe.py` flags near-duplicate cases above a similarity threshold.\n")
    md.append("- **Evaluations:** golden accuracy, soft score, calibration, robustness, structure.\n")

    md.append("\n## Examples (first 3)\n")                       # section: examples
    for ex in examples:                                          # iterate examples
        md.append(f"- **{ex['title']}** ({ex['scenario']}, {ex['jurisdiction']}-{ex['tax_year']}):\n")
        md.append(f"  - Q: {ex['question']}\n")
        md.append(f"  - Expected: **{ex['expected_answer']}**\n")

    md.append("\n## Risks & Limitations\n")                      # section: risks
    md.append("- Synthetic cases may not capture all edge cases in real filings.\n")
    md.append("- Current rules focus on a minimal DE 2023 subset; extend the rules for broader coverage.\n")
    md.append("- CoT is planner-aligned; out-of-plan creativity is limited by design for faithfulness.\n")

    md.append("\n## Maintenance\n")                              # section: maintenance
    md.append("- Extend `rules/*.yaml` and `rules/calculator.py` for new jurisdictions/years.\n")
    md.append("- Add prompts in `domain/prompts` for new reasoning styles.\n")
    md.append("- Re-run QA scripts and regenerate this card when cases change.\n")

    # Write the file
    with open(path, "w", encoding="utf-8") as f:                 # open md file
        f.write("".join(md))                                      # write markdown text

    # Print terminal hint with path
    print(">>")                                                   # delimiter
    print(json.dumps({"written": path.replace("/", "\\")}, indent=2))  # show Windows path
    print("\nOpen the dataset card from VS Code Explorer and preview the Markdown.")  # UX tip


if __name__ == "__main__":                                        # entry point
    main()                                                         # run main
