# src/musr_case/schemas.py

from __future__ import annotations                    # forward type refs
from typing import List, Optional, Literal, Any       # typing primitives
from pydantic import BaseModel, Field                 # validation + defaults
import uuid                                           # for unique ids


def _uid(prefix: str) -> str:
    """
    Create a short unique id with a prefix (stable human-readable anchors).
    """
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


# -------------------------
# Core case-level metadata
# -------------------------

class Case(BaseModel):
    """
    Represents a single synthetic Tax Law case we generate/evaluate.
    """
    id: str = Field(default_factory=lambda: _uid("case"))     # unique id
    jurisdiction: str                                         # e.g., "DE"
    tax_year: int                                             # e.g., 2023
    title: str                                                # short title
    narrative: str                                            # story/problem statement
    question: str                                             # explicit task
    inputs: dict[str, Any] = Field(default_factory=dict)      # raw inputs (numbers/flags)
    meta: dict[str, Any] = Field(default_factory=dict)        # extra tags


# -------------------------
# Calculator trace (ground truth sub-results)
# -------------------------

class CalcNode(BaseModel):
    """
    A single node in the calculator's arithmetic/rule trace.
    """
    id: str = Field(default_factory=lambda: _uid("calc"))     # node id
    name: str                                                 # semantic label (e.g. 'gross_income')
    op: Literal["input", "rule", "add", "subtract", "multiply", "divide", "final"]  # operation kind
    inputs: List[str] = Field(default_factory=list)           # upstream node ids
    value: Any                                                # numeric/bool result
    unit: Optional[str] = None                                # e.g., 'EUR'
    notes: Optional[str] = None                               # human notes

class CalcTrace(BaseModel):
    """
    Entire calculator trace + pointer to the final node.
    """
    nodes: List[CalcNode]                                     # flat list (id references link them)
    final_node_id: str                                        # id of the final result node


# -------------------------
# MuSR-style reasoning plan & execution trace
# -------------------------

class Step(BaseModel):
    """
    One reasoning step (planned or executed) with soft reasoning attributes.
    """
    id: str = Field(default_factory=lambda: _uid("step"))     # step id
    operation: Literal["identify", "apply_rule", "compute", "exception", "aggregate", "conclude"]
    inputs: List[str] = Field(default_factory=list)           # usually CalcNode ids (or previous Steps)
    text: Optional[str] = None                                # model-written text (execution-time)
    result: Optional[Any] = None                              # parsed value from the step
    confidence: float = 0.9                                   # model's self-reported confidence
    weight: float = 1.0                                       # importance for soft scoring

class Plan(BaseModel):
    """
    Ordered list of Step 'skeletons' produced by the planner.
    """
    id: str = Field(default_factory=lambda: _uid("plan_set")) # plan id
    steps: List[Step] = Field(default_factory=list)           # ordered skeleton steps

class SoftAlternative(BaseModel):
    """
    MuSR 'soft' alternative outcome with probability.
    """
    id: str = Field(default_factory=lambda: _uid("alt"))      # alt id
    label: str                                                # short description of alternative
    probability: float                                        # 0..1
    justification: Optional[str] = None                       # short reason

class Trace(BaseModel):
    """
    Executed reasoning trace with MuSR attributes and final answer.
    """
    id: str = Field(default_factory=lambda: _uid("trace"))    # trace id
    steps: List[Step] = Field(default_factory=list)           # executed steps (with text/result)
    final_answer: Optional[Any] = None                        # parsed final answer
    final_confidence: Optional[float] = None                  # final confidence (0..1)
    soft_alternatives: List[SoftAlternative] = Field(default_factory=list)  # soft outcomes


# -------------------------
# Dataset item (one row)
# -------------------------

class Item(BaseModel):
    """
    One dataset row tying everything together.
    """
    id: str = Field(default_factory=lambda: _uid("item"))     # item id
    case: Case                                                # the problem
    calc_trace: Optional[CalcTrace] = None                    # ground truth arithmetic trace
    plan: Optional[Plan] = None                               # planned skeleton (pre-execution)
    trace: Optional[Trace] = None                             # executed CoT trace
    provider_meta: dict[str, Any] = Field(default_factory=dict)  # model/provider info
    created_at: Optional[str] = None                          # ISO timestamp
    tags: List[str] = Field(default_factory=list)             # user labels
