"""API orchestrator (node 2): coordinates one ``POST /api/analyze`` request.

Pipeline:
    1. normalize each medication name via RxNorm            (cached)
    2. fetch FDA labels for each ingredient                 (cached, best effort)
    3. run the deterministic safety engine (rules + label cross-reference)
    4. ask the LLM to explain the engine's flags            (optional, validated)
    5. save the result to history and return JSON

Dependencies are injected (``rxnorm``, ``openfda``, ``llm``, ``store``) so the
whole flow can be tested with fakes and no network.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from .safety_engine import (
    Flag,
    Ingredient,
    Medication,
    evaluate,
    ingredient_summary,
    label_classes,
    load_rules,
    overall_risk,
)

log = logging.getLogger(__name__)

DISCLAIMER = (
    "This tool is for education and is not medical advice. It can miss interactions. "
    "Ask a pharmacist or doctor before changing how you take any medication."
)
EXCERPT_CHARS = 600
ALIASES_PATH = Path(__file__).parent / "data" / "brand_aliases.json"


def load_aliases(path: Path = ALIASES_PATH) -> dict[str, list[str]]:
    """Brand-name fallbacks (lower-case name -> generic ingredient names)."""
    with open(path, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


class Orchestrator:
    def __init__(self, rxnorm, openfda, store, llm=None, rules: dict | None = None, aliases: dict | None = None, keep_history: bool = True):
        self.rxnorm, self.openfda, self.store, self.llm = rxnorm, openfda, store, llm
        self.rules = rules or load_rules()
        self.aliases = load_aliases() if aliases is None else aliases
        self.keep_history = keep_history

    # -- step 1 ---------------------------------------------------------
    def _normalize(self, item: dict) -> Medication:
        name = item["name"].strip()
        key = f"rxnorm2:{name.lower()}"  # v2: earlier misses (e.g. Vicodin) must not be reused
        hit, data = self.store.cache_lookup(key)
        if not hit:
            data = self.rxnorm.normalize(name)  # may raise RxNormError -> caller decides
            if not data:
                data = self._from_alias(name)
            self.store.cache_set(key, data)
        med = Medication(
            input_name=name,
            dose_mg=item.get("dose_mg"),
            frequency_per_day=item.get("frequency_per_day"),
        )
        if data:
            med.rxcui, med.resolved_name = data["rxcui"], data["name"]
            med.ingredients = [Ingredient(i["rxcui"], i["name"]) for i in data["ingredients"]]
        return med

    def _from_alias(self, name: str) -> dict | None:
        """Fallback for brand names RxNorm cannot resolve: look up the known generic ingredients instead."""
        generics = self.aliases.get(" ".join(name.lower().split()))
        if not generics:
            return None
        ingredients: list[dict] = []
        for generic in generics:
            found = self.rxnorm.normalize(generic)
            for ing in (found or {}).get("ingredients", []):
                if ing["name"] not in [i["name"] for i in ingredients]:
                    ingredients.append(ing)
        return {"rxcui": None, "name": name, "ingredients": ingredients} if ingredients else None

    # -- step 3 ---------------------------------------------------------
    def _fetch_labels(self, ingredient_names: list[str]) -> dict:
        """Full label text per ingredient (used by the engine); failures are skipped."""
        labels: dict[str, dict] = {}
        for name in ingredient_names:
            key = f"openfda2:{name.lower()}"  # v2: labels now include FDA class names
            hit, label = self.store.cache_lookup(key)
            if not hit:
                try:
                    label = self.openfda.label_for_ingredient(name)
                except Exception as exc:  # labels are best effort; never fail the whole check
                    log.warning("openFDA lookup failed for %s: %s", name, exc)
                    continue
                self.store.cache_set(key, label)
            if label:
                labels[name] = label
        return labels

    @staticmethod
    def _excerpts(labels: dict) -> dict:
        """Short excerpts for display in the UI."""
        return {n: {k: v[:EXCERPT_CHARS] for k, v in sections.items() if not k.startswith("_")} for n, sections in labels.items()}

    # -- step 4 ---------------------------------------------------------
    def _explain(self, flags: list[Flag], labels: dict) -> tuple[str, str, str | None]:
        """Fill ``flag.explanation``; return ``(summary, source, note)``.

        ``note`` says why template text was used when an LLM is configured but failed.
        """
        note = None
        if self.llm and flags:
            try:
                out = self.llm.explain([f.to_dict() for f in flags], labels)
                per_flag = {int(e["index"]): str(e["explanation"]) for e in out["per_flag"]}
                summary = str(out["summary"])
                if all(i in per_flag for i in range(len(flags))):
                    for i, f in enumerate(flags):
                        f.explanation = per_flag[i]
                    return summary, "llm", None
                note = "The LLM response did not explain every flag, so template text was used."
            except Exception as exc:  # malformed or failed LLM output -> template fallback
                note = f"LLM not used: {str(exc)[:300] or type(exc).__name__}"
                log.warning("LLM explanation discarded: %s", note)
        elif self.llm:
            note = None  # nothing to explain
        for f in flags:
            f.explanation = f.detail
        return self._template_summary(flags), "template", note

    @staticmethod
    def _template_summary(flags: list[Flag]) -> str:
        if not flags:
            return (
                "No duplicate ingredients, known interactions or dose problems were found. "
                "This does not prove the combination is safe: the checks cover a limited set of drugs and FDA label text. "
                "Ask a pharmacist before combining medications."
            )
        high = sum(f.severity == "high" for f in flags)
        return f"Found {len(flags)} item(s) to review, {high} of them high priority. See the details below."

    # -- entry point ----------------------------------------------------
    def analyze(self, items: list[dict]) -> dict:
        meds = [self._normalize(i) for i in items]
        ingredient_names = sorted({i.name for m in meds for i in m.ingredients})
        labels = self._fetch_labels(ingredient_names)
        flags = evaluate(meds, self.rules, labels)
        excerpts = self._excerpts(labels)
        summary, source, note = self._explain(flags, excerpts)

        response = {
            "risk_level": overall_risk(flags),
            "summary": summary,
            "explanation_source": source,
            "explanation_note": note,
            "medications": [
                {
                    "input_name": m.input_name,
                    "resolved_name": m.resolved_name,
                    "rxcui": m.rxcui,
                    "recognized": m.recognized,
                    "ingredients": [i.name for i in m.ingredients],
                }
                for m in meds
            ],
            "ingredient_summary": ingredient_summary([m for m in meds if m.recognized], self.rules, label_classes(labels, self.rules)[0]),
            "flags": [f.to_dict() for f in flags],
            "label_excerpts": excerpts,
            "disclaimer": DISCLAIMER,
        }
        response["history_id"] = self.store.save_history({"medications": items}, response) if self.keep_history else None
        return response
