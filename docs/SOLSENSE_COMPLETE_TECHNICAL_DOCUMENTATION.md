# SolSense — Complete Technical Documentation & Architecture Audit

> **Project:** SolSense — AI-Powered Solar Plant Monitoring, Fault Detection and Power Prediction System
> **Audit Mode:** Read-only analysis (no existing source files, configs, models, or database records modified). Secrets/credentials redacted.

---

## 1. Executive Summary
SolSense is a full-stack, multi-user photovoltaic (PV) monitoring platform built with **React + Vite** (frontend), **Python + Flask** (backend REST API), **MySQL 8** (relational database via SQLAlchemy + Alembic), **Firebase Email/Password Auth**, **Firebase Cloud Messaging (FCM)**, **Open-Meteo Weather API**, and a **Scikit-learn** solar power prediction pipeline.

Key verified strengths:
- **Multi-user security:** All 22 user-facing REST endpoints enforce Firebase ID-token verification (`@require_firebase_auth`) and plant ownership (`plants.owner_uid`), returning `401` when unauthenticated and `404` for unowned/legacy plants.
- **Data provenance:** Four ingestion adapters (`csv_historical`, `python_simulation`, `esp32_sensor`, `college_inverter`) normalize data into a single canonical schema preserving `NULL` vs. measured `0.0` and `is_simulated` separation.
- **Automated test baseline:** `49 passed, 0 failed` backend tests (`pytest tests/ -q`), `27 passed, 0 failed` ML tests (`pytest ml/tests/ -q`), and passing Vite production build (`npm run build`).

---

## 2. Complete Folder Structure

```text
solsense/
├── .env / .gitignore / README.md / system_10__date_2023_01_01.csv
├── backend/
│   ├── run.py                          # Flask dev server entry point (port 5000)
│   ├── requirements.txt / pytest.ini / .env.example
│   ├── migrations/versions/            # 6 Alembic revisions (head: b3c4d5e6f7a8)
│   ├── app/
│   │   ├── __init__.py                 # Application factory create_app()
│   │   ├── auth.py                     # @require_firebase_auth & get_owned_plant()
│   │   ├── config.py / extensions.py   # Flask config, SQLAlchemy, Migrate, CORS
│   │   ├── models.py                   # 10 SQLAlchemy ORM models
│   │   ├── adapters/                   # CSV/Excel, Simulation, ESP32, Inverter adapters
│   │   ├── schemas/                    # Canonical solar reading validation schema
│   │   ├── routes/                     # 12 Flask API blueprints
│   │   └── services/                   # Analytics, fault, weather, prediction, ingestion, notification
│   └── tests/                          # 10 pytest modules (49 passing tests)
├── database/
│   ├── schema.sql / seed.sql           # Reference MySQL DDL and seed files
├── docs/
│   ├── PHASE_7_RESEARCH_DRAFT.md       # Journal paper draft
│   ├── FINAL_SUBMISSION_CHECKLIST.md   # Readiness checklist
│   └── SOLSENSE_COMPLETE_TECHNICAL_DOCUMENTATION.md
├── frontend/
│   ├── index.html / package.json / vite.config.js / tailwind.config.js / postcss.config.js
│   ├── public/firebase-messaging-sw.js # FCM background push service worker
│   └── src/
│       ├── main.jsx / App.jsx / index.css
│       ├── config/firebase.js          # Firebase app, auth, lazy messaging init
│       ├── context/AuthContext.jsx     # Email/Password auth state & token refresh
│       ├── components/NoPlantEmptyState.jsx
│       ├── layouts/                    # AppLayout.jsx (FCM toast), Sidebar.jsx, Header.jsx
│       ├── pages/                      # SignIn, Dashboard, WeatherMonitoring, SolarPerformance, FaultDetection, AnalyticsReports, SettingsProfile
│       ├── services/                   # api.js (authFetch + CSV Blob), messaging.js (FCM)
│       └── utils/freshness.js          # Live / Stale / Offline / Demo helper
└── ml/
    ├── features.py / data_loader.py / train_model.py / predict.py
    ├── models/                         # solar_power_model.joblib, solar_power_model_v2.joblib
    └── tests/                          # 3 pytest modules (27 passing tests)
```

---

## 3. Frontend Architecture
- **Routing (`App.jsx`):** Wraps the app in `<AuthProvider>`. `/` and `/login` render `SignIn` when unauthenticated (redirecting to `/dashboard` when signed in). All 6 app pages (`/dashboard`, `/weather`, `/solar-performance`, `/faults`, `/analytics`, `/settings`) sit inside `<ProtectedRoute><AppLayout /></ProtectedRoute>`.
- **Theme:** Linen (`#F1ECE3`), Navy (`#14213D`), Amber (`#FFB020`).
- **Key Components:**
  - `AuthContext.jsx` — Firebase Email/Password `login`, `register` (with `updateProfile`, `reload`, `getIdToken(true)`), `resetPassword`, `logout`, `getIdToken`, and `onAuthStateChanged`.
  - `api.js` — `authFetch(url, options)` automatically attaches `Authorization: Bearer <idToken>`. `analyticsService.downloadCsv()` uses authenticated `fetch` → `Blob` → temporary `<a download>` with delayed `URL.revokeObjectURL(..., 1000)`.
  - `messaging.js` — Explicit `enableBrowserNotifications()`, `disableBrowserNotifications()`, `getBrowserNotificationStatus()`, `sendTestBrowserNotification()`, and `listenForegroundMessages()`.
  - `AppLayout.jsx` — Mounts one foreground FCM listener showing an in-app toast banner and native `new Notification(...)` when permission is `granted`.
  - `Header.jsx` — Displays live active fault alerts from `GET /api/faults` with unread dot and click-to-navigate to `/faults`.
  - `NoPlantEmptyState.jsx` — Reusable empty state rendered on `404` across all 5 plant-dependent pages with a **Create Solar Plant** form supporting optional `latitude` and `longitude`.

---

## 4. Backend Architecture
- **Entry point (`run.py`):** Starts Flask app created by `create_app()` (`app/__init__.py`).
- **Auth middleware (`app/auth.py`):**
  - `@require_firebase_auth` validates `Authorization: Bearer <Firebase ID token>` via `firebase-admin` using `FIREBASE_CREDENTIALS_PATH` (never hardcoded). Sets `g.firebase_user`. Returns `401` for missing/invalid tokens and `503` when Firebase Admin is unconfigured.
  - `get_owned_plant(plant_id, uid)` returns the matching `Plant` only if `owner_uid == uid`. Legacy `owner_uid=None` plants (including `PVDAQ-10`) are never exposed to user calls.
- **Request flow:** HTTP Request → CORS → Blueprint Route → `@require_firebase_auth` → `get_owned_plant()` → Service Layer → SQLAlchemy ORM → MySQL → JSON/CSV Response.

---

## 5. API Reference

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/health` | Public | Health and DB connectivity check |
| `GET` | `/api/plants` | Firebase Bearer | List only plants owned by current UID |
| `POST` | `/api/plants` | Firebase Bearer | Create plant (`id`, `name`, `location`, `capacity_kw`, optional `latitude`/`longitude`); sets `owner_uid` |
| `PUT` | `/api/plants/<plant_id>` | Firebase Bearer | Update owned plant metadata/coordinates |
| `DELETE` | `/api/plants/<plant_id>` | Firebase Bearer | Delete owned plant (cascades children) |
| `GET` | `/api/dashboard` | Firebase Bearer | Summary KPIs, hourly AC power curve, `total_energy_kwh`, `weather_summary`, `fault_summary`, string telemetry |
| `GET` | `/api/solar` | Firebase Bearer | Real readings, daily trends, matched comparisons, string telemetry (`start_date`/`end_date`) |
| `GET` | `/api/weather` | Firebase Bearer | Latest weather observation and history (`range=7D`) |
| `POST` | `/api/weather/sync` | Firebase Bearer | Fetch Open-Meteo observation using owned plant coordinates and store in MySQL |
| `POST` | `/api/predict` | Firebase Bearer | Generate ML prediction scaled by owned plant capacity and save to `prediction_results` |
| `GET` | `/api/predictions` | Firebase Bearer | List stored predictions for owned plants |
| `GET` | `/api/faults` | Firebase Bearer | List persistent fault alerts for owned plant (`filter=all\|critical\|warning\|info`) |
| `POST` | `/api/faults/evaluate` | Firebase Bearer | Reconcile exact actuals, evaluate deviations, create alerts, trigger FCM for new alerts |
| `PATCH` | `/api/faults/<alert_id>` | Firebase Bearer | Update alert status if parent plant is owned |
| `GET` | `/api/analytics` | Firebase Bearer | Energy/power trends, MAE/RMSE/MAPE/accuracy, fault counts (`period`, `start_date`, `end_date`) |
| `GET` | `/api/analytics/export/csv` | Firebase Bearer | Authenticated CSV download for owned plant |
| `GET` | `/api/settings` | Firebase Bearer | Retrieve settings scoped strictly to `firebase_uid` |
| `PUT` | `/api/settings` | Firebase Bearer | Persist profile/thresholds/notification prefs strictly for `firebase_uid` |
| `GET` | `/api/notifications/status` | Firebase Bearer | Return `{ enabled, device_count }` for current UID |
| `POST` | `/api/notifications/token` | Firebase Bearer | Register/refresh FCM browser token for current UID |
| `DELETE` | `/api/notifications/token` | Firebase Bearer | Delete owned FCM token |
| `POST` | `/api/notifications/test` | Firebase Bearer | Send one test FCM notification to caller's registered devices |
| `GET`/`POST` | `/api/devices` | Firebase Bearer | List/register hardware devices for owned plants (returns one-time API key) |
| `GET`/`POST` | `/api/sources` | Firebase Bearer | List/register solar data sources for owned plants |
| `POST` | `/api/sources/<id>/activate` | Firebase Bearer | Activate single live source for owned plant |
| `POST` | `/api/sources/<id>/deactivate` | Firebase Bearer | Deactivate live source for owned plant |
| `POST` | `/api/ingest/solar` | Firebase Bearer | Canonical ingestion for owned plant |
| `POST` | `/api/ingest/csv` | Firebase Bearer | Historical CSV/Excel upload with column mapping & unit scales |
| `POST` | `/api/ingest/simulate` | Firebase Bearer | Controlled simulation ingestion (`is_simulated=True`) |
| `POST` | `/api/ingest/inverter` | Firebase Bearer | College inverter adapter contract ingestion |
| `POST` | `/api/ingest/esp32` | Device API-Key Hash | Hardware ingestion (`X-Device-Id` + `X-Device-Key`) |

---

## 6. Database Documentation
- **Engine:** MySQL 8 via Flask-SQLAlchemy / PyMySQL (credentials loaded from `.env`, redacted here).
- **Tables (10 total):** `plants` (with `owner_uid`, `latitude`, `longitude`), `solar_data_sources`, `solar_devices`, `solar_readings` (`DECIMAL(10,5)` power precision, nullable `energy_generated`), `solar_string_readings`, `weather_readings`, `prediction_results`, `fault_alerts`, `user_settings` (unique indexed `firebase_uid`), `fcm_device_tokens` (unique `token`, indexed `firebase_uid`).
- **Alembic Migration History (6 revisions):**
  1. `d83a272647aa` — Baseline 6-table schema
  2. `aef7f91e5ecf` — Phase 2 9-table flexible solar architecture
  3. `fae8df3066a7` — Increase solar power precision to `DECIMAL(10,5)`
  4. `e3d6054e6128` — Add nullable `latitude` and `longitude` to `plants`
  5. `f1a2b3c4d5e6` — Add `firebase_uid` to `user_settings`
  6. `a2b3c4d5e6f7` — Add nullable `owner_uid` to `plants`
  7. `b3c4d5e6f7a8` — Add `fcm_device_tokens` table *(head)*

---

## 7. Machine Learning Architecture
- **Active Artifact:** `ml/models/solar_power_model_v2.joblib` (`LinearRegression` + imputation pipeline, trained on 1 day of `PVDAQ-10` data `2023-01-01`).
- **Features (`ml/features.py`):** 11 standardized features (irradiance, ambient/panel temperature, cyclical time features, missing-feature indicators). AC/DC electrical outputs are excluded to prevent data leakage.
- **Target Normalization (`ml/train_model.py`):** Trains on `normalized_power = actual_power_kw / capacity_kw` and scales back at inference via `predicted_normalized * capacity_kw`.
- **Simple Example:** If a 10 kW plant has 800 W/m² irradiance and the model predicts normalized output `0.62`, SolSense outputs `0.62 × 10 = 6.2 kW`.
- **Data Safety (`ml/data_loader.py`):** Strict `is_simulated is False` filter excludes simulated, null, and missing simulation flags.

---

## 8. Fault Detection & 9. Weather Integration
- **Fault Detection (`fault_service.py`):** Threshold-based residual evaluator (distinct from ML prediction). Reconciles `PredictionResult` rows with exact `(plant_id, timestamp)` real valid `SolarReading` AC power. Deviations `≥ 15%` create `warning` alerts; `≥ 30%` create `critical` alerts. Prevents duplicate alerts and automatically dispatches FCM push via `send_fault_notification()` to `plant.owner_uid`'s registered tokens.
- **Weather (`weather_service.py`):** Fetches live Open-Meteo data using owned `plant.latitude`/`plant.longitude`, prevents duplicates, handles timeouts/missing values safely, and stores in `weather_readings`.

---

## 10. Authentication & Notifications
- Firebase Email/Password auth (`AuthContext.jsx` + `SignIn.jsx`); no Google Sign-In.
- Backend verifies Bearer ID tokens via `@require_firebase_auth`.
- FCM push notifications support explicit ON/OFF toggle in `SettingsProfile.jsx`, persistent status via `GET /api/notifications/status`, test push via `POST /api/notifications/test`, foreground toast + native notification in `AppLayout.jsx`, and background handling in `firebase-messaging-sw.js`.

---

## 11. End-to-End Data Flows
- **Login:** `SignIn.jsx` → `AuthContext.login()` → Firebase Auth → ID token → `ProtectedRoute` → `Dashboard.jsx`.
- **Ingestion:** Source file/payload → Adapter → Canonical validation → `ingest_solar_reading()` → `solar_readings`.
- **Weather Sync:** `WeatherMonitoring.jsx` → `POST /api/weather/sync` → Open-Meteo API → `weather_readings`.
- **Prediction → Fault → Push:** `POST /api/predict` → `prediction_results` → `POST /api/faults/evaluate` → reconcile actuals → create `FaultAlert` → `send_fault_notification()` → FCM → `AppLayout.jsx` (foreground) / `firebase-messaging-sw.js` (background).
- **Analytics & CSV:** `AnalyticsReports.jsx` → `GET /api/analytics` / `GET /api/analytics/export/csv` → `authFetch()` → `Blob` download.

---

## 12. Testing & Project Health
- **Backend (`pytest tests/ -q`):** `49 passed, 0 failed` (`16.51s`)
- **ML (`pytest ml/tests/ -q`):** `27 passed, 0 failed` (`6.78s`)
- **Frontend Build (`npm run build`):** Passed (`61 modules`, `524.15 kB` JS bundle)

---

## 13. Implementation Status Matrix

| Feature | Status | Evidence | Remaining Work |
|---|---|---|---|
| 9+1 table MySQL schema & Alembic | Fully implemented | `backend/app/models.py`, 7 migrations | Apply `flask db upgrade` on any new env |
| Firebase Auth & Multi-user Isolation | Fully implemented | `auth.py`, `AuthContext.jsx`, security tests | None |
| 4-Source Ingestion Contracts | Partially implemented | `adapters/`, `test_phase2.py` | Physical ESP32 & Inverter API testing |
| Open-Meteo Weather Sync | Fully implemented | `weather_service.py`, `test_phase_e.py` | None |
| ML Prediction Pipeline | Partially implemented | `ml/`, `test_phase_d.py` | Multi-day/seasonal dataset for retraining |
| Fault Detection & Auto-FCM | Fully implemented | `fault_service.py`, `notification_service.py` | Live browser push confirmation |
| Analytics & CSV/PDF Reports | Fully implemented | `analytics_service.py`, `AnalyticsReports.jsx` | Multi-day data for `energy_generated` & `MAE/RMSE` |

---

## 14–16. Research Readiness, Pending Tasks & Glossary
- **Pending:** Multi-day/seasonal dataset ingestion, ML model benchmarking (LinearRegression vs. Random Forest / Gradient Boosting), labeled fault evaluation (Precision/Recall/F1), physical ESP32/inverter validation, verified journal paper DOIs (`docs/PHASE_7_RESEARCH_DRAFT.md`).
- **Glossary:** *PV* (Photovoltaic), *kW* (instantaneous power), *kWh* (energy over time), *FCM* (Firebase Cloud Messaging), *VAPID* (Voluntary Application Server Identification key for Web Push), *UID* (Firebase User Identifier), *IDOR* (Insecure Direct Object Reference).
