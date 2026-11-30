"""RxNorm client tests with a fake HTTP client (no network)."""
import sys
import types
import unittest

try:
    import httpx  # noqa: F401
except ImportError:  # lets these tests run where httpx is not installed
    stub = types.ModuleType("httpx")
    stub.Client, stub.HTTPError = object, Exception
    sys.modules["httpx"] = stub

from app.clients.rxnorm import RxNormClient


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


class FakeHttp:
    """Routes URL paths to canned JSON; unknown paths return {}."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def get(self, url, params=None):
        path = url.split("/REST", 1)[1]
        self.calls.append(path)
        return FakeResponse(self.routes.get(path, {}))


def cands(*ids):
    return {"approximateGroup": {"candidate": [{"rxcui": i, "score": "10"} for i in ids]}}


def related(*pairs):
    return {"relatedGroup": {"conceptGroup": [{"tty": "IN", "conceptProperties": [{"rxcui": r, "name": n} for r, n in pairs]}]}}


class RxNormTests(unittest.TestCase):
    def test_brand_resolves_to_ingredients(self):
        http = FakeHttp({
            "/approximateTerm.json": cands("1"),
            "/rxcui/1/properties.json": {"properties": {"name": "Advil", "tty": "BN"}},
            "/rxcui/1/related.json": related(("5640", "ibuprofen")),
        })
        out = RxNormClient(http).normalize("advil")
        self.assertEqual(out["ingredients"], [{"rxcui": "5640", "name": "ibuprofen"}])

    def test_ingredient_name_resolves_to_itself(self):
        http = FakeHttp({
            "/approximateTerm.json": cands("161"),
            "/rxcui/161/properties.json": {"properties": {"name": "acetaminophen", "tty": "IN"}},
        })
        out = RxNormClient(http).normalize("acetaminophen")
        self.assertEqual(out["ingredients"][0]["name"], "acetaminophen")

    def test_skips_obsolete_top_candidate_and_uses_next(self):
        # Vicodin case: best match is an obsolete concept with no properties/ingredients
        http = FakeHttp({
            "/approximateTerm.json": cands("OBSOLETE", "OBSOLETE", "2"),
            "/rxcui/2/properties.json": {"properties": {"name": "Vicodin", "tty": "BN"}},
            "/rxcui/2/related.json": related(("5489", "hydrocodone"), ("161", "acetaminophen")),
        })
        out = RxNormClient(http).normalize("Vicodin")
        self.assertEqual([i["name"] for i in out["ingredients"]], ["hydrocodone", "acetaminophen"])
        self.assertEqual(http.calls.count("/rxcui/OBSOLETE/properties.json"), 1)  # duplicates tried once

    def test_candidate_with_no_ingredients_is_skipped(self):
        http = FakeHttp({
            "/approximateTerm.json": cands("9", "2"),
            "/rxcui/9/properties.json": {"properties": {"name": "Odd", "tty": "BN"}},
            "/rxcui/9/related.json": {"relatedGroup": {"conceptGroup": []}},
            "/rxcui/2/properties.json": {"properties": {"name": "Vicodin", "tty": "BN"}},
            "/rxcui/2/related.json": related(("5489", "hydrocodone")),
        })
        self.assertEqual(RxNormClient(http).normalize("vicodin")["rxcui"], "2")

    def test_falls_back_to_product_search(self):
        http = FakeHttp({
            "/approximateTerm.json": {"approximateGroup": {}},
            "/drugs.json": {"drugGroup": {"conceptGroup": [
                {"tty": "BN"},
                {"tty": "SBD", "conceptProperties": [{"rxcui": "77", "name": "Hydrocodone / APAP [Vicodin]"}]},
            ]}},
            "/rxcui/77/properties.json": {"properties": {"name": "Hydrocodone / APAP [Vicodin]", "tty": "SBD"}},
            "/rxcui/77/related.json": related(("5489", "hydrocodone"), ("161", "acetaminophen")),
        })
        out = RxNormClient(http).normalize("vicodin")
        self.assertEqual(out["rxcui"], "77")

    def test_unknown_name_returns_none(self):
        self.assertIsNone(RxNormClient(FakeHttp({})).normalize("zzzz"))


if __name__ == "__main__":
    unittest.main()
