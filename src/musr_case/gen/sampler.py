# src/musr_case/gen/sampler.py

from __future__ import annotations                     # future-proof typing
from typing import List, Dict, Any                     # type hints
import random                                          # randomness for synthetic diversity
import math                                            # potentially useful for rounding, etc.
from dataclasses import dataclass                      # light helper for ranges

from musr_case.schemas import Case                     # we return List[Case] to upstream pipeline


# ---------------------------
# Small helper to express numeric sampling ranges in a readable way
# ---------------------------

@dataclass
class NumRange:
    """Inclusive numeric range helper for sampling floats or ints."""
    lo: float                                          # lower bound
    hi: float                                          # upper bound

    def sample(self, rnd: random.Random, as_int: bool = False) -> float | int:
        """Sample a value within [lo, hi]."""
        val = rnd.uniform(self.lo, self.hi)            # sample a float uniformly
        return int(round(val)) if as_int else round(val, 2)  # return int or 2-decimal float


# ---------------------------
# Template family: Freelancer with training (DE-style)
# ---------------------------

def _make_freelancer_training(rnd: random.Random, year: int) -> Case:
    """Produce a freelancer training scenario with variability."""
    # Gross income is broadly distributed for freelancers
    gross = NumRange(40_000, 120_000).sample(rnd, as_int=True)     # €40k–€120k

    # Training costs vary, but keep them small enough to be plausible
    training = NumRange(300, 4_000).sample(rnd, as_int=True)       # €300–€4k

    # Randomize job-relatedness (most often True)
    job_related = rnd.random() < 0.8                                # 80% chance deductible

    # Build the narrative succinctly
    narrative = (
        f"A freelancer earned €{gross:,}. Training cost €{training:,}. "
        f"Is the training job-related? {'Yes' if job_related else 'No'}."
    ).replace(",", "")                                              # remove commas in € formatting

    # Return a Case object (pydantic) ready for the rest of the pipeline
    return Case(
        jurisdiction="DE",                                          # Germany by default for our rules
        tax_year=year,                                              # parametric year
        title="Freelancer with training expense",                   # concise title
        narrative=narrative,                                        # the story context
        question="Compute taxable income and state whether training is deductible.",  # question text
        inputs={
            "gross_income": gross,                                  # numeric inputs the calculator expects
            "training_cost": training,
            "is_training_job_related": job_related,
        },
        meta={
            "difficulty": "easy",                                   # taxonomy for filtering
            "scenario": "freelancer_training",                      # scenario id
        },
    )


# ---------------------------
# Template family: Employee commute (per-km deduction sketch)
# ---------------------------

def _make_employee_commute(rnd: random.Random, year: int) -> Case:
    """
    Generate an employee case with commuting distance & days.
    We still keep the same calculator path for now; the evaluator/extension can introduce commute rules later.
    """
    # Employment income range
    salary = NumRange(28_000, 95_000).sample(rnd, as_int=True)     # €28k–€95k

    # Commute profile
    distance_km_one_way = NumRange(3, 50).sample(rnd, as_int=True) # 3–50 km one-way
    work_days = NumRange(160, 230).sample(rnd, as_int=True)        # 160–230 days/year
    rate_per_km = 0.3                                              # €0.30/km (DE Pauschale proxy)

    # Compute a *candidate* commuting allowance (for later extension)
    commute_allowance = distance_km_one_way * 2 * work_days * rate_per_km

    # Narrative
    narrative = (
        f"An employee earned €{salary:,}. Commute is {distance_km_one_way} km one-way, "
        f"{work_days} workdays/year. Commuting rate assumed €{rate_per_km:.2f}/km."
    ).replace(",", "")

    # We reuse the current calculator interface by mapping salary to gross_income and
    # putting commute_allowance in 'training_cost' slot **as a placeholder** so the pipeline runs.
    # In Step G (evaluators) or later rule extensions, commute rules can be added properly.
    return Case(
        jurisdiction="DE",
        tax_year=year,
        title="Employee commuting allowance (placeholder mapping)",
        narrative=narrative,
        question="Compute taxable income under the placeholder commute mapping (later replace with commute rules).",
        inputs={
            "gross_income": salary,                                 # map salary to gross_income
            "training_cost": int(round(min(commute_allowance, 4_000))),  # temp: cap for sanity like a training proxy
            "is_training_job_related": True,                        # temp: mark as deductible to flow through
        },
        meta={
            "difficulty": "medium",
            "scenario": "employee_commute",
            "commute_inputs": {                                     # keep real commute parameters here for later
                "distance_km_one_way": distance_km_one_way,
                "work_days": work_days,
                "rate_per_km": rate_per_km,
                "raw_commute_allowance": commute_allowance,
            },
        },
    )


# ---------------------------
# Template family: Mixed-income (employment + freelance)
# ---------------------------

def _make_mixed_income(rnd: random.Random, year: int) -> Case:
    """Combine a base salary with a side freelance and a small deductible expense."""
    # Base salary and side gig
    salary = NumRange(35_000, 80_000).sample(rnd, as_int=True)     # €35k–€80k
    side_income = NumRange(3_000, 20_000).sample(rnd, as_int=True) # €3k–€20k
    gross = salary + side_income                                   # combined gross for this simplified demo

    # Expense bucket on side gig
    expense = NumRange(200, 3_500).sample(rnd, as_int=True)        # €200–€3.5k
    job_related = rnd.random() < 0.9                                # most side expenses are job-related

    narrative = (
        f"An employee earned €{salary:,} plus €{side_income:,} from side freelancing. "
        f"Side expenses were €{expense:,}. Are those job-related? {'Yes' if job_related else 'No'}."
    ).replace(",", "")

    return Case(
        jurisdiction="DE",
        tax_year=year,
        title="Mixed income with side expense",
        narrative=narrative,
        question="Compute taxable income treating side expense as deductible only if job-related.",
        inputs={
            "gross_income": gross,                                  # collapsed into a single gross (simple path)
            "training_cost": expense,                               # reuse the same calculator input slot
            "is_training_job_related": job_related,                 # controls deductibility
        },
        meta={
            "difficulty": "medium",
            "scenario": "mixed_income",
            "decomposition_note": "In a richer calculator this would split employment vs freelance categories.",
        },
    )


# ---------------------------
# Public: main entry point
# ---------------------------

def generate_cases(n: int, seed: int | None = None, year: int = 2023) -> List[Case]:
    """
    Generate `n` synthetic Cases across our three templates, with reproducibility via `seed`.
    """
    rnd = random.Random(seed)                                      # local RNG (does not disturb global randomness)

    cases: List[Case] = []                                         # accumulator

    # Ensure we cover all families in round-robin fashion for diversity
    makers = (_make_freelancer_training, _make_employee_commute, _make_mixed_income)

    for i in range(n):                                             # produce n items
        maker = makers[i % len(makers)]                            # round-robin template choice
        cases.append(maker(rnd, year))                             # append one freshly sampled Case

    return cases                                                   # ready for calculator → planner → CoT
