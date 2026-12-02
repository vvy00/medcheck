# Deploying to Vercel

The project is two apps, so it becomes **two Vercel projects from the same GitHub repo**:

| Project | Root Directory | What it is |
|---|---|---|
| medcheck-api | `backend` | FastAPI (Python) |
| medcheck | `frontend` | Next.js website |

## Steps
1. Push the repo to GitHub.
2. On vercel.com, sign in with GitHub, then **Add New → Project** and import the repo.
3. **Backend first.** Set **Root Directory** to `backend`. Vercel detects FastAPI from `backend/index.py` and `requirements.txt`. Deploy, then open `<backend-url>/api/health`. It should return `{"status":"ok", ...}`.
4. **Frontend.** Add New → Project, import the same repo, set **Root Directory** to `frontend`, and add the environment variable `NEXT_PUBLIC_API_URL` = the backend URL (no trailing slash). Deploy.
5. **Allow the website to call the API.** In the backend project, add `CORS_ORIGINS` = the frontend URL, then redeploy the backend.
6. Open the frontend URL and run a check.

`NEXT_PUBLIC_` values are baked in at build time, so redeploy the frontend after changing it.

## Environment variables (backend project)
| Name | Value | Notes |
|---|---|---|
| `CORS_ORIGINS` | your frontend URL(s), comma separated | required |
| `LLM_PROVIDER`, `LLM_MODEL`, `GEMINI_API_KEY` | see README | optional; leave unset for built-in explanations |
| `HISTORY_ENABLED` | `true` | optional; see below |

Never put keys in the repo. Add them in the Vercel dashboard only.

## What differs from running locally
- **Serverless instances do not share files.** The SQLite cache lives in `/tmp` and is per instance: it speeds up warm requests but is forgotten on cold starts.
- **History is off by default on Vercel** (`HISTORY_ENABLED=false`). It would not persist, and on a public site everyone would see each other's medication lists. Do not turn it on for a public deployment without adding per-user storage.
- **A public site with an LLM key lets anyone spend your quota.** Keep the AI off for the public deployment, or add rate limiting first.
- **The first request after idle time is slower** (cold start).
- Check Vercel's current function limits (duration, size) against your plan.
