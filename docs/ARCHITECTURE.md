# Architecture

Maps to the four layers in the project flowchart.

## 1. Client (`frontend/`)
Two pages:
- `/` (`app/page.js`): landing page. Explains what MedCheck checks, how it works and what it cannot do, shows a real example result, and links to the checker.
- `/check` (`app/check/page.js`): the checker. Holds state and calls `POST /api/analyze`. Links back to the landing page.

- `components/MedicationForm.js`: editable medication rows (name, optional dose mg, optional times/day) and example chips.
- `components/Results.js`: overall banner, flag cards (severity shown as text and colour), the **ingredient ledger** (daily mg vs label limit and maximum), and collapsible FDA excerpts (warnings, drug interactions, dosing).
- `components/History.js`: recent checks from `GET /api/history`; select one to reopen it.

## 2. Backend (`backend/app/`)

### `orchestrator.py`
`Orchestrator.analyze(items)`:
1. Normalize each name (RxNorm, cached 7 days by default).
2. Fetch full FDA labels per ingredient (cached; failures are logged and skipped).
3. `safety_engine.evaluate` produces flags from the curated rules plus the label text. Only short excerpts are sent to the UI.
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
| `SAME_DRUG_CLASS` | low | two different drugs share an FDA pharmacologic class (note, not a warning) |
| `LABEL_MENTION` | moderate | one drug's FDA label (drug interactions or warnings section) names another drug in the list, or its class, e.g. "blood thinner". Catches combinations that are not in `rules.json`. Skipped for pairs already flagged by a curated rule. |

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
  "explanation_note": "why template text was used, when an LLM is configured but failed (else null)",
  "medications": [{"input_name": "Advil", "resolved_name": "...", "rxcui": "...", "recognized": true, "ingredients": ["ibuprofen"]}],
  "ingredient_summary": [{"name": "ibuprofen", "sources": ["..."], "total_daily_mg": 1600, "label_max_mg": 1200, "absolute_max_mg": 3200}],
  "flags": [{"code": "...", "severity": "...", "title": "...", "detail": "...", "ingredients": [], "medications": [], "explanation": "...", "source": "rule|fda_label|fda_class|app", "emergency": "short urgent-help note or null"}],
  "label_excerpts": {"ibuprofen": {"warnings": "..."}},
  "disclaimer": "...",
  "history_id": 1
}
```
Errors: `422` invalid input, `502` RxNorm unavailable.

`GET /api/history?limit=20` returns recent checks. `GET /api/health` returns status.

## 4. Testing
`backend/tests/` covers each engine rule (including boundaries such as exactly-at-maximum), orchestrator behaviour with fake clients (LLM fallback, openFDA failure, caching, history), and the cache store.

## 5. Live smoke test
`python -m scripts.smoke_test` (run from `backend/`, needs internet) pushes a checklist of ten known-dangerous pairs through the real RxNorm and openFDA services and the engine. For each it prints the ingredients RxNorm resolved and every flag raised, so a failure shows whether the cause is the name lookup, the label lookup, or a missing rule. Pass two names to test your own pair: `python -m scripts.smoke_test Xanax Percocet`.

## 6. Drug classification
Class-level rules need to know which class each drug belongs to. Two sources feed the same internal class names:
1. **Curated lists** in `rules.json` (`classes`). Reviewed by hand, always available.
2. **openFDA** `openfda.pharm_class_epc` (FDA Established Pharmacologic Class) on each drug's label. `epc_map` in `rules.json` maps FDA class text onto the internal names, so any drug FDA classifies as, say, a benzodiazepine or an SSRI joins those class rules automatically, even if it is not in the curated list.

FDA class names are also shown in the UI's ingredient list. If an FDA class causes noisy "same type of drug" notes, add its name to `ignore_fda_classes`.

Limits: classification tells the engine *what a drug is*; someone still has to decide which class pairs are dangerous, so only the pairs written in `pair_rules` are flagged. A drug openFDA does not classify falls back to the curated lists.

## 7. Frontend features
- **Warning source**: every flag carries `source` (`rule`, `fda_label`, `fda_class`, `app`) and the UI explains it under "Where did this warning come from?".
- **Emergency note**: a pair rule in `rules.json` may carry a short `emergency` text, shown with that flag. Have a clinician review these.
- **Private history**: recent checks and the last medication list are kept in the visitor's browser only (localStorage).
- **Loading steps** while a check runs, and a "Clear all" button on the form.
- The "not medical advice" wording lives on the landing page ("What MedCheck can't do" and the footer) and under every result.
