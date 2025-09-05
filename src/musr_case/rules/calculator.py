# src/musr_case/rules/calculator.py

from __future__ import annotations
from typing import Any, Tuple
from pydantic import BaseModel
import yaml
from importlib import resources
from musr_case.schemas import CalcNode, CalcTrace, Case


class RuleConfig(BaseModel):
    """
    Pydantic model for our YAML rules so we fail early if malformed.
    """
    country: str
    tax_year: int
    basic_allowance_eur: float
    training_job_related_is_deductible: bool
    training_cap_eur: float | None
    inputs: dict
    commute: dict | None = None
    special_expenses: dict | None = None


def _load_rules() -> RuleConfig:
    with resources.files("musr_case.rules").joinpath("de_2023.yaml").open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return RuleConfig.model_validate(data)


def _node(name: str, op: str, inputs: list[str], value: Any,
          unit: str | None = None, notes: str | None = None) -> CalcNode:
    return CalcNode(name=name, op=op, inputs=inputs, value=value, unit=unit, notes=notes)


def compute_taxable_income(case: Case) -> Tuple[float, CalcTrace]:
    cfg = _load_rules()

    # ---- Inputs from YAML config ----
    k_income = cfg.inputs["gross_income_key"]
    k_train = cfg.inputs["training_cost_key"]
    k_flag = cfg.inputs["training_relation_flag_key"]

    gross_income = float(case.inputs.get(k_income, 0.0))
    training_cost = float(case.inputs.get(k_train, 0.0))
    is_job_related = bool(case.inputs.get(k_flag, False))

    # --- Base income node ---
    n_income = _node("gross_income", "input", [], gross_income, unit="EUR")

    # --- Training deduction ---
    allowed = cfg.training_job_related_is_deductible and is_job_related
    n_train_rule = _node("training_cost_allowed", "rule", [n_income.id],
                         value=allowed,
                         notes="job-related & rule-allowed" if allowed else "not allowed")

    n_train = _node("training_expense", "input", [], training_cost, unit="EUR")

    if allowed:
        if cfg.training_cap_eur is not None:
            deductible_training = min(training_cost, float(cfg.training_cap_eur))
            cap_note = f"capped at {cfg.training_cap_eur}"
        else:
            deductible_training = training_cost
            cap_note = "no cap"
    else:
        deductible_training = 0.0
        cap_note = "not deductible"

    n_train_deductible = _node("training_deductible", "rule",
                               [n_train_rule.id, n_train.id],
                               deductible_training, unit="EUR", notes=cap_note)

    deductions = deductible_training
    nodes = [n_income, n_train_rule, n_train, n_train_deductible]

    # --- Commute deduction (optional) ---
    if cfg.commute and "commute_km" in case.inputs:
        per_km = float(cfg.commute["per_km_allowance_eur"])
        cap = float(cfg.commute["cap_eur"])
        commute_km = float(case.inputs.get("commute_km", 0.0))
        commute_val = min(commute_km * per_km, cap)
        n_commute = _node("commute_deductible", "rule", [n_income.id],
                          commute_val, unit="EUR",
                          notes=f"{commute_km} km × {per_km}, capped at {cap}")
        nodes.append(n_commute)
        deductions += commute_val

    # --- Special expenses (optional) ---
    if cfg.special_expenses:
        # Education
        if "education_expenses" in case.inputs:
            raw_edu = float(case.inputs["education_expenses"])
            cap = float(cfg.special_expenses["education_cap_eur"])
            edu_val = min(raw_edu, cap)
            n_edu = _node("education_deductible", "rule", [n_income.id],
                          edu_val, unit="EUR", notes=f"cap {cap}")
            nodes.append(n_edu)
            deductions += edu_val

        # Charity
        if "charity_donation" in case.inputs:
            raw_char = float(case.inputs["charity_donation"])
            rate = float(cfg.special_expenses["charity_deduction_rate"])
            char_val = min(raw_char, gross_income * rate)
            n_char = _node("charity_deductible", "rule", [n_income.id],
                           char_val, unit="EUR", notes=f"rate {rate}")
            nodes.append(n_char)
            deductions += char_val

    # --- Intermediate income after deductions ---
    intermediate = gross_income - deductions
    n_intermediate = _node("intermediate_income", "subtract",
                           [n_income.id] + [n.id for n in nodes if n.name.endswith("deductible")],
                           intermediate, unit="EUR")
    nodes.append(n_intermediate)

    # --- Basic allowance ---
    allowance_val = float(cfg.basic_allowance_eur)
    n_allowance = _node("basic_allowance", "input", [], allowance_val, unit="EUR")
    nodes.append(n_allowance)

    # --- Taxable income ---
    taxable_income = max(0.0, intermediate - allowance_val)
    n_taxable = _node("taxable_income", "final", [n_intermediate.id, n_allowance.id],
                      taxable_income, unit="EUR")
    nodes.append(n_taxable)

    trace = CalcTrace(nodes=nodes, final_node_id=n_taxable.id)
    return taxable_income, trace
