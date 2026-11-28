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

You need two terminals open at once: one for the backend and one for the website. Then open http://localhost:3000.

### Windows (PowerShell)

**Backend** (Python 3.10+), terminal 1:
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API docs are at http://127.0.0.1:8000/docs.

**Frontend** (Node 18+), terminal 2:
```powershell
cd frontend
copy .env.local.example .env.local
npm install
npm run dev
```

If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

**Tests** (no network needed):
```powershell
cd backend
.venv\Scripts\Activate.ps1
pytest
```

### Mac / Linux

**Backend**, terminal 1:
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env        # optional: add LLM keys
uvicorn app.main:app --reload
```

**Frontend**, terminal 2:
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

**Tests:**
```bash
cd backend && pytest
```

### Troubleshooting

- **"Failed to fetch" on the page:** the backend isn't running, or the page can't reach it. Make sure terminal 1 is running, then set `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000` in `frontend/.env.local` and restart `npm run dev`.
- Run the one-time setup lines (`python -m venv`, `pip install`, `npm install`, copying `.env.local.example`) only once. After that, just run the `uvicorn` and `npm run dev` commands.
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
