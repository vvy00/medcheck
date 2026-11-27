"""Deterministic safety engine.

Pure logic: no network, no database, no LLM. Given medications that have
already been normalized to active ingredients, it decides which safety flags
to raise. The LLM layer may *explain* these flags but never adds, removes or
changes them. That separation is the core design rule of the project.

Checks implemented:
    1. DUPLICATE_INGREDIENT   same active ingredient in 2+ entries
    2. CLASS_OVERLAP          2+ different ingredients from one risky class
    3. PAIR_INTERACTION       curated class/ingredient pair rules
    4. DOSE_OVER_LIMIT        summed daily mg exceeds a curated limit
    5. UNRECOGNIZED_MEDICATION  name could not be resolved
    6. DOSE_NOT_CHECKED       dose given for a multi-ingredient product

Rules live in ``data/rules.json`` so they can be reviewed without reading code.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path

RULES_PATH = Path(__file__).parent / "data" / "rules.json"

SEVERITY_RANK = {"none": 0, "low": 1, "moderate": 2, "high": 3}


@dataclass
class Ingredient:
    """One active ingredient, as identified by RxNorm."""

    rxcui: str
    name: str

    @property
    def key(self) -> str:
        """Lower-cased name used to match against rules.json."""
        return self.name.strip().lower()


@dataclass
class Medication:
    """One entry from the user's list, after RxNorm normalization."""

    input_name: str
    resolved_name: str | None = None
    rxcui: str | None = None
    ingredients: list[Ingredient] = field(default_factory=list)
    dose_mg: float | None = None  # mg per dose
    frequency_per_day: float | None = None

    @property
    def recognized(self) -> bool:
        return bool(self.ingredients)

    @property
    def label(self) -> str:
        return self.resolved_name or self.input_name

    @property
    def daily_mg(self) -> float | None:
        """Daily mg of the active ingredient, or None if it cannot be known.

        Only defined for single-ingredient products: for a combination
        product the entered dose is ambiguous, so we refuse to guess.
        """
        if self.dose_mg is None or self.frequency_per_day is None:
            return None
        if len(self.ingredients) != 1:
            return None
        return self.dose_mg * self.frequency_per_day


@dataclass
class Flag:
    """A safety finding. ``explanation`` is filled in later by the orchestrator."""

    code: str
    severity: str  # low | moderate | high
    title: str
    detail: str
    ingredients: list[str] = field(default_factory=list)
    medications: list[str] = field(default_factory=list)
    explanation: str | None = None

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "title": self.title,
            "detail": self.detail,
            "ingredients": self.ingredients,
            "medications": self.medications,
            "explanation": self.explanation,
        }


def load_rules(path: Path = RULES_PATH) -> dict:
    """Read the curated rules file."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _classes_of(ingredient_key: str, rules: dict) -> set[str]:
    return {c for c, members in rules["classes"].items() if ingredient_key in members}


def _group_by_ingredient(meds: list[Medication]) -> dict[str, dict]:
    """Map ingredient key -> {"name", "meds": [Medication, ...]} (one entry per medication)."""
    groups: dict[str, dict] = {}
    for med in meds:
        seen = set()
        for ing in med.ingredients:
            if ing.key in seen:
                continue
            seen.add(ing.key)
            groups.setdefault(ing.key, {"name": ing.name, "meds": []})["meds"].append(med)
    return groups


def ingredient_summary(meds: list[Medication], rules: dict) -> list[dict]:
    """Per-ingredient rollup used by the UI's "ingredient ledger".

    ``total_daily_mg`` only counts single-ingredient entries with a dose and
    frequency; combination products are listed as sources but contribute 0 mg
    to the total (their dose is not computable).
    """
    summary = []
    for key, grp in _group_by_ingredient(meds).items():
        total = 0.0
        counted = False
        for med in grp["meds"]:
            if med.daily_mg is not None:
                total += med.daily_mg
                counted = True
        limits = rules["dose_limits"].get(key)
        summary.append(
            {
                "name": grp["name"],
                "sources": [m.label for m in grp["meds"]],
                "total_daily_mg": total if counted else None,
                "label_max_mg": limits["label_max_mg"] if limits else None,
                "absolute_max_mg": limits["absolute_max_mg"] if limits else None,
            }
        )
    return summary


def evaluate(meds: list[Medication], rules: dict | None = None) -> list[Flag]:
    """Run every check and return flags sorted most severe first."""
    rules = rules or load_rules()
    flags: list[Flag] = []
    recognized = [m for m in meds if m.recognized]

    # 5. Unrecognized names
    for med in meds:
        if not med.recognized:
            flags.append(
                Flag(
                    code="UNRECOGNIZED_MEDICATION",
                    severity="low",
                    title=f"Could not identify “{med.input_name}”",
                    detail="No match in RxNorm. Check the spelling, or try the generic name. This medication was not included in the checks below.",
                    medications=[med.input_name],
                )
            )

    groups = _group_by_ingredient(recognized)

    # 1. Duplicate ingredients
    for key, grp in groups.items():
        if len(grp["meds"]) >= 2:
            names = [m.label for m in grp["meds"]]
            flags.append(
                Flag(
                    code="DUPLICATE_INGREDIENT",
                    severity="high",
                    title=f"{grp['name'].title()} appears in more than one medication",
                    detail=f"{', '.join(names)} all contain {grp['name']}. Taking them together can double up the dose without you noticing.",
                    ingredients=[grp["name"]],
                    medications=names,
                )
            )

    # 2. Same-class overlap (different ingredients only; same ingredient is check 1)
    for cls, cfg in rules["same_class_overlap"].items():
        members = [k for k in groups if cls in _classes_of(k, rules)]
        if len(members) >= 2:
            meds_involved = sorted({m.label for k in members for m in groups[k]["meds"]})
            flags.append(
                Flag(
                    code="CLASS_OVERLAP",
                    severity=cfg["severity"],
                    title=f"More than one {rules['class_labels'].get(cls, cls)}",
                    detail=f"{', '.join(groups[k]['name'] for k in members)} are all in the same class. {cfg['detail']}",
                    ingredients=[groups[k]["name"] for k in members],
                    medications=meds_involved,
                )
            )

    # 3. Curated pair rules
    for rule in rules["pair_rules"]:
        if "classes" in rule:
            a_cls, b_cls = rule["classes"]
            a_keys = [k for k in groups if a_cls in _classes_of(k, rules)]
            b_keys = [k for k in groups if b_cls in _classes_of(k, rules)]
            pairs = [(a, b) for a in a_keys for b in b_keys if a != b]
        else:
            a, b = rule["ingredients"]
            pairs = [(a, b)] if a in groups and b in groups else []
        for a, b in pairs:
            flags.append(
                Flag(
                    code="PAIR_INTERACTION",
                    severity=rule["severity"],
                    title=rule["title"],
                    detail=f"{groups[a]['name']} + {groups[b]['name']}: {rule['detail']}",
                    ingredients=[groups[a]["name"], groups[b]["name"]],
                    medications=sorted({m.label for m in groups[a]["meds"] + groups[b]["meds"]}),
                )
            )

    # 4. Daily dose limits (summed across entries)
    for row in ingredient_summary(recognized, rules):
        total = row["total_daily_mg"]
        if total is None or row["label_max_mg"] is None:
            continue
        if total > row["absolute_max_mg"]:
            severity, phrase = "high", "above the maximum daily dose"
        elif total > row["label_max_mg"]:
            severity, phrase = "moderate", "above the usual over-the-counter label limit"
        else:
            continue
        flags.append(
            Flag(
                code="DOSE_OVER_LIMIT",
                severity=severity,
                title=f"{row['name'].title()}: {total:g} mg/day is {phrase}",
                detail=f"Combined intake is {total:g} mg per day. Label limit: {row['label_max_mg']:g} mg. Maximum daily dose: {row['absolute_max_mg']:g} mg.",
                ingredients=[row["name"]],
                medications=row["sources"],
            )
        )

    # 6. Dose entered for a combination product
    for med in recognized:
        if len(med.ingredients) > 1 and med.dose_mg is not None:
            flags.append(
                Flag(
                    code="DOSE_NOT_CHECKED",
                    severity="low",
                    title=f"Dose for {med.label} was not checked",
                    detail="This product has several active ingredients, so one dose number cannot be matched to daily limits. Compare the label's per-ingredient amounts yourself.",
                    ingredients=[i.name for i in med.ingredients],
                    medications=[med.label],
                )
            )

    flags.sort(key=lambda f: -SEVERITY_RANK[f.severity])
    return flags


def overall_risk(flags: list[Flag]) -> str:
    """Highest severity across all flags, or ``"none"``."""
    return max((f.severity for f in flags), key=lambda s: SEVERITY_RANK[s], default="none")
