# MedCheck: medication overlap and interaction checker

A capstone web app that takes a list of medications and flags **duplicate active ingredients**, **overlapping drug classes** (e.g. two NSAIDs), **known risky pairs**, and **daily doses over the limit**.

It uses two public NIH/FDA APIs:

| API | Used for |
|---|---|
| [RxNorm / RxNav](https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html) | Turn brand names and typos into generic active ingredients |
| [openFDA drug labels](https://open.fda.gov/apis/try-the-api/) | Pull official warnings and interaction text for context |

> **Not medical advice.** This is an educational project. The rules in `backend/app/data/rules.json` are a small curated demo set and must be reviewed by a clinician before any real-world use.

## Key design rule

The **safety engine decides**, the **LLM only explains**. Flags come from deterministic, tested code. The LLM (optional) rewrites them in plain English from the flags and FDA excerpts, and its output is validated; if it is missing or malformed, template text is used. The LLM can never add, remove or re-rank a flag.

## Architecture

```
Next.js UI  ──POST /api/analyze──▶  Orchestrator ──▶ RxNorm  (normalize)
                                        │        ──▶ Safety Engine (pure logic)
                                        │        ──▶ openFDA (labels)
                                        │        ──▶ LLM (explain, optional)
                                        └──▶ SQLite cache + history
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module-by-module detail and the API contract.

## Run it

**Backend** (Python 3.10+):
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env        # optional: add LLM keys
uvicorn app.main:app --reload  # http://localhost:8000/docs
```

**Frontend** (Node 18+):
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev                    # http://localhost:3000
```

**Tests** (no network needed):
```bash
cd backend && pytest           # or: python -m unittest discover -s tests -t .
```

## Repo layout

```
backend/app/safety_engine.py    deterministic checks (the core)
backend/app/orchestrator.py     one request, end to end
backend/app/clients/            rxnorm.py, openfda.py, llm.py
backend/app/cache.py            SQLite cache + history
backend/app/data/rules.json     curated classes, pair rules, dose limits
backend/app/main.py             FastAPI routes
backend/tests/                  engine, orchestrator and cache tests
frontend/                       Next.js UI (form, alert cards, ingredient ledger)
docs/ARCHITECTURE.md            design notes and API contract
```

## Known limitations

- Dose checks only work for **single-ingredient** products; for combos like Excedrin the entered dose is ambiguous, so it is not checked (the app says so).
- Classes and limits come from a small curated table, not a full drug database.
- openFDA label text is free-form; excerpts are shown for context and are not parsed into rules.
- Only labels matched by generic name are fetched; some ingredients may have no label.
