# SolSense — Free Live Deployment Report & Guide

> **Status:** Deployment configs prepared locally. **Public URLs are not live yet** — account creation and environment secrets must be completed on the provider dashboards (no paid plans or credit cards required).

## 1. Selected Strictly-Free Hosting Stack
| Layer | Provider | Free-Tier Summary |
|---|---|---|
| **Frontend** (`frontend/`) | **Vercel (Hobby Free)** | Permanent free static HTTPS hosting, global CDN, auto-deploy from GitHub. |
| **Backend** (`backend/`) | **Render (Free Web Service)** | Free Python/Gunicorn HTTPS service; sleeps after 15 min idle (cold start ~30–60s). |
| **Database** (MySQL 8 compatible) | **TiDB Serverless (Free)** | 5 GB persistent MySQL-compatible storage with TLS, no credit card required. |

## 2. Deployment Files Created / Updated
- `frontend/src/services/api.js` — `API_BASE_URL` now reads `import.meta.env.VITE_API_BASE_URL` (falls back to `http://127.0.0.1:5000/api` locally).
- `frontend/src/services/messaging.js` — Same `VITE_API_BASE_URL` configuration.
- `frontend/vercel.json` — SPA rewrite rule so deep routes (`/dashboard`, `/settings`, etc.) work on refresh.
- `backend/Procfile` — Production WSGI entry (`gunicorn "run:app" --bind 0.0.0.0:$PORT`).
- `backend/requirements.txt` — Added `gunicorn==23.0.0`.

## 3. Environment Variables Required (Names Only — Never Commit Values)
- **Render (Backend):** `DATABASE_URL` (TiDB MySQL TLS URL), `CORS_ORIGINS` (your Vercel URL), `FIREBASE_CREDENTIALS_PATH` (Render Secret File path), `FLASK_ENV=production`.
- **Vercel (Frontend):** `VITE_API_BASE_URL` (`https://<your-render-app>.onrender.com/api`), `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID`, `VITE_FIREBASE_VAPID_KEY`.

## 4. Exact Steps to Go Live
1. **TiDB Serverless:** Create a free cluster → copy the MySQL connection string (`DATABASE_URL`).
2. **Render:** Connect `https://github.com/barathharish-vs/SolSense`, set Root Directory to `backend`, Start Command `gunicorn "run:app" --bind 0.0.0.0:$PORT`, upload your Firebase service-account JSON as a **Secret File**, set env vars above, deploy, and run `flask db upgrade` once from the Render Shell.
3. **Vercel:** Import the GitHub repo, set Root Directory to `frontend`, add all `VITE_*` env vars above, and deploy.
4. **Firebase Console:** Add your `https://<your-app>.vercel.app` domain under **Authentication → Settings → Authorized domains**.
5. **Verify Live:** Open `https://<your-render-app>.onrender.com/api/health`, then sign in on your Vercel URL and test Dashboard, Plants, Weather Sync, Analytics CSV export, and Browser Push Notifications.
