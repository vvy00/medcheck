# Deploying to Vercel

## Recommended: one project with Vercel Services
The repo root has a `vercel.json` that tells Vercel there are two services on one domain:

| Path | Service | Folder |
|---|---|---|
| `/api/*` | FastAPI backend (entrypoint `backend/index.py`) | `backend/` |
| everything else | Next.js website | `frontend/` |

Because both are on the same address, the website calls the API at `/api/...` and no CORS setup is needed.

### Steps
1. Push the repo to GitHub.
2. On vercel.com, **Add New → Project** and import the repo. Leave **Root Directory** as `./` and the preset as **Services**.
3. Environment variables are optional (see below). Click **Deploy**.
4. Open `<your-site>/api/health`. It should return `{"status":"ok", ...}`. Then open `<your-site>` and run a check.

### Environment variables (optional)
| Name | Value | Notes |
|---|---|---|
| `LLM_PROVIDER`, `LLM_MODEL`, `GEMINI_API_KEY` | see README | leave unset for built-in explanations |
| `HISTORY_ENABLED` | `true` | see below |

Never put keys in the repo. Add them in the Vercel dashboard only.

## Alternative: two separate projects
Import the repo twice: one with **Root Directory** `backend`, one with `frontend`. On the frontend set `NEXT_PUBLIC_API_URL` to the backend's URL (no trailing slash), and on the backend set `CORS_ORIGINS` to the frontend's URL. Redeploy after changing either (`NEXT_PUBLIC_` values are baked in at build time).

## What differs from running locally
- **Serverless instances do not share files.** The SQLite cache lives in `/tmp` and is per instance: it speeds up warm requests but is forgotten on cold starts.
- **Server-side history is off by default on Vercel** (`HISTORY_ENABLED=false`): it would not persist, and everyone would see each other's medication lists. The website instead keeps "Recent checks" in each visitor's own browser (localStorage), so nothing is shared. Do not turn the server history on for a public deployment without per-user storage.
- **A public site with an LLM key lets anyone spend your quota.** Keep the AI off for the public deployment, or add rate limiting first.
- **The first request after idle time is slower** (cold start).
- Vercel Services is in beta, and its configuration format has changed before. If the build complains about `vercel.json`, check Vercel's current Services docs.
- Check Vercel's current function limits (duration, size) against your plan.
