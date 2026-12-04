"""Unit tests for the deterministic safety engine. No network needed.

Run with either:  pytest   or   python -m unittest discover -s tests -t .
"""
import unittest

from app.safety_engine import Medication, evaluate, ingredient_summary, load_rules, overall_risk
from tests.fixtures import ADVIL, EXCEDRIN, TYLENOL, WARFARIN, med


def codes(flags):
    return [f.code for f in flags]


class DuplicateIngredients(unittest.TestCase):
    def test_tylenol_plus_excedrin_duplicates_acetaminophen(self):
        flags = evaluate([TYLENOL(), EXCEDRIN()])
        dup = [f for f in flags if f.code == "DUPLICATE_INGREDIENT"]
        self.assertEqual(len(dup), 1)
        self.assertEqual(dup[0].ingredients, ["acetaminophen"])
        self.assertEqual(dup[0].severity, "high")

    def test_brand_and_generic_of_same_drug(self):
        flags = evaluate([ADVIL(), med("Ibuprofen", "ibuprofen")])
        self.assertIn("DUPLICATE_INGREDIENT", codes(flags))

    def test_no_duplicate_when_ingredients_differ(self):
        self.assertNotIn("DUPLICATE_INGREDIENT", codes(evaluate([ADVIL(), TYLENOL()])))


class ClassOverlap(unittest.TestCase):
    def test_advil_plus_excedrin_is_nsaid_overlap(self):
        flags = evaluate([ADVIL(), EXCEDRIN()])
        overlap = [f for f in flags if f.code == "CLASS_OVERLAP"]
        self.assertEqual(len(overlap), 1)
        self.assertEqual(set(overlap[0].ingredients), {"ibuprofen", "aspirin"})
        self.assertEqual(overall_risk(flags), "high")

    def test_same_ingredient_is_not_class_overlap(self):
        flags = evaluate([ADVIL(), med("Ibuprofen", "ibuprofen")])
        self.assertNotIn("CLASS_OVERLAP", codes(flags))


class PairInteractions(unittest.TestCase):
    def test_nsaid_with_warfarin(self):
        flags = evaluate([WARFARIN(), ADVIL()])
        pair = [f for f in flags if f.code == "PAIR_INTERACTION"]
        self.assertEqual(len(pair), 1)
        self.assertEqual(pair[0].severity, "high")

    def test_acetaminophen_with_warfarin_is_moderate(self):
        pair = [f for f in evaluate([WARFARIN(), TYLENOL()]) if f.code == "PAIR_INTERACTION"]
        self.assertEqual([f.severity for f in pair], ["moderate"])

    def test_aspirin_inside_excedrin_triggers_warfarin_rule(self):
        pair = [f for f in evaluate([WARFARIN(), EXCEDRIN()]) if f.code == "PAIR_INTERACTION"]
        self.assertTrue(any("aspirin" in f.ingredients for f in pair))


class OpioidBenzodiazepine(unittest.TestCase):
    XANAX = staticmethod(lambda: med("Xanax", "alprazolam"))
    VALIUM = staticmethod(lambda: med("Valium", "diazepam"))
    PERCOCET = staticmethod(lambda: med("Percocet", "oxycodone", "acetaminophen"))
    VICODIN = staticmethod(lambda: med("Vicodin", "hydrocodone", "acetaminophen"))

    def _pair(self, a, b):
        return [f for f in evaluate([a, b]) if f.code == "PAIR_INTERACTION"]

    def test_xanax_with_percocet(self):
        pair = self._pair(self.XANAX(), self.PERCOCET())
        self.assertEqual([f.severity for f in pair], ["high"])
        self.assertEqual(set(pair[0].ingredients), {"oxycodone", "alprazolam"})

    def test_valium_with_vicodin(self):
        pair = self._pair(self.VALIUM(), self.VICODIN())
        self.assertEqual([f.severity for f in pair], ["high"])
        self.assertEqual(set(pair[0].ingredients), {"hydrocodone", "diazepam"})

    def test_overall_risk_is_high(self):
        self.assertEqual(overall_risk(evaluate([self.XANAX(), self.PERCOCET()])), "high")

    def test_two_benzodiazepines_overlap(self):
        flags = evaluate([self.XANAX(), self.VALIUM()])
        self.assertEqual([f.code for f in flags], ["CLASS_OVERLAP"])


class SourceAndEmergency(unittest.TestCase):
    def test_sources_by_kind(self):
        rule = evaluate([med("Xanax", "alprazolam"), med("Percocet", "oxycodone", "acetaminophen")])[0]
        self.assertEqual(rule.to_dict()["source"], "rule")
        self.assertIn("breathing", rule.to_dict()["emergency"])
        label = evaluate([med("A", "metformin"), med("B", "cimetidine")], labels={"metformin": {"warnings": "Avoid cimetidine."}})[0]
        self.assertEqual(label.to_dict()["source"], "fda_label")
        self.assertIsNone(label.to_dict()["emergency"])
        unknown = evaluate([Medication(input_name="zzzz")])[0]
        self.assertEqual(unknown.to_dict()["source"], "app")

    def test_rule_without_emergency_text_has_none(self):
        flags = evaluate([med("Lisinopril", "lisinopril"), med("Losartan", "losartan")])
        self.assertIsNone(flags[0].to_dict()["emergency"])


class ReportedCombinations(unittest.TestCase):
    """The ten combinations from the project checklist, using RxNorm-style ingredient names."""

    CASES = [
        # (name, ingredients) pairs and the minimum severity expected
        (("Xanax", ["alprazolam"]), ("Percocet", ["oxycodone", "acetaminophen"]), "high"),
        (("Valium", ["diazepam"]), ("Vicodin", ["hydrocodone", "acetaminophen"]), "high"),
        (("Zoloft", ["sertraline"]), ("Ultram", ["tramadol"]), "high"),
        (("Prozac", ["fluoxetine"]), ("Ultram", ["tramadol"]), "high"),
        (("Benadryl", ["diphenhydramine"]), ("Xanax", ["alprazolam"]), "moderate"),
        (("Advil", ["ibuprofen"]), ("Lithobid", ["lithium"]), "high"),
        (("Coumadin", ["warfarin"]), ("Aspirin", ["aspirin"]), "high"),
        (("Clarithromycin", ["clarithromycin"]), ("Colcrys", ["colchicine"]), "high"),
        (("Lexapro", ["escitalopram"]), ("tramadol", ["tramadol"]), "high"),
        (("Cymbalta", ["duloxetine"]), ("tramadol", ["tramadol"]), "high"),
    ]

    def test_each_combination_is_flagged_without_any_label_text(self):
        rank = {"moderate": 2, "high": 3}
        for a, b, minimum in self.CASES:
            with self.subTest(f"{a[0]} + {b[0]}"):
                flags = evaluate([med(a[0], *a[1]), med(b[0], *b[1])])
                self.assertGreaterEqual(rank.get(overall_risk(flags), 0), rank[minimum], [f.title for f in flags])

    def test_salt_names_still_match(self):
        flags = evaluate([ADVIL(), med("Lithobid", "lithium carbonate")])
        self.assertIn("PAIR_INTERACTION", codes(flags))

    def test_two_antidepressants_overlap(self):
        flags = evaluate([med("Zoloft", "sertraline"), med("Prozac", "fluoxetine")])
        self.assertEqual(codes(flags), ["CLASS_OVERLAP"])


class DoseLimits(unittest.TestCase):
    def test_under_label_limit_is_clean(self):
        self.assertEqual(evaluate([ADVIL(dose=200, freq=4)]), [])  # 800 mg

    def test_over_label_limit_is_moderate(self):
        flags = evaluate([ADVIL(dose=400, freq=4)])  # 1600 mg
        self.assertEqual([(f.code, f.severity) for f in flags], [("DOSE_OVER_LIMIT", "moderate")])

    def test_over_absolute_max_is_high(self):
        flags = evaluate([ADVIL(dose=800, freq=5)])  # 4000 mg > 3200
        self.assertEqual(flags[0].severity, "high")

    def test_exactly_at_absolute_max_is_not_high(self):
        flags = evaluate([ADVIL(dose=800, freq=4)])  # 3200 mg
        self.assertEqual([f.severity for f in flags], ["moderate"])

    def test_doses_are_summed_across_entries(self):
        two = [ADVIL(dose=400, freq=4), med("Motrin", "ibuprofen", dose=400, freq=4)]  # 3200 total
        codes_ = codes(evaluate(two))
        self.assertIn("DOSE_OVER_LIMIT", codes_)
        self.assertIn("DUPLICATE_INGREDIENT", codes_)

    def test_combination_product_dose_is_not_guessed(self):
        flags = evaluate([EXCEDRIN(dose=500, freq=8)])
        self.assertEqual(codes(flags), ["DOSE_NOT_CHECKED"])

    def test_missing_frequency_skips_dose_check(self):
        self.assertEqual(evaluate([ADVIL(dose=5000)]), [])


class LabelCrossReference(unittest.TestCase):
    """Combinations NOT in rules.json are caught by reading FDA label text."""

    METFORMIN = staticmethod(lambda: med("Glucophage", "metformin"))
    CIMETIDINE = staticmethod(lambda: med("Tagamet", "cimetidine"))
    LABELS = {"metformin": {"drug_interactions": "Cimetidine can increase metformin blood levels and the risk of lactic acidosis."}}

    def test_uncurated_pair_is_caught_from_label_text(self):
        flags = evaluate([self.METFORMIN(), self.CIMETIDINE()], labels=self.LABELS)
        hit = [f for f in flags if f.code == "LABEL_MENTION"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "moderate")
        self.assertEqual(set(hit[0].ingredients), {"metformin", "cimetidine"})
        self.assertIn("lactic acidosis", hit[0].detail)

    def test_no_labels_means_no_label_flags(self):
        self.assertEqual(evaluate([self.METFORMIN(), self.CIMETIDINE()]), [])

    def test_mention_of_a_drug_not_in_the_list_is_ignored(self):
        self.assertEqual(evaluate([self.METFORMIN(), TYLENOL()], labels=self.LABELS), [])

    def test_class_wording_in_label_matches(self):
        labels = {"acetaminophen": {"warnings": "Ask a doctor before use if you are taking a blood thinner."}}
        flags = evaluate([TYLENOL(), med("Eliquis", "apixaban")], labels=labels)
        self.assertEqual([f.code for f in flags], ["LABEL_MENTION"])

    def test_pair_already_flagged_by_curated_rule_is_not_repeated(self):
        labels = {"ibuprofen": {"drug_interactions": "Warfarin: increased bleeding risk."}}
        flags = evaluate([WARFARIN(), ADVIL()], labels=labels)
        self.assertEqual([f.code for f in flags], ["PAIR_INTERACTION"])

    def test_ingredients_inside_one_combination_product_are_not_cross_flagged(self):
        labels = {"acetaminophen": {"warnings": "Contains aspirin and caffeine."}}
        self.assertEqual(evaluate([EXCEDRIN()], labels=labels), [])

    def test_whole_word_match_only(self):
        labels = {"metformin": {"warnings": "Not related to cimetidines."}}
        self.assertEqual(evaluate([self.METFORMIN(), self.CIMETIDINE()], labels=labels), [])

    def test_boxed_warning_text_is_searched(self):
        labels = {"metformin": {"boxed_warning": "Avoid cimetidine."}}
        flags = evaluate([self.METFORMIN(), self.CIMETIDINE()], labels=labels)
        self.assertEqual([f.code for f in flags], ["LABEL_MENTION"])


class FdaClassification(unittest.TestCase):
    """Drugs not named in rules.json are classified from openFDA's pharm_class_epc."""

    def test_fda_class_makes_unlisted_drug_join_a_rule(self):
        # "estazolam" is not in rules.json; its FDA class says it is a benzodiazepine
        labels = {"estazolam": {"_classes": ["Benzodiazepine [EPC]"]}}
        flags = evaluate([med("Estazolam", "estazolam"), med("Percocet", "oxycodone", "acetaminophen")], labels=labels)
        pair = [f for f in flags if f.code == "PAIR_INTERACTION"]
        self.assertEqual([f.severity for f in pair], ["high"])

    def test_without_fda_class_unlisted_drug_is_not_flagged(self):
        flags = evaluate([med("Estazolam", "estazolam"), med("Percocet", "oxycodone", "acetaminophen")])
        self.assertEqual(flags, [])

    def test_same_fda_class_gives_a_note(self):
        labels = {
            "atorvastatin": {"_classes": ["HMG-CoA Reductase Inhibitor [EPC]"]},
            "rosuvastatin": {"_classes": ["HMG-CoA Reductase Inhibitor [EPC]"]},
        }
        flags = evaluate([med("Lipitor", "atorvastatin"), med("Crestor", "rosuvastatin")], labels=labels)
        self.assertEqual([(f.code, f.severity) for f in flags], [("SAME_DRUG_CLASS", "low")])
        self.assertIn("HMG-CoA Reductase Inhibitor", flags[0].detail)

    def test_same_class_not_repeated_when_a_rule_already_flagged_it(self):
        labels = {"ibuprofen": {"_classes": ["Nonsteroidal Anti-inflammatory Drug [EPC]"]},
                  "naproxen": {"_classes": ["Nonsteroidal Anti-inflammatory Drug [EPC]"]}}
        flags = evaluate([ADVIL(), med("Aleve", "naproxen")], labels=labels)
        self.assertEqual([f.code for f in flags], ["CLASS_OVERLAP"])

    def test_ignored_fda_class_is_skipped(self):
        rules = load_rules()
        rules["ignore_fda_classes"] = ["Analgesic"]
        labels = {"a": {"_classes": ["Analgesic [EPC]"]}, "b": {"_classes": ["Analgesic [EPC]"]}}
        self.assertEqual(evaluate([med("A", "a"), med("B", "b")], rules, labels), [])

    def test_ingredient_summary_shows_classes(self):
        from app.safety_engine import label_classes
        rules = load_rules()
        shown, _ = label_classes({"alprazolam": {"_classes": ["Benzodiazepine [EPC]"]}}, rules)
        rows = ingredient_summary([med("Xanax", "alprazolam")], rules, shown)
        self.assertEqual(rows[0]["classes"], ["Benzodiazepine"])


class MoreClassRules(unittest.TestCase):
    CASES = [
        (("Viagra", ["sildenafil"]), ("Nitrostat", ["nitroglycerin"]), "high"),
        (("Zocor", ["simvastatin"]), ("Biaxin", ["clarithromycin"]), "high"),
        (("Nardil", ["phenelzine"]), ("Zoloft", ["sertraline"]), "high"),
        (("Nardil", ["phenelzine"]), ("Ultram", ["tramadol"]), "high"),
        (("Coumadin", ["warfarin"]), ("Diflucan", ["fluconazole"]), "high"),
        (("Zestril", ["lisinopril"]), ("Cozaar", ["losartan"]), "moderate"),
        (("Zestril", ["lisinopril"]), ("Aldactone", ["spironolactone"]), "moderate"),
        (("Advil", ["ibuprofen"]), ("Zestril", ["lisinopril"]), "moderate"),
        (("Neurontin", ["gabapentin"]), ("Percocet", ["oxycodone", "acetaminophen"]), "moderate"),
    ]

    def test_each_rule_fires(self):
        rank = {"moderate": 2, "high": 3}
        for a, b, minimum in self.CASES:
            with self.subTest(f"{a[0]} + {b[0]}"):
                flags = evaluate([med(a[0], *a[1]), med(b[0], *b[1])])
                self.assertGreaterEqual(rank.get(overall_risk(flags), 0), rank[minimum], [f.title for f in flags])

    def test_unrelated_statin_is_not_flagged_with_clarithromycin(self):
        flags = evaluate([med("Lipitor", "atorvastatin"), med("Biaxin", "clarithromycin")])
        self.assertEqual(flags, [])


class EdgeCases(unittest.TestCase):
    def test_unrecognized_medication(self):
        ghost = Medication(input_name="zzzz")
        flags = evaluate([ghost, ADVIL()])
        self.assertEqual(codes(flags), ["UNRECOGNIZED_MEDICATION"])
        self.assertEqual(overall_risk(flags), "low")

    def test_empty_and_single_safe_list(self):
        self.assertEqual(overall_risk(evaluate([])), "none")
        self.assertEqual(overall_risk(evaluate([TYLENOL()])), "none")

    def test_flags_sorted_most_severe_first(self):
        flags = evaluate([Medication(input_name="zzzz"), ADVIL(), EXCEDRIN()])
        ranks = {"high": 3, "moderate": 2, "low": 1}
        self.assertEqual([ranks[f.severity] for f in flags], sorted((ranks[f.severity] for f in flags), reverse=True))

    def test_ingredient_summary_totals(self):
        rows = ingredient_summary([ADVIL(dose=200, freq=3)], load_rules())
        self.assertEqual(rows[0]["total_daily_mg"], 600)
        self.assertEqual(rows[0]["label_max_mg"], 1200)


if __name__ == "__main__":
    unittest.main()
