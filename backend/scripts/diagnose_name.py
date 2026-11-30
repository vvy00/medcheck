"""Show exactly what RxNorm returns for one drug name (needs internet).

    python -m scripts.diagnose_name Vicodin

Use it when a name prints NOT RECOGNIZED: it shows each close match RxNorm
offered, whether the match is a usable concept, and which ingredients it links to.
"""
from __future__ import annotations

import sys

import httpx

BASE = "https://rxnav.nlm.nih.gov/REST"


def get(http: httpx.Client, path: str, params: dict | None = None) -> dict:
    try:
        resp = http.get(f"{BASE}{path}", params=params)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # diagnostic tool: show the problem instead of crashing
        print(f"   ! request failed for {path}: {exc}")
        return {}


def main(name: str) -> None:
    http = httpx.Client(timeout=10.0)
    print(f"RxNorm lookup for: {name!r}\n")

    print("1) approximateTerm (closest matches)")
    cands = get(http, "/approximateTerm.json", {"term": name, "maxEntries": 10}).get("approximateGroup", {}).get("candidate", []) or []
    if not cands:
        print("   no candidates returned")
    seen: list[str] = []
    for c in cands:
        print(f"   rxcui={c.get('rxcui')} score={c.get('score')} rank={c.get('rank')} source={c.get('source')} name={c.get('name')}")
        if c.get("rxcui") not in seen:
            seen.append(c["rxcui"])

    print("\n2) what each distinct candidate is, and its ingredients")
    for rxcui in seen[:5]:
        props = get(http, f"/rxcui/{rxcui}/properties.json").get("properties") or {}
        print(f"   {rxcui}: name={props.get('name')!r} tty={props.get('tty')} suppressed={props.get('suppress')}")
        groups = get(http, f"/rxcui/{rxcui}/related.json", {"tty": "IN"}).get("relatedGroup", {}).get("conceptGroup", []) or []
        names = [p["name"] for g in groups for p in (g.get("conceptProperties") or [])]
        print(f"      ingredients: {names or 'none'}")

    print("\n3) product search (drugs endpoint)")
    groups = get(http, "/drugs.json", {"name": name}).get("drugGroup", {}).get("conceptGroup", []) or []
    shown = False
    for g in groups:
        for p in (g.get("conceptProperties") or [])[:3]:
            print(f"   [{g.get('tty')}] {p.get('rxcui')}: {p.get('name')}")
            shown = True
    if not shown:
        print("   no products returned")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print('Usage: python -m scripts.diagnose_name "Drug name"')
        sys.exit(2)
    main(sys.argv[1])
