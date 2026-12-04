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
    7. LABEL_MENTION          one drug's FDA label text names another drug in
                              the list (or its class). This is what lets the
                              engine catch combinations that are not in rules.json.
    8. SAME_DRUG_CLASS        two different drugs share an FDA pharmacologic class

Drug classes come from two places: a curated list in rules.json and the
``pharm_class_epc`` field openFDA attaches to each drug label. The FDA classes are
mapped onto the same internal class names (``epc_map`` in rules.json), so every
class-level rule applies to any drug openFDA classifies that way, not just the
ones named in the rules file.

Rules live in ``data/rules.json`` so they can be reviewed without reading code.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path

RULES_PATH = Path(__file__).parent / "data" / "rules.json"

SALT_WORDS = {
    "hydrochloride", "hcl", "sodium", "potassium", "bitartrate", "tartrate", "carbonate", "citrate",
    "sulfate", "succinate", "maleate", "mesylate", "besylate", "phosphate", "acetate", "hydrobromide",
}

def canonical_key(name: str) -> str:
    """Lower-case a drug name and drop trailing salt words ("naproxen sodium" -> "naproxen")."""
    words = name.strip().lower().split()
    while len(words) > 1 and words[-1] in SALT_WORDS:
        words.pop()
    return " ".join(words)


LABEL_SECTIONS = ("boxed_warning", "drug_interactions", "warnings")  # label sections searched for other drugs

SEVERITY_RANK = {"none": 0, "low": 1, "moderate": 2, "high": 3}


@dataclass
class Ingredient:
    """One active ingredient, as identified by RxNorm."""

    rxcui: str
    name: str

    @property
    def key(self) -> str:
        """Lower-cased name used to match against rules.json.

        Trailing salt words are dropped so "lithium carbonate" matches
        "lithium" and "naproxen sodium" matches "naproxen".
        """
        return canonical_key(self.name)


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
    emergency: str | None = None  # short "when to get urgent help" note, from rules.json

    # Where each kind of flag comes from, shown in the UI so every warning is traceable.
    SOURCES = {
        "PAIR_INTERACTION": "rule",
        "CLASS_OVERLAP": "rule",
        "DUPLICATE_INGREDIENT": "rule",
        "DOSE_OVER_LIMIT": "rule",
        "LABEL_MENTION": "fda_label",
        "SAME_DRUG_CLASS": "fda_class",
    }

    @property
    def source(self) -> str:
        """rule | fda_label | fda_class | app (lookup problems and notes)."""
        return self.SOURCES.get(self.code, "app")

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "emergency": self.emergency,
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


def _classes_of(ingredient_key: str, rules: dict, derived: dict | None = None) -> set[str]:
    """Internal classes of an ingredient: curated lists plus classes derived from its FDA label."""
    curated = {c for c, members in rules["classes"].items() if ingredient_key in members}
    return curated | (derived or {}).get(ingredient_key, set())


def _display_class(raw: str) -> str:
    """"Benzodiazepine [EPC]" -> "Benzodiazepine"."""
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", raw).strip()


def label_classes(labels: dict | None, rules: dict) -> tuple[dict, dict]:
    """Read FDA pharmacologic classes out of fetched labels.

    Returns ``(display, derived)`` keyed by canonical ingredient name:
        display  -> list of class names to show in the UI, e.g. ["Benzodiazepine"]
        derived  -> set of internal class names the rules understand, e.g. {"benzodiazepine"}
    """
    display: dict[str, list[str]] = {}
    derived: dict[str, set[str]] = {}
    for name, label in (labels or {}).items():
        key = canonical_key(name)
        names = [_display_class(c) for c in label.get("_classes", []) if _display_class(c)]
        if not names:
            continue
        display[key] = names
        for cls_name in names:
            low = cls_name.lower()
            for fragment, internal in rules.get("epc_map", {}).items():
                if fragment in low:
                    derived.setdefault(key, set()).add(internal)
    return display, derived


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


def ingredient_summary(meds: list[Medication], rules: dict, classes: dict | None = None) -> list[dict]:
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
                "classes": (classes or {}).get(key, []),
                "sources": [m.label for m in grp["meds"]],
                "total_daily_mg": total if counted else None,
                "label_max_mg": limits["label_max_mg"] if limits else None,
                "absolute_max_mg": limits["absolute_max_mg"] if limits else None,
            }
        )
    return summary


def _search_terms(key: str, rules: dict, derived: dict | None = None) -> list[str]:
    """Words that would indicate this ingredient in another drug's label."""
    terms = [key]
    for cls in sorted(_classes_of(key, rules, derived)):
        terms += rules.get("class_terms", {}).get(cls, [])
    return terms


def _find_mention(label: dict, terms: list[str]) -> tuple[str, str, str] | None:
    """Return ``(term, section, snippet)`` for the first term found in the label text."""
    for section in LABEL_SECTIONS:
        text = label.get(section)
        if not text:
            continue
        for term in terms:
            m = re.search(rf"\b{re.escape(term)}\b", text, re.IGNORECASE)
            if m:
                start, end = max(0, m.start() - 80), min(len(text), m.end() + 120)
                snippet = " ".join(text[start:end].split())
                return term, section, ("…" if start else "") + snippet + ("…" if end < len(text) else "")
    return None


def evaluate(meds: list[Medication], rules: dict | None = None, labels: dict | None = None) -> list[Flag]:
    """Run every check and return flags sorted most severe first.

    ``labels`` maps ingredient name -> ``{section: full label text}`` from openFDA.
    It is optional; without it the label-based check is simply skipped.
    """
    rules = rules or load_rules()
    flags: list[Flag] = []
    covered: set[frozenset] = set()  # ingredient pairs already flagged by a curated rule
    recognized = [m for m in meds if m.recognized]
    display_classes, derived = label_classes(labels, rules)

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
        members = [k for k in groups if cls in _classes_of(k, rules, derived)]
        if len(members) >= 2:
            meds_involved = sorted({m.label for k in members for m in groups[k]["meds"]})
            covered.update(frozenset(pair) for pair in combinations(members, 2))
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
            a_keys = [k for k in groups if a_cls in _classes_of(k, rules, derived)]
            b_keys = [k for k in groups if b_cls in _classes_of(k, rules, derived)]
            pairs = [(a, b) for a in a_keys for b in b_keys if a != b]
        else:
            a, b = rule["ingredients"]
            pairs = [(a, b)] if a in groups and b in groups else []
        for a, b in pairs:
            covered.add(frozenset((a, b)))
            flags.append(
                Flag(
                    code="PAIR_INTERACTION",
                    severity=rule["severity"],
                    title=rule["title"],
                    detail=f"{groups[a]['name']} + {groups[b]['name']}: {rule['detail']}",
                    ingredients=[groups[a]["name"], groups[b]["name"]],
                    medications=sorted({m.label for m in groups[a]["meds"] + groups[b]["meds"]}),
                    emergency=rule.get("emergency"),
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

    # 7. Label cross-reference: does one drug's FDA label name another drug in the list?
    if labels:
        lab = {k.lower(): v for k, v in labels.items()}
        meds_with = {k: {id(m) for m in g["meds"]} for k, g in groups.items()}
        for a, b in combinations(sorted(groups), 2):
            if frozenset((a, b)) in covered:
                continue
            # skip pairs that only occur together inside one combination product
            if not any(i != j for i in meds_with[a] for j in meds_with[b]):
                continue
            for src, tgt in ((a, b), (b, a)):
                hit = _find_mention(lab.get(src, {}), _search_terms(tgt, rules, derived))
                if hit:
                    term, section, snippet = hit
                    flags.append(
                        Flag(
                            code="LABEL_MENTION",
                            severity="moderate",
                            title=f"The FDA label for {groups[src]['name']} mentions {groups[tgt]['name']}",
                            detail=(
                                f"In its {section.replace('_', ' ')} section, the {groups[src]['name']} label refers to "
                                f"\"{term}\": {snippet} This may be a real interaction, so ask a pharmacist."
                            ),
                            ingredients=[groups[src]["name"], groups[tgt]["name"]],
                            medications=sorted({m.label for m in groups[a]["meds"] + groups[b]["meds"]}),
                        )
                    )
                    covered.add(frozenset((a, b)))
                    break  # one flag per pair

        # 8. Two different drugs in the same FDA pharmacologic class
        ignore = {c.lower() for c in rules.get("ignore_fda_classes", [])}
        shown = {k: {c.lower(): c for c in v} for k, v in display_classes.items()}
        for a, b in combinations(sorted(groups), 2):
            if frozenset((a, b)) in covered:
                continue
            if not any(i != j for i in meds_with[a] for j in meds_with[b]):
                continue
            shared = (set(shown.get(a, {})) & set(shown.get(b, {}))) - ignore
            if shared:
                cls = shown[a][sorted(shared)[0]]
                flags.append(
                    Flag(
                        code="SAME_DRUG_CLASS",
                        severity="low",
                        title=f"{groups[a]['name'].title()} and {groups[b]['name']} are the same type of drug",
                        detail=f"The FDA lists both as: {cls}. Taking two drugs of the same class can double up their effects and side effects. Check that you need both.",
                        ingredients=[groups[a]["name"], groups[b]["name"]],
                        medications=sorted({m.label for m in groups[a]["meds"] + groups[b]["meds"]}),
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
