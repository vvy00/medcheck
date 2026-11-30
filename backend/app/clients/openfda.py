"""openFDA drug label client.

Docs: https://open.fda.gov/apis/try-the-api/
An API key is optional; it only raises the rate limit.

The label's ``openfda.pharm_class_epc`` (FDA Established Pharmacologic Class) is
returned under ``_classes`` and used to classify drugs automatically.

Note: ``openfda.rxcui`` on a label lists *product-level* RxCUIs, not
ingredient RxCUIs, so we search by generic name instead and prefer labels
whose only generic name is the ingredient we asked about.
"""
from __future__ import annotations

import httpx

URL = "https://api.fda.gov/drug/label.json"

# Label sections we care about; each is a list of strings in the API response.
SECTIONS = ("boxed_warning", "warnings", "drug_interactions", "dosage_and_administration")


class OpenFDAError(RuntimeError):
    """openFDA could not be reached or returned an unexpected response."""


class OpenFDAClient:
    def __init__(self, api_key: str | None = None, client: httpx.Client | None = None):
        self._key = api_key
        self._http = client or httpx.Client(timeout=10.0)

    def label_for_ingredient(self, ingredient: str) -> dict | None:
        """Return ``{section: text, "_classes": [...]}`` for the best-matching label, or ``None``."""
        params = {"search": f'openfda.generic_name:"{ingredient}"', "limit": 5}
        if self._key:
            params["api_key"] = self._key
        try:
            resp = self._http.get(URL, params=params)
            if resp.status_code == 404:  # openFDA's way of saying "no matches"
                return None
            resp.raise_for_status()
            results = resp.json().get("results", [])
        except (httpx.HTTPError, ValueError) as exc:
            raise OpenFDAError(f"openFDA request failed for {ingredient}: {exc}") from exc
        if not results:
            return None

        def single_ingredient(label: dict) -> bool:
            names = [n.lower() for n in label.get("openfda", {}).get("generic_name", [])]
            return names == [ingredient.lower()]

        best = next((r for r in results if single_ingredient(r)), results[0])
        label = {s: " ".join(best[s]) for s in SECTIONS if best.get(s)}
        classes = best.get("openfda", {}).get("pharm_class_epc", [])
        if classes:
            label["_classes"] = list(classes)  # e.g. ["Benzodiazepine [EPC]"]; "_" keys are not label text
        return label
