# src/musr_case/evaluators/diversity_eval.py

from __future__ import annotations
from typing import Dict, Any, List, Set
import statistics                                             # summary stats

from musr_case.schemas import Case                            # we analyze across cases


def diversity_eval(cases: List[Case]) -> Dict[str, Any]:
    """
    Basic diversity signals over a batch of cases:
      - scenario distribution (counts per scenario)
      - narrative length stats (mean/median/min/max)
      - unique titles count
    """
    scenario_counts: Dict[str, int] = {}                      # histogram of meta.scenario
    lengths: List[int] = []                                   # narrative character lengths
    titles: Set[str] = set()                                  # unique title set

    for c in cases:                                           # iterate all cases
        sc = str(c.meta.get("scenario", "unknown"))           # scenario label or 'unknown'
        scenario_counts[sc] = scenario_counts.get(sc, 0) + 1  # increment histogram
        lengths.append(len(c.narrative or ""))                # count chars in narrative
        titles.add(c.title or "")                             # track unique titles

    length_stats = {                                          # safe stats summary
        "mean": statistics.mean(lengths) if lengths else 0.0, # arithmetic mean
        "median": statistics.median(lengths) if lengths else 0.0,  # median
        "min": min(lengths) if lengths else 0,                # minimum length
        "max": max(lengths) if lengths else 0,                # maximum length
        "n": len(lengths),                                    # number of items
    }

    return {
        "scenarios": scenario_counts,                          # histogram
        "n_unique_titles": len(titles),                        # unique titles
        "n_cases": len(cases),                                 # batch size
        "narrative_length": length_stats,                      # length stats
    }
