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
        self.assertIn("LLM not used", out["explanation_note"])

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

    def test_label_text_catches_pair_missing_from_rules(self):
        class Rx(FakeRxNorm):
            DATA = {
                "glucophage": {"rxcui": "10", "name": "Glucophage", "ingredients": [{"rxcui": "6809", "name": "metformin"}]},
                "tagamet": {"rxcui": "11", "name": "Tagamet", "ingredients": [{"rxcui": "2756", "name": "cimetidine"}]},
            }

        class Fda(FakeFDA):
            def label_for_ingredient(self, name):
                if name == "metformin":
                    return {"drug_interactions": "Cimetidine raises metformin levels. " + "x" * 2000, "_classes": ["Biguanide [EPC]"]}
                return {"warnings": "none"}

        orch = Orchestrator(Rx(), Fda(), Store(":memory:"))
        out = orch.analyze([{"name": "Glucophage"}, {"name": "Tagamet"}])
        self.assertEqual(out["risk_level"], "moderate")
        self.assertEqual([f["code"] for f in out["flags"]], ["LABEL_MENTION"])
        # the engine saw the full text, but the UI only gets a short excerpt
        self.assertLessEqual(len(out["label_excerpts"]["metformin"]["drug_interactions"]), 600)
        self.assertNotIn("_classes", out["label_excerpts"]["metformin"])
        row = next(r for r in out["ingredient_summary"] if r["name"] == "metformin")
        self.assertEqual(row["classes"], ["Biguanide"])

    def test_clean_result_says_it_is_not_proof_of_safety(self):
        out = build().analyze([{"name": "Advil"}])
        self.assertEqual(out["risk_level"], "none")
        self.assertIn("does not prove", out["summary"])

    def test_unresolved_brand_falls_back_to_alias_table(self):
        class Rx(FakeRxNorm):
            DATA = {
                "hydrocodone": {"rxcui": "5489", "name": "hydrocodone", "ingredients": [{"rxcui": "5489", "name": "hydrocodone"}]},
                "acetaminophen": {"rxcui": "161", "name": "acetaminophen", "ingredients": [{"rxcui": "161", "name": "acetaminophen"}]},
                "valium": {"rxcui": "3322", "name": "Valium", "ingredients": [{"rxcui": "3322", "name": "diazepam"}]},
            }  # note: no "vicodin" entry, like the real RxNorm miss

        out = Orchestrator(Rx(), FakeFDA(), Store(":memory:")).analyze([{"name": "Valium"}, {"name": "Vicodin"}])
        vicodin = out["medications"][1]
        self.assertTrue(vicodin["recognized"])
        self.assertEqual(vicodin["ingredients"], ["hydrocodone", "acetaminophen"])
        self.assertEqual(out["risk_level"], "high")  # opioid + benzodiazepine

    def test_unknown_name_without_alias_is_still_unrecognized(self):
        out = build().analyze([{"name": "Vicodin"}])  # FakeRxNorm knows nothing about it, and no ingredient lookups succeed
        self.assertFalse(out["medications"][0]["recognized"])

    def test_history_can_be_turned_off(self):
        orch = Orchestrator(FakeRxNorm(), FakeFDA(), Store(":memory:"), keep_history=False)
        out = orch.analyze(ITEMS)
        self.assertIsNone(out["history_id"])
        self.assertEqual(orch.store.recent_history(), [])

    def test_history_is_saved(self):
        orch = build()
        out = orch.analyze(ITEMS)
        hist = orch.store.recent_history()
        self.assertEqual(hist[0]["id"], out["history_id"])


if __name__ == "__main__":
    unittest.main()
