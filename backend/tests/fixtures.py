"""Shared test helpers: build normalized medications without calling RxNorm."""
from app.safety_engine import Ingredient, Medication


def med(name, *ingredients, dose=None, freq=None):
    """``med("Advil", "ibuprofen", dose=200, freq=4)``"""
    return Medication(
        input_name=name,
        resolved_name=name,
        rxcui="0",
        ingredients=[Ingredient(str(i), n) for i, n in enumerate(ingredients)],
        dose_mg=dose,
        frequency_per_day=freq,
    )


ADVIL = lambda **kw: med("Advil", "ibuprofen", **kw)
TYLENOL = lambda **kw: med("Tylenol", "acetaminophen", **kw)
EXCEDRIN = lambda **kw: med("Excedrin", "acetaminophen", "aspirin", "caffeine", **kw)
WARFARIN = lambda **kw: med("Warfarin", "warfarin", **kw)
