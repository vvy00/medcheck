# Architecture

Maps to the four layers in the project flowchart.

## 1. Client (`frontend/`)
- `app/page.js`: holds state, calls `POST /api/analyze`.
- `components/MedicationForm.js`: editable medication rows (name, optional dose mg, optional times/day) and example chips.
- `components/Results.js`: overall banner, flag cards (severity shown as text and colour), the **ingredient ledger** (daily mg vs label limit and maximum), and collapsible FDA excerpts (warnings, drug interactions, dosing).
- `components/History.js`: recent checks from `GET /api/history`; select one to reopen it.

## 2. Backend (`backend/app/`)

### `orchestrator.py`
`Orchestrator.analyze(items)`:
1. Normalize each name (RxNorm, cached 7 days by default).
2. `safety_engine.evaluate` produces flags.
3. Fetch FDA label excerpts per ingredient (cached; failures are logged and skipped).
4. LLM explains flags (optional). Output must contain an explanation for **every** flag index and a summary; otherwise template text is used.
5. Save to history and return the response.

All dependencies are injected, so tests use fakes.

### `safety_engine.py`
Pure functions over `Medication` / `Ingredient` objects.

| Code | Severity | Trigger |
|---|---|---|
| `DUPLICATE_INGREDIENT` | high | same ingredient in 2+ entries |
| `CLASS_OVERLAP` | per rule | 2+ different ingredients in one watched class |
| `PAIR_INTERACTION` | per rule | class pair or ingredient pair rule matches |
| `DOSE_OVER_LIMIT` | moderate / high | summed mg/day > label limit / > absolute maximum |
| `UNRECOGNIZED_MEDICATION` | low | RxNorm found no match |
| `DOSE_NOT_CHECKED` | low | dose entered for a combination product |

Overall risk is the highest severity present, or `none`. To add a rule, edit `data/rules.json`; no code change is needed.

### `clients/`
- `rxnorm.py`: `approximateTerm` → `properties` → `related?tty=IN`.
- `openfda.py`: searches `openfda.generic_name`, prefers single-ingredient labels. A 404 means "no match" and returns `None`.
- `llm.py`: Gemini or OpenAI over REST with a grounded system prompt and JSON output.

### `cache.py`
SQLite with a `cache` table (JSON + expiry) and a `history` table. `cache_lookup` returns `(hit, value)` so a remembered "not found" is not re-fetched.

## 3. API contract

`POST /api/analyze`
```json
{"medications": [{"name": "Advil", "dose_mg": 400, "frequency_per_day": 4}]}
```
Response (abridged):
```json
{
  "risk_level": "high|moderate|low|none",
  "summary": "...",
  "explanation_source": "llm|template",
  "medications": [{"input_name": "Advil", "resolved_name": "...", "rxcui": "...", "recognized": true, "ingredients": ["ibuprofen"]}],
  "ingredient_summary": [{"name": "ibuprofen", "sources": ["..."], "total_daily_mg": 1600, "label_max_mg": 1200, "absolute_max_mg": 3200}],
  "flags": [{"code": "...", "severity": "...", "title": "...", "detail": "...", "ingredients": [], "medications": [], "explanation": "..."}],
  "label_excerpts": {"ibuprofen": {"warnings": "..."}},
  "disclaimer": "...",
  "history_id": 1
}
```
Errors: `422` invalid input, `502` RxNorm unavailable.

`GET /api/history?limit=20` returns recent checks. `GET /api/health` returns status.

## 4. Testing
`backend/tests/` covers each engine rule (including boundaries such as exactly-at-maximum), orchestrator behaviour with fake clients (LLM fallback, openFDA failure, caching, history), and the cache store.
