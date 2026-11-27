"""Orchestrator tests using fake clients and an in-memory store."""
import unittest

from app.cache import Store
from app.orchestrator import Orchestrator


class FakeRxNorm:
    DATA = {
        "advil": {"rxcui": "1", "name": "Advil", "ingredients": [{"rxcui": "5640", "name": "ibuprofen"}]},
        "excedrin": {
            "rxcui": "2",
            "name": "Excedrin",
            "ingredients": [
                {"rxcui": "161", "name": "acetaminophen"},
                {"rxcui": "1191", "name": "aspirin"},
                {"rxcui": "1886", "name": "caffeine"},
            ],
        },
    }

    def __init__(self):
        self.calls = 0

    def normalize(self, name):
        self.calls += 1
        return self.DATA.get(name.lower())


class FakeFDA:
    def __init__(self, fail=False):
        self.fail = fail

    def label_for_ingredient(self, name):
        if self.fail:
            raise RuntimeError("boom")
        return {"warnings": f"{name} warning text", "drug_interactions": "x" * 2000}


class FakeLLM:
    def __init__(self, output):
        self.output = output

    def explain(self, flags, labels):
        return self.output


ITEMS = [{"name": "Advil"}, {"name": "Excedrin"}]


def build(llm=None, fda=None):
    return Orchestrator(FakeRxNorm(), fda or FakeFDA(), Store(":memory:"), llm)


class OrchestratorTests(unittest.TestCase):
    def test_end_to_end_with_template_explanations(self):
        out = build().analyze(ITEMS)
        self.assertEqual(out["risk_level"], "high")
        self.assertEqual(out["explanation_source"], "template")
        self.assertTrue(all(f["explanation"] for f in out["flags"]))
        self.assertIn("ibuprofen", out["label_excerpts"])
        self.assertLessEqual(len(out["label_excerpts"]["ibuprofen"]["drug_interactions"]), 600)

    def test_unknown_drug_is_reported_not_fatal(self):
        out = build().analyze([{"name": "Advil"}, {"name": "notadrug"}])
        self.assertEqual([m["recognized"] for m in out["medications"]], [True, False])
        self.assertIn("UNRECOGNIZED_MEDICATION", [f["code"] for f in out["flags"]])

    def test_valid_llm_output_is_used(self):
        probe = build().analyze(ITEMS)
        n = len(probe["flags"])
        llm = FakeLLM({"summary": "S", "per_flag": [{"index": i, "explanation": f"E{i}"} for i in range(n)]})
        out = build(llm).analyze(ITEMS)
        self.assertEqual(out["explanation_source"], "llm")
        self.assertEqual(out["summary"], "S")
        self.assertEqual(out["flags"][0]["explanation"], "E0")

    def test_llm_cannot_change_flags(self):
        probe = build().analyze(ITEMS)
        llm = FakeLLM({"summary": "S", "per_flag": [{"index": i, "explanation": "e"} for i in range(len(probe["flags"]))]})
        out = build(llm).analyze(ITEMS)
        self.assertEqual([(f["code"], f["severity"]) for f in out["flags"]], [(f["code"], f["severity"]) for f in probe["flags"]])

    def test_malformed_llm_output_falls_back(self):
        out = build(FakeLLM({"nonsense": True})).analyze(ITEMS)
        self.assertEqual(out["explanation_source"], "template")

    def test_incomplete_llm_output_falls_back(self):
        # Advil + Excedrin + Tylenol raises 2 flags; the LLM only explains one of them.
        items = ITEMS + [{"name": "Tylenol"}]
        orch = build(FakeLLM({"summary": "S", "per_flag": [{"index": 0, "explanation": "only one"}]}))
        orch.rxnorm.DATA = {**FakeRxNorm.DATA, "tylenol": {"rxcui": "3", "name": "Tylenol", "ingredients": [{"rxcui": "161", "name": "acetaminophen"}]}}
        out = orch.analyze(items)
        self.assertGreaterEqual(len(out["flags"]), 2)
        self.assertEqual(out["explanation_source"], "template")

    def test_openfda_failure_does_not_fail_the_check(self):
        out = build(fda=FakeFDA(fail=True)).analyze(ITEMS)
        self.assertEqual(out["label_excerpts"], {})
        self.assertEqual(out["risk_level"], "high")

    def test_rxnorm_results_are_cached(self):
        orch = build()
        orch.analyze(ITEMS)
        orch.analyze(ITEMS)
        self.assertEqual(orch.rxnorm.calls, 2)  # one per drug, not per request

    def test_history_is_saved(self):
        orch = build()
        out = orch.analyze(ITEMS)
        hist = orch.store.recent_history()
        self.assertEqual(hist[0]["id"], out["history_id"])


if __name__ == "__main__":
    unittest.main()
