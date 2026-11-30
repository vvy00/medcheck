"""RxNorm (NIH RxNav) client: turns brand names and typos into active ingredients.

Docs: https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html
No API key is required.

Flow for one input string:
    approximateTerm  ->  closest-matching RxCUIs (tolerates typos like "advill")
    properties       ->  the concept's name and term type (tty)
    related?tty=IN   ->  generic active ingredients (Excedrin -> 3 ingredients)
    drugs?name=      ->  fallback product search when no candidate has ingredients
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
        """Return ``{"rxcui", "name", "ingredients": [{"rxcui", "name"}]}`` or ``None`` if unmatched.

        Discontinued brands (e.g. Vicodin) often have an obsolete top match with no
        ingredient links, so we try several candidates, then fall back to a product
        search by name, and use the first one that resolves to ingredients.
        """
        for rxcui in self._approximate_candidates(name):
            found = self._resolve(rxcui, name)
            if found:
                return found
        for rxcui in self._product_candidates(name):
            found = self._resolve(rxcui, name)
            if found:
                return found
        return None

    def _approximate_candidates(self, name: str, limit: int = 5) -> list[str]:
        """RxCUIs of the closest matches (tolerates typos), best first, without repeats."""
        data = self._get("/approximateTerm.json", {"term": name, "maxEntries": 10})
        seen: list[str] = []
        for cand in data.get("approximateGroup", {}).get("candidate", []) or []:
            rxcui = str(cand.get("rxcui", ""))
            if rxcui and rxcui not in seen:
                seen.append(rxcui)
        return seen[:limit]

    def _product_candidates(self, name: str, limit: int = 3) -> list[str]:
        """Fallback: RxCUIs of drug products whose name matches (``/drugs`` endpoint)."""
        data = self._get("/drugs.json", {"name": name})
        out: list[str] = []
        for group in data.get("drugGroup", {}).get("conceptGroup", []) or []:
            if group.get("tty") not in ("SBD", "SCD", "BPCK", "GPCK"):
                continue
            for prop in group.get("conceptProperties", []) or []:
                if prop["rxcui"] not in out:
                    out.append(prop["rxcui"])
        return out[:limit]

    def _resolve(self, rxcui: str, typed_name: str) -> dict | None:
        """Turn one RxCUI into its active ingredients, or ``None`` if it has none."""
        props = self._get(f"/rxcui/{rxcui}/properties.json").get("properties") or {}
        if not props:  # obsolete or unknown concept
            return None
        concept_name = props.get("name") or typed_name

        if props.get("tty") == "IN":  # already an ingredient
            ingredients = [{"rxcui": rxcui, "name": concept_name}]
        else:
            related = self._get(f"/rxcui/{rxcui}/related.json", {"tty": "IN"})
            ingredients = []
            for group in related.get("relatedGroup", {}).get("conceptGroup", []) or []:
                for prop in group.get("conceptProperties", []) or []:
                    ingredients.append({"rxcui": prop["rxcui"], "name": prop["name"]})

        if not ingredients:
            return None
        return {"rxcui": rxcui, "name": concept_name, "ingredients": ingredients}
