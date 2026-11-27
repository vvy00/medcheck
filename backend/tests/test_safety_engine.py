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
