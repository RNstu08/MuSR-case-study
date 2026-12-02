# MuSR Tax Law Synthetic Dataset
_Generated: 2025-09-04T23:41:17.868593+00:00_

## Motivation
This dataset supports evaluation of **multistep soft reasoning** (MuSR) in complex **Tax Law** scenarios. Each case includes a programmatic ground-truth calculator and a planner-aligned chain-of-thought to enable partial-credit scoring and surgical repair of reasoning steps.

## Composition
- **Seed cases** (`src/musr_case/datasets/seeds_autogen.yaml`): 13
- **Generated items** (`outputs/dataset.jsonl`): 4
- **Scenarios** (seed cases):
  - freelancer_training: 4
  - employee_commute: 4
  - mixed_income: 4
  - commute_charity: 1
- **Jurisdiction:** DE (extensible)
- **Year(s):** 2023 (extensible)

## Data Fields
- `Case`: `id`, `jurisdiction`, `tax_year`, `title`, `narrative`, `question`, `inputs`, `meta`
- `CalcTrace`: list of `CalcNode{ id, name, op, inputs, value, unit, notes }`
- `Plan`: list of `Step{ operation, inputs, confidence, weight }`
- `Trace`: list of `Step{ operation, inputs, text, result, confidence, weight }`, `final_answer`, `soft_alternatives`

## Intended Use
Benchmarking and improving GenAI reasoning systems for tax law, focusing on faithfulness, partial credit, repairability, and calibration.

## Generation Pipeline
1. Rules-based **calculator** (ground truth)
2. **Planner** maps calculator trace → step plan
3. **CoT generator** produces reasoning aligned to plan
4. **Soft alternatives** capture MuSR-style uncertainty
5. **Critique/repair** fixes small errors automatically

## Quality Assurance
- **Leakage check:** `scripts/qa_leakage.py` ensures final numeric answers are not present in prompts.
- **Dedup check:** `scripts/qa_dedupe.py` flags near-duplicate cases above a similarity threshold.
- **Evaluations:** golden accuracy, soft score, calibration, robustness, structure.

## Examples (first 3)
- **Freelancer with training expense** (freelancer_training, DE-2023):
  - Q: Compute taxable income and state whether training is deductible.
  - Expected: **93542.0**
- **Employee commuting allowance (placeholder mapping)** (employee_commute, DE-2023):
  - Q: Compute taxable income under the placeholder commute mapping (later replace with commute rules).
  - Expected: **77985.0**
- **Mixed income with side expense** (mixed_income, DE-2023):
  - Q: Compute taxable income treating side expense as deductible only if job-related.
  - Expected: **36633.0**

## Risks & Limitations
- Synthetic cases may not capture all edge cases in real filings.
- Current rules focus on a minimal DE 2023 subset; extend the rules for broader coverage.
- CoT is planner-aligned; out-of-plan creativity is limited by design for faithfulness.

## Maintenance
- Extend `rules/*.yaml` and `rules/calculator.py` for new jurisdictions/years.
- Add prompts in `domain/prompts` for new reasoning styles.
- Re-run QA scripts and regenerate this card when cases change.
