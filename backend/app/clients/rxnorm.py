"""RxNorm (NIH RxNav) client: turns brand names and typos into active ingredients.

Docs: https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html
No API key is required.

Flow for one input string:
    approximateTerm  ->  best-matching RxCUI (tolerates typos like "advill")
    properties       ->  the concept's name and term type (tty)
    related?tty=IN   ->  generic active ingredients (Excedrin -> 3 ingredients)
"""
from __future__ import annotations

import httpx

BASE = "https://rxnav.nlm.nih.gov/REST"


class RxNormError(RuntimeError):
    """RxNorm could not be reached or returned an unexpected response."""


class RxNormClient:
    def __init__(self, client: httpx.Client | None = None):
        self._http = client or httpx.Client(timeout=10.0)

    def _get(self, path: str, params: dict | None = None) -> dict:
        try:
            resp = self._http.get(f"{BASE}{path}", params=params)
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RxNormError(f"RxNorm request failed for {path}: {exc}") from exc

    def normalize(self, name: str) -> dict | None:
        """Return ``{"rxcui", "name", "ingredients": [{"rxcui", "name"}]}`` or ``None`` if unmatched."""
        data = self._get("/approximateTerm.json", {"term": name, "maxEntries": 1})
        candidates = data.get("approximateGroup", {}).get("candidate", [])
        if not candidates:
            return None
        rxcui = candidates[0]["rxcui"]

        props = self._get(f"/rxcui/{rxcui}/properties.json").get("properties", {})
        concept_name = props.get("name") or name
        tty = props.get("tty")

        if tty == "IN":  # already an ingredient
            ingredients = [{"rxcui": rxcui, "name": concept_name}]
        else:
            related = self._get(f"/rxcui/{rxcui}/related.json", {"tty": "IN"})
            ingredients = []
            for group in related.get("relatedGroup", {}).get("conceptGroup", []):
                for prop in group.get("conceptProperties", []) or []:
                    ingredients.append({"rxcui": prop["rxcui"], "name": prop["name"]})

        if not ingredients:
            return None
        return {"rxcui": rxcui, "name": concept_name, "ingredients": ingredients}
