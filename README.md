# MuSR-Case: Synthetic Tax-Law Reasoning with MuSR-Style Datasets

This repository implements an end-to-end **synthetic dataset generator** for **multistep soft reasoning** in the domain of **Tax Law**. It is inspired by the **MuSR paper** (Multi-step Soft Reasoning) and extends it with a **rule-driven calculator**, **structured plan/trace generation**, and **evaluation suite**. The system is designed to be **clear, auditable, and extensible**, so researchers and practitioners can adapt it for different tax regimes or reasoning-heavy domains.

---

## 🎯 Goals

* Generate **synthetic datasets** on demand for reasoning under uncertainty.
* Ground reasoning in **rule-based Tax DSLs** (currently German 2023).
* Produce **MuSR-style outputs**: structured plans, reasoning traces, soft alternatives.
* Support **step-level critique, repair, and calibration evaluation**.
* Keep the LLM **swappable**: **Groq** or a deterministic **mock** today, behind one small wrapper (`llm.py`) where another provider can be added.
* Enable **easy extensibility**: add new jurisdictions by editing a YAML rule pack, no need to touch core logic.

---

## Why this design
- **Clarity & simplicity:** small modules, typed Pydantic schemas, tiny CLIs.
- **Reusability/extensibility:** add jurisdictions by YAML rule packs; LLM provider is pluggable.
- **Diverse cases:** scenario sampler; prompt variants; ablations ready.
- **Small-step edits:** explicit `Plan/Step/Trace` objects + critique/repair.
- **MuSR grounding:** soft alternatives, multistep traces, partial soft scoring.

## 🌐 End-to-End Flow

```text
Seed Cases (YAML) ──┐ 
                     ├─► Rule Calculator (Tax DSL) ─► Calc Trace (ground truth)
                     │                               │
                     │                               └─► Planner (step plan: ops, inputs, confidences)
                     │
                     └─► CoT Generator (Groq LLM, or deterministic)
                                   │
                                   ├─► Soft Alternatives (MuSR-style probabilities)
                                   ├─► Validators (JSON, instruction, leakage)
                                   └─► Self-Critique/Repair (patch one step if off)
                                                │
                                 Validated Trace + Final Answer + Rationale
                                                │
                                 JSONL Dataset + Metadata
                                                │
                         Evaluation Suite (accuracy, soft-score, robustness,
                         calibration, diversity, LLM-as-judge)
                                                │
                    Report (report.json → report.md + dataset_card.md)
```

---

## 📂 Repository Layout

```
musr-case/
├─ pyproject.toml             # dependencies
├─ .env                       # provider + feature toggles (you create it; not in git)
├─ src/musr_case/
│  ├─ config.py               # reads env + central config
│  ├─ llm.py                  # unified LLM wrapper (Groq, mock fallback)
│  ├─ schemas.py              # Pydantic data models
│  ├─ rules/
│  │  ├─ de_2023.yaml         # German 2023 tax DSL (incl. commute, charity, education)
│  │  └─ calculator.py        # computes CalcTrace ground truth
│  ├─ gen/
│  │  ├─ planner.py           # Step C: build Plan from CalcTrace
│  │  ├─ cot_generator.py     # Step D: CoT generation (LLM or fallback)
│  │  ├─ critique.py          # Step E: critique + repair
│  │  └─ sampler.py           # Step F: case sampler
│  ├─ controllers/
│  │  └─ workflow.py          # orchestrates A→H with checkpoints
│  ├─ evaluators/
│  │  ├─ golden_eval.py       # answer-level correctness
│  │  ├─ soft_score_eval.py   # step-level partial credit
│  │  ├─ calibration_eval.py  # Brier score, calibration
│  │  ├─ robustness_eval.py   # perturb inputs, test robustness
│  │  ├─ diversity_eval.py    # distribution of scenarios
│  │  ├─ structure_eval.py    # check plan/trace presence
│  │  ├─ llm_judge.py         # Step G: optional faithfulness/relevance/clarity
│  │  └─ run_all.py           # runs all evaluators
│  └─ datasets/
│     └─ seeds_autogen.yaml   # generated seed cases
├─ scripts/
│  ├─ run_workflow.py         # main pipeline
│  ├─ evaluate.py             # compact evaluation script
│  ├─ make_report.py          # produce report.md
│  ├─ dataset_card.py         # produce dataset_card.md
│  ├─ qa_leakage.py           # leakage guard
│  └─ qa_dedupe.py            # deduplication check
└─ outputs/                   # datasets + reports written here
```

---

## 🧱 Pipeline by Steps (A → H)

### Step A — Schemas

Defined in `schemas.py`. We model:

* **Case** (jurisdiction, tax year, title, narrative, question, inputs, meta).
* **CalcTrace** (DAG of CalcNode objects).
* **Plan** (skeleton steps with ops + confidences).
* **Trace** (reasoned steps with text + results).
* **SoftAlternative** (MuSR-style alternate conclusions).
* **Item** (bundle of all the above).

### Step B — Calculator

Implemented in `rules/calculator.py`, reading DSL from `de_2023.yaml`.
It:

* Computes **deductions** (training, commute, education, charity).
* Applies **basic allowance**.
* Returns **CalcTrace** (nodes with values + operations).
  This is our **ground truth** for both final taxable income and intermediate steps.

### Step C — Planner

`gen/planner.py` converts a CalcTrace into a **Plan**:

* Each step has `operation ∈ {identify, apply_rule, compute, conclude}`.
* LLM can be used to enrich descriptions (via Groq), but defaults to deterministic mapping.

### Step D — CoT Generator

`gen/cot_generator.py` produces a **Trace**:

* Uses Groq LLM if `MUSR_USE_LLM_COT=1`.
* Generates step rationales, results, confidences, and soft alternatives.
* If LLM is off/unavailable, falls back to deterministic text.

### Step E — Critique & Repair

`gen/critique.py` checks if step results align with calculator truth:

* If mismatched, triggers an **LLM or fallback repair** that patches only the broken step.
* Keeps dataset internally consistent.

### Step F — Sampler

`gen/sampler.py` generates diverse cases:

* Freelancer training, employee commute, mixed income, charity donations, etc.
* Writes to `datasets/seeds_autogen.yaml`.

### Step G — Evaluation

* **Answer correctness** (`golden_eval.py`)
* **Step-level partial credit** (`soft_score_eval.py`)
* **Calibration** (`calibration_eval.py`)
* **Robustness** (`robustness_eval.py`)
* **Diversity** (`diversity_eval.py`)
* **LLM Judge** (`llm_judge.py`, optional faithfulness/relevance/clarity)

All integrated via `evaluators/run_all.py` or `scripts/evaluate.py`.

### Step H — Governance

* **Leakage check**: `qa_leakage.py`
* **Deduplication**: `qa_dedupe.py`
* **Dataset card**: `dataset_card.py` (motivation, composition, risks, maintenance)

---

## 📊 Outputs

After running, you’ll find in `outputs/`:

* **dataset.jsonl**: the dataset itself
* **report.json**: machine-readable evaluation
* **report.md**: human-readable report with tables
* **dataset\_card.md**: dataset documentation
* **qa\_dedupe\_report.json**: duplicate cases report (if run)

---

## ⚙️ Configuration

Controlled via `.env`:

```ini
# Choose provider: groq or mock (the default)
LLM_PROVIDER=groq
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama-3.1-8b-instant

# Turn features on/off
MUSR_USE_LLM_PLANNER=1
MUSR_USE_LLM_COT=1
MUSR_USE_LLM_CRITIQUE=1
MUSR_USE_LLM_JUDGE=1
```

Supported providers:

* `LLM_PROVIDER=groq` (needs `pip install groq` and `GROQ_API_KEY`)
* `LLM_PROVIDER=mock` (deterministic, no network; the default, used for smoke tests)

Other providers (Ollama, OpenAI) are not implemented; add one in `src/musr_case/llm.py`.

---

## 🚀 Usage

1. **Install**

```powershell
python -m venv .venv
. .venv\Scripts\Activate.ps1
pip install -e .
pip install groq   # only for LLM_PROVIDER=groq
```

2. **Quick sanity check**

```powershell
python scripts\test_groq.py
```

3. **Generate dataset**

```powershell
python scripts\run_workflow.py --n 12
```

4. **Evaluate**

```powershell
python scripts\evaluate.py
python scripts\make_report.py
python scripts\dataset_card.py
```

5. **QA**

```powershell
python scripts\qa_leakage.py --dataset outputs\dataset.jsonl
python scripts\qa_dedupe.py  --dataset outputs\dataset.jsonl
```

---

## 📈 Evaluation Metrics

* **Golden accuracy**: final numeric correctness.
* **Soft score**: partial credit per step.
* **Brier score**: calibration of confidence vs truth.
* **Diversity**: scenario spread, narrative lengths.
* **LLM Judge**: optional human-like scores for faithfulness, relevance, clarity.

---

## 🌍 Extensibility

To adapt to new jurisdictions:

1. Add a YAML file (e.g., `us_2024.yaml`) under `rules/`.
2. Extend `calculator.py` to handle new deductions or rules.
3. Planner, CoT, and evaluation adapt automatically.

---

## 📑 Notes

* **Mock provider** was used during early smoke tests to validate schemas and flow without needing an API key.
* For **final curated datasets**, Groq was used as provider (fast, free-tier available).
* All LLM stages (Planner, CoT, Critique, Judge) are toggleable independently.

---

## ⚠️ Current state of the committed outputs

* `outputs/dataset.jsonl` holds **4 generated items**, built from the 13 seed cases in
  `src/musr_case/datasets/seeds_autogen.yaml`. Four items are a smoke test, not a benchmark: the scores in
  `outputs/report.md` are not meant as results.
* `outputs/report.md` was produced by an earlier version of the evaluators (it shows `predicted: None` next to
  `correct: True`; the current `golden_eval.py` counts a missing prediction as wrong). Rerun step 4 to refresh it.
* The QA scripts did their job on this set: `qa_dedupe_report.json` lists near-duplicate seed cases, and
  `qa_leakage_report.json` flags items to review.

---

## 📜 License & Disclaimer

* The tax rules are **simplified approximations** for research purposes.
* All data is **synthetic**.
* No real taxpayer data is processed.

---