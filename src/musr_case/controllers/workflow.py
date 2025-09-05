# src/musr_case/controllers/workflow.py

from __future__ import annotations              # future typing (cleaner hints)
import os                                      # filesystem ops
import json                                    # JSON read/write
from dataclasses import dataclass              # lightweight config holder
from typing import List, Dict, Any, Optional   # type hints
from datetime import datetime, timezone        # UTC timestamps

# We reuse our own modules built in earlier steps.
from musr_case.schemas import (                # pydantic models from Step A
    Case, CalcTrace, Plan, Trace, Item
)
from musr_case.rules.calculator import (       # ground-truth calculator (Step B)
    compute_taxable_income
)
# from musr_case.gen.planner import (            # calc-trace → plan (Step C)
#     plan_from_calc_trace
# )
# ---- Robust import: support either function name used in earlier steps
try:
    from musr_case.gen.planner import plan_from_calc_trace  # preferred name
except ImportError:
    # Fallback if the file defines the earlier name
    from musr_case.gen.planner import build_plan_from_calc_trace as plan_from_calc_trace
from musr_case.gen.cot_generator import (      # plan → CoT trace (Step D)
    generate_trace_from_plan
)
from musr_case.gen.critique import (           # self-repair (Step E)
    critique_and_repair
)

# -------- Utility: robust IO to JSONL checkpoints ---------------------------

def _ensure_dir(path: str) -> None:
    """Create a directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)           # safe mkdir -p

def _write_jsonl(path: str, rows: List[Dict[str, Any]]) -> None:
    """Write a list of dicts to JSONL (one JSON per line)."""
    with open(path, "w", encoding="utf-8") as f:  # open out file
        for r in rows:                             # iterate rows
            f.write(json.dumps(r) + "\n")          # write compact JSON line

def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    """Read JSONL file into list of dicts; empty if file missing."""
    if not os.path.exists(path):               # if no file, return empty list
        return []
    out: List[Dict[str, Any]] = []             # accumulator
    with open(path, "r", encoding="utf-8") as f:  # open file
        for line in f:                         # iterate lines
            line = line.strip()                # trim whitespace
            if not line:                       # skip blank lines
                continue
            out.append(json.loads(line))       # parse JSON into dict
    return out                                  # return list

# -------- Simple preflight QA guards (fix what you saw in Step H) ----------

def _mask_leaked_numbers_in_text(c: Case, expected: float) -> Case:
    """
    If the final expected number appears in title/narrative/question, mask it.
    This *prevents* leakage without altering inputs (gross, expenses).
    """
    # Normalize expected → integer string variants we might see in text.
    n = int(round(float(expected)))            # canonical int
    variants = list({
        str(n),                                # 47092
        f"{n:,}".replace(",", ","),            # 47,092
        f"{n:,}".replace(",", " "),            # 47 092
        f"{n:,}".replace(",", "."),            # 47.092
    })
    # Helper that replaces any variant with a neutral token (e.g., XX,XXX)
    def mask(s: str) -> str:
        out = s                                # start with original
        for v in variants:                     # for each printed form
            if v in out:                       # if present
                out = out.replace(v, "XX,XXX") # mask with neutral token
        return out                             # return masked string

    # Build a *new* Case with masked fields (pydantic -> dict -> mutate -> Case)
    raw = c.model_dump()                       # to dict
    raw["title"] = mask(raw["title"])          # mask title
    raw["narrative"] = mask(raw["narrative"])  # mask narrative
    raw["question"] = mask(raw["question"])    # mask question
    return Case(**raw)                         # back to pydantic Case

def _simple_dedupe(cases: List[Case], threshold: float = 0.9) -> List[Case]:
    """
    Drop near-duplicates by SequenceMatcher ratio over (title+narrative+question).
    Keeps the *first* unique instance; discards later ones over threshold.
    """
    from difflib import SequenceMatcher       # stdlib fuzzy
    def norm(s: str) -> str:
        return " ".join((s or "").lower().split())  # lowercase + squeeze spaces

    kept: List[Case] = []                      # unique list
    blobs: List[str] = []                      # normalized reference texts

    for c in cases:                            # iterate candidates
        blob = norm(f"{c.title}\n{c.narrative}\n{c.question}")  # normalized text
        # Compare with all kept; if too similar, skip
        similar = any(SequenceMatcher(None, blob, ref).ratio() >= threshold for ref in blobs)
        if similar:
            continue                           # drop near-duplicate
        kept.append(c)                         # keep this case
        blobs.append(blob)                     # store its norm text
    return kept                                # return filtered list

# -------- Config for workflow run ------------------------------------------

@dataclass
class RunConfig:
    """Runtime parameters for the stateful workflow."""
    n_cases: int = 12                          # how many to load from seeds_autogen.yaml
    resume_from: Optional[str] = None          # stage to resume from (or None = full run)
    out_dir: str = "outputs"                   # where to write artifacts
    checkpoints_dir: str = "outputs/checkpoints"  # where stages save intermediate JSONL
    enforce_dedupe: bool = True               # drop near-duplicate prompts
    mask_leakage: bool = True                 # mask leaked final numbers in prompts

# -------- Core workflow stages ---------------------------------------------

class Workflow:
    """Stateful pipeline with checkpoints per stage."""

    def __init__(self, cfg: RunConfig) -> None:
        self.cfg = cfg                         # store config
        _ensure_dir(self.cfg.out_dir)          # ensure outputs dir
        _ensure_dir(self.cfg.checkpoints_dir)  # ensure checkpoints dir

    # ---- Stage 0: Load cases (from sampler/autogen) with QA preflight -----

    def stage_load_cases(self) -> List[Case]:
        """Load cases from YAML → apply QA preflight (leak masking + dedupe)."""
        # Read our autogen seeds written in Step F.
        import yaml                            # local import (optional dep already used)
        ds_path = os.path.join("src", "musr_case", "datasets", "seeds_autogen.yaml")
        if not os.path.exists(ds_path):        # guide the user if missing
            raise FileNotFoundError("seeds_autogen.yaml missing. Run scripts\\check_step_f.py first.")
        with open(ds_path, "r", encoding="utf-8") as f:  # open YAML
            data = yaml.safe_load(f)           # parse dict

        # Take first N cases (configurable)
        all_raw = data.get("cases", [])[: self.cfg.n_cases]   # slice to n_cases
        cases = [Case(**raw) for raw in all_raw]              # build pydantic objects

        # Mask leakage for each case (compute expected → mask)
        if self.cfg.mask_leakage:             # toggle
            masked: List[Case] = []           # new accumulator
            for c in cases:                   # iterate cases
                expected, _ = compute_taxable_income(c)   # compute numeric
                masked.append(_mask_leaked_numbers_in_text(c, expected))  # apply mask
            cases = masked                    # replace with masked list

        # Simple dedupe on prompt text
        if self.cfg.enforce_dedupe:           # toggle
            cases = _simple_dedupe(cases, threshold=0.9)  # filter near-duplicates

        # Save checkpoint for visibility/traceability
        rows = [c.model_dump() for c in cases]  # convert to dicts
        _write_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_cases.jsonl"), rows)
        return cases                           # hand over sanitized cases

    # ---- Stage 1: Calculator ------------------------------------------------

    def stage_calculator(self, cases: List[Case]) -> List[Dict[str, Any]]:
        """Compute ground-truth calc_trace and expected final for each Case."""
        out: List[Dict[str, Any]] = []        # rows to save as JSONL
        for c in cases:
            expected, calc_trace = compute_taxable_income(c)   # numeric + trace
            out.append({
                "case": c.model_dump(),       # store case as dict
                "calc_trace": calc_trace.model_dump(),  # store trace
                "expected": expected,         # store numeric
            })
        _write_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_calc.jsonl"), out)
        return out

    # ---- Stage 2: Planner ---------------------------------------------------

    def stage_planner(self, calc_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Build a Plan from the CalcTrace for each item."""
        out: List[Dict[str, Any]] = []        # accumulator
        for row in calc_rows:
            c = Case(**row["case"])           # rebuild Case
            ct = CalcTrace(**row["calc_trace"])  # rebuild CalcTrace
            plan = plan_from_calc_trace(ct)   # Step C planner
            out.append({
                "case": c.model_dump(),       # dict Case
                "calc_trace": ct.model_dump(),# dict CalcTrace
                "plan": plan.model_dump(),    # dict Plan
                "expected": row["expected"],  # carry numeric
            })
        _write_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_plan.jsonl"), out)
        return out

    # ---- Stage 3: CoT Generation -------------------------------------------

    def stage_cot(self, planned_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate a planner-aligned CoT Trace for each item."""
        out: List[Dict[str, Any]] = []        # accumulator
        for row in planned_rows:
            c = Case(**row["case"])           # rebuild Case
            ct = CalcTrace(**row["calc_trace"])  # rebuild CalcTrace
            plan = Plan(**row["plan"])        # rebuild Plan
            trace = generate_trace_from_plan(c, ct, plan)  # Step D generator
            out.append({
                "case": c.model_dump(),       # dict Case
                "calc_trace": ct.model_dump(),# dict CalcTrace
                "plan": plan.model_dump(),    # dict Plan
                "trace": trace.model_dump(),  # dict Trace
                "expected": row["expected"],  # carry numeric
            })
        _write_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_cot.jsonl"), out)
        return out

    # ---- Stage 4: Critique/Repair ------------------------------------------

    def stage_repair(self, traced_rows: List[Dict[str, Any]]) -> List[Item]:
        """Run one-pass critique/repair; produce final Item objects."""
        items: List[Item] = []                # final Items
        for row in traced_rows:
            c = Case(**row["case"])           # rebuild Case
            ct = CalcTrace(**row["calc_trace"])  # rebuild CalcTrace
            plan = Plan(**row["plan"])        # rebuild Plan
            trace = Trace(**row["trace"])     # rebuild Trace
            repaired = critique_and_repair(c, ct, plan, trace)  # Step E
            # Package into a full Item (Step A structure)
            item = Item(
                case=c,                       # Case
                calc_trace=ct,                # CalcTrace
                plan=plan,                    # Plan
                trace=repaired,               # Trace
                provider_meta={"stage": "workflow"}, # provenance
                created_at=datetime.now(timezone.utc).isoformat(), # UTC time
                tags=[],                      # tag list
            )
            items.append(item)                # collect
        # Save final dataset as JSONL
        rows = [i.model_dump() for i in items]  # to dicts
        _write_jsonl(os.path.join(self.cfg.out_dir, "dataset.jsonl"), rows)
        return items                           # return Items

    # ---- Orchestrator -------------------------------------------------------

    def run(self) -> List[Item]:
        """Run the pipeline from scratch or resume from a given stage."""
        # Determine resume strategy
        stage = (self.cfg.resume_from or "").lower().strip()   # normalize flag

        # (0) Cases
        if stage in ("", "cases"):              # full run or resume from 'cases'
            cases = self.stage_load_cases()     # load + QA sanitize
        else:
            # read from checkpoint
            raw = _read_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_cases.jsonl"))
            cases = [Case(**r) for r in raw]    # rebuild Cases

        # (1) Calculator
        if stage in ("", "calc", "cases"):
            calc_rows = self.stage_calculator(cases)     # compute truth
        else:
            calc_rows = _read_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_calc.jsonl"))

        # (2) Planner
        if stage in ("", "plan", "calc", "cases"):
            planned_rows = self.stage_planner(calc_rows) # build plans
        else:
            planned_rows = _read_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_plan.jsonl"))

        # (3) CoT generation
        if stage in ("", "cot", "plan", "calc", "cases"):
            traced_rows = self.stage_cot(planned_rows)   # get traces
        else:
            traced_rows = _read_jsonl(os.path.join(self.cfg.checkpoints_dir, "stage_cot.jsonl"))

        # (4) Critique/repair → final Items
        items = self.stage_repair(traced_rows)           # finalize Items

        return items                                     # hand back Items
