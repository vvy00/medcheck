"""API orchestrator (node 2): coordinates one ``POST /api/analyze`` request.

Pipeline:
    1. normalize each medication name via RxNorm            (cached)
    2. run the deterministic safety engine
    3. fetch FDA label excerpts for each ingredient         (cached, best effort)
    4. ask the LLM to explain the engine's flags            (optional, validated)
    5. save the result to history and return JSON

Dependencies are injected (``rxnorm``, ``openfda``, ``llm``, ``store``) so the
whole flow can be tested with fakes and no network.
"""
from __future__ import annotations

import logging

from .safety_engine import (
    Flag,
    Ingredient,
    Medication,
    evaluate,
    ingredient_summary,
    load_rules,
    overall_risk,
)

log = logging.getLogger(__name__)

DISCLAIMER = (
    "This tool is for education and is not medical advice. It can miss interactions. "
    "Ask a pharmacist or doctor before changing how you take any medication."
)
EXCERPT_CHARS = 600


class Orchestrator:
    def __init__(self, rxnorm, openfda, store, llm=None, rules: dict | None = None):
        self.rxnorm, self.openfda, self.store, self.llm = rxnorm, openfda, store, llm
        self.rules = rules or load_rules()

    # -- step 1 ---------------------------------------------------------
    def _normalize(self, item: dict) -> Medication:
        name = item["name"].strip()
        key = f"rxnorm:{name.lower()}"
        hit, data = self.store.cache_lookup(key)
        if not hit:
            data = self.rxnorm.normalize(name)  # may raise RxNormError -> caller decides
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

    # -- step 3 ---------------------------------------------------------
    def _label_excerpts(self, ingredient_names: list[str]) -> dict:
        excerpts: dict[str, dict] = {}
        for name in ingredient_names:
            key = f"openfda:{name.lower()}"
            hit, label = self.store.cache_lookup(key)
            if not hit:
                try:
                    label = self.openfda.label_for_ingredient(name)
                except Exception as exc:  # labels are best effort; never fail the whole check
                    log.warning("openFDA lookup failed for %s: %s", name, exc)
                    continue
                self.store.cache_set(key, label)
            if label:
                excerpts[name] = {k: v[:EXCERPT_CHARS] for k, v in label.items() if k != "dosage_and_administration"}
        return excerpts

    # -- step 4 ---------------------------------------------------------
    def _explain(self, flags: list[Flag], labels: dict) -> tuple[str, str]:
        """Fill ``flag.explanation`` and return ``(summary, source)``."""
        template_summary = self._template_summary(flags)
        if self.llm and flags:
            try:
                out = self.llm.explain([f.to_dict() for f in flags], labels)
                per_flag = {int(e["index"]): str(e["explanation"]) for e in out["per_flag"]}
                summary = str(out["summary"])
                if all(i in per_flag for i in range(len(flags))):
                    for i, f in enumerate(flags):
                        f.explanation = per_flag[i]
                    return summary, "llm"
            except Exception as exc:  # malformed or failed LLM output -> template fallback
                log.warning("LLM explanation discarded: %s", exc)
        for f in flags:
            f.explanation = f.detail
        return template_summary, "template"

    @staticmethod
    def _template_summary(flags: list[Flag]) -> str:
        if not flags:
            return "No duplicate ingredients, class overlaps or dose problems were found in the medications you entered."
        high = sum(f.severity == "high" for f in flags)
        return f"Found {len(flags)} item(s) to review, {high} of them high priority. See the details below."

    # -- entry point ----------------------------------------------------
    def analyze(self, items: list[dict]) -> dict:
        meds = [self._normalize(i) for i in items]
        flags = evaluate(meds, self.rules)
        ingredient_names = sorted({i.name for m in meds for i in m.ingredients})
        labels = self._label_excerpts(ingredient_names)
        summary, source = self._explain(flags, labels)

        response = {
            "risk_level": overall_risk(flags),
            "summary": summary,
            "explanation_source": source,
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
            "ingredient_summary": ingredient_summary([m for m in meds if m.recognized], self.rules),
            "flags": [f.to_dict() for f in flags],
            "label_excerpts": labels,
            "disclaimer": DISCLAIMER,
        }
        response["history_id"] = self.store.save_history({"medications": items}, response)
        return response
