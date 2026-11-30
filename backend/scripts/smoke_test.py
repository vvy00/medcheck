"""Live end-to-end check: runs real drug names through RxNorm, openFDA and the engine.

Run from the backend folder (needs internet):
    python -m scripts.smoke_test                 # the built-in checklist
    python -m scripts.smoke_test Xanax Percocet  # any pair you like

For each pair it prints the ingredients RxNorm found and every flag raised, so a
failure shows whether the name lookup, the label lookup, or a rule is the cause.
"""
from __future__ import annotations

import sys

from app.cache import Store
from app.clients.openfda import OpenFDAClient
from app.clients.rxnorm import RxNormClient
from app.orchestrator import Orchestrator
from app.safety_engine import SEVERITY_RANK

# (drug A, drug B, minimum overall risk expected)
CHECKLIST = [
    ("Xanax", "Percocet", "high"),
    ("Valium", "Vicodin", "high"),
    ("Zoloft", "Ultram", "high"),
    ("Prozac", "Ultram", "high"),
    ("Benadryl", "Xanax", "moderate"),
    ("Advil", "Lithobid", "high"),
    ("Coumadin", "Aspirin", "high"),
    ("Clarithromycin", "Colcrys", "high"),
    ("Lexapro", "tramadol", "high"),
    ("Cymbalta", "tramadol", "high"),
    # more demo pairs
    ("Tylenol", "Excedrin", "high"),
    ("Advil", "Aleve", "high"),
    ("Viagra", "Nitrostat", "high"),
    ("Zocor", "Clarithromycin", "high"),
    ("Nardil", "Zoloft", "high"),
    ("Coumadin", "Diflucan", "high"),
    ("Lisinopril", "Losartan", "moderate"),
    ("Neurontin", "Percocet", "moderate"),
]


def run(orch: Orchestrator, checklist=CHECKLIST, out=print) -> int:
    """Run the checklist, print a report, and return the number of failures."""
    failures = 0
    for a, b, minimum in checklist:
        result = orch.analyze([{"name": a}, {"name": b}])
        ok = SEVERITY_RANK[result["risk_level"]] >= SEVERITY_RANK[minimum]
        failures += not ok
        out(f"\n{'PASS' if ok else 'FAIL'}  {a} + {b}   (expected at least {minimum}, got {result['risk_level']})")
        for med in result["medications"]:
            found = ", ".join(med["ingredients"]) or "NOT RECOGNIZED"
            out(f"      {med['input_name']:<16} -> {found}")
        for row in result["ingredient_summary"]:
            if row.get("classes"):
                out(f"      class of {row['name']}: {', '.join(row['classes'])}")
        for flag in result["flags"]:
            out(f"      [{flag['severity']}] {flag['code']}: {flag['title']}")
    out(f"\n{len(checklist) - failures}/{len(checklist)} passed")
    return failures


def main(argv: list[str]) -> int:
    orch = Orchestrator(RxNormClient(), OpenFDAClient(), Store(":memory:"))
    if len(argv) == 2:
        checklist = [(argv[0], argv[1], "moderate")]
    elif argv:
        print("Give exactly two drug names, or none to run the checklist.")
        return 2
    else:
        checklist = CHECKLIST
    return 1 if run(orch, checklist) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
