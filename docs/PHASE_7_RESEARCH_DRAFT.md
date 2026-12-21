# SolSense — Phase 7: Research Novelty & Journal Paper Draft

> **Status:** Working research draft. **Not yet publication-ready** — multi-day, multi-plant, and seasonal empirical validation and verified bibliographic DOIs are still required prior to submission. No production code or model artifacts were modified in this phase.

---

## 1. Critical Novelty Analysis

| Feature | Classification | Assessment |
|---|---|---|
| Weather-aware PV power prediction (irradiance, temp, time) | **Standard** | Widely studied in PV forecasting literature. |
| Combining prediction residuals with threshold fault alerts | **Standard / Incremental** | Well-known approach; novelty depends on rigorous validation against labeled faults. |
| **Strict provenance & simulation separation across 4 heterogeneous sources** (`csv_historical`, `python_simulation`, `esp32_sensor`, `college_inverter`) | **Distinctive Engineering Contribution** | Prevents synthetic/demo records and missing-value imputations (`NULL` vs `0.0`) from contaminating ML training, fault alerts, and analytics metrics. |
| **Capacity-normalized, source-independent canonical pipeline** | **Defensible Applied Contribution** | Enables cross-plant transfer and fair evaluation without binding ML features to vendor-specific schemas. |
| Multi-user Firebase UID isolation & plant CRUD | **Standard Software Engineering** | Important for production safety and reproducibility, but **not** a standalone ML research novelty. |

**Recommended Defensible Research Contribution:**
*A provenance-aware, source-independent canonical data and ML pipeline for small-to-medium PV monitoring that enforces strict separation between real, historical, warning-flagged, and simulated telemetry during power prediction, residual-based fault detection, and performance reporting.*

---

## 2. Research Paper Draft

### Title
**SolSense: A Provenance-Aware, Weather-Correlated Framework for Solar Power Prediction and Residual-Based Fault Detection**

### Abstract *(Unverified multi-day metrics marked pending)*
Reliable monitoring of distributed photovoltaic (PV) systems is hindered by heterogeneous sensor schemas, missing energy measurements, and accidental contamination of real performance metrics with simulated or unverified data. This paper presents **SolSense**, a modular full-stack monitoring framework unifying four ingestion pathways—historical CSV/Excel datasets, controlled Python simulation, ESP32 sensor nodes, and utility inverter APIs—into a single canonical schema with strict `is_simulated` provenance enforcement and `NULL`-versus-zero precision. Power generation is modeled using capacity-normalized output (`P_ac / C_plant`) from weather and temporal features while excluding electrical outputs to prevent data leakage. Residual deviations between predicted and exact-timestamp-matched actual AC power trigger severity-tiered fault alerts (`15%` warning, `30%` critical) with duplicate suppression. Software verification demonstrates 46 passing backend integration/security tests, 27 passing ML pipeline tests, and a clean frontend production build. *Multi-day, multi-plant, and seasonal empirical metrics (MAE, RMSE, MAPE, R², and fault F1-score) remain **[PENDING EXPANDED DATASET]**.*

### Keywords
Photovoltaic Monitoring; Solar Power Prediction; Residual-Based Fault Detection; Data Provenance; Canonical Schema; Open-Meteo; Machine Learning Pipeline.

### 1. Introduction
Distributed PV installations increasingly integrate heterogeneous data feeds (historical exports, IoT microcontrollers, vendor inverters, and simulation sandboxes). Without strict provenance tracking, synthetic readings and zero-imputed missing values distort model training, inflate apparent accuracy, and generate spurious fault alerts. SolSense addresses this reliability gap by combining canonical normalization, strict simulation exclusion, capacity-normalized regression, and residual-based fault alerting inside a multi-user web platform.

### 2. Related Work *(Placeholder — Verify exact DOIs/authors via Google Scholar / IEEE Xplore before submission)*
- **[Ref. Pending — PVDAQ / NREL]:** Public long-term PV performance monitoring datasets (NREL PVDAQ) providing minute-resolution AC/DC electrical and irradiance telemetry.
- **[Ref. Pending — ML PV Forecasting]:** Supervised regression models (Linear Regression, Random Forest, Gradient Boosting) using plane-of-array irradiance, module/ambient temperature, and cyclical time features under chronological train/test splits.
- **[Ref. Pending — Residual PV Fault Detection]:** Model-based fault detection comparing expected vs. measured AC power to flag shading, inverter trips, and soiling anomalies.

### 3. Research Gap
1. Many prototype solar dashboards mix demo/simulated readings with real telemetry without explicit provenance enforcement.
2. Missing energy/irradiance fields are frequently coerced to `0.0`, introducing silent bias into analytics and training pipelines.
3. Tight coupling to single-vendor CSV schemas limits reproducibility across plants and sensor types.

### 4. Proposed Methodology
1. **Ingestion & Normalization:** Four adapters (`csv_historical`, `python_simulation`, `esp32_sensor`, `college_inverter`) map raw inputs into a single canonical schema preserving `NULL` vs. measured `0.0` and `DECIMAL(10,5)` power precision.
2. **Data Provenance Filtering:** Real ML training (`ml/data_loader.py`) enforces `is_simulated is False` (rejecting `True`, `None`, and missing flags). Real analytics and fault evaluation exclude simulated and `warning`-flagged readings.
3. **Feature Engineering (`ml/features.py`):** 11 standardized features derived from irradiance, ambient/panel temperature, and cyclical time. AC/DC electrical outputs are excluded as inputs to prevent target leakage.
4. **Target Normalization & Chronological Splitting (`ml/train_model.py`):** Trains on `normalized_power = actual_power_kw / capacity_kw` using chronological per-plant splitting (never random shuffling). Predictions scale back via `predicted_power_kw = predicted_normalized * capacity_kw`.
5. **Reconciliation & Fault Detection (`fault_service.py`):** Exact `(plant_id, timestamp)` matching links predictions to real valid AC readings. Deviations `>= 15%` trigger `warning` alerts; `>= 30%` trigger `critical` alerts with duplicate prevention.

### 5. System Architecture
`[CSV/Excel | Simulation | ESP32 | Inverter]` → `Source Adapters` → `Canonical Schema & Validation` → `MySQL (9-table, Alembic)` → `ML Inference (POST /api/predict)` → `Exact-Timestamp Reconciliation & Fault Engine` → `Analytics & CSV/PDF Reports` → `React/Vite PWA (Firebase Auth + UID Isolation)`.

### 6. Experimental Setup *(Current Baseline)*
- **Available Real Dataset:** NREL PVDAQ System 10 (`system_10__date_2023_01_01.csv`), `1.12 kW` capacity, `1,440` one-minute readings (`2023-01-01`).
- **Active Production Baseline:** `ml/models/solar_power_model_v2.joblib` (LinearRegression + imputation pipeline, 11 canonical features).
- **Weather Source:** Open-Meteo API stored in `weather_readings` keyed by owned plant coordinates.

### 7. Results and Discussion *(Verified Results Only)*
- **Automated Software Verification:**
  - Backend integration, analytics, fault, weather, and multi-user security suite: **46 passed, 0 failed**.
  - ML feature, training-pipeline, and inference consistency suite: **27 passed, 0 failed**.
  - Frontend production build (`vite build`): **Passed** (`57 modules`, `461.64 kB` JS bundle).
- **Empirical Forecasting & Fault Metrics:** **[PENDING]** — `energy_generated` is `NULL` on the imported 1-day `PVDAQ-10` file, and multi-day/seasonal labeled datasets are not yet ingested. No fabricated MAE, RMSE, MAPE, R², or F1 scores are reported.

### 8. Limitations
1. One day of `PVDAQ-10` data (`2023-01-01`) cannot establish multi-day, multi-plant, or seasonal generalization.
2. No physical ESP32 node or college inverter API has been connected yet.
3. No labeled ground-truth fault dataset exists yet to measure precision/recall/F1 of the 15%/30% thresholds.

### 9. Conclusion and Future Work
SolSense establishes a verified, provenance-aware, multi-user architecture for weather-correlated solar monitoring, prediction, and fault alerting. Future work includes ingesting multi-season, multi-plant PVDAQ/public datasets, benchmarking LinearRegression against Random Forest and Gradient Boosting under strict chronological and unseen-plant splits, connecting physical ESP32/inverter hardware, and evaluating fault thresholds against labeled anomaly logs.

---

## 3. Implementation & Experiment Gap Checklist
- [x] Canonical 4-source ingestion pipeline with `is_simulated` tracking and `NULL` vs `0.0` precision.
- [x] Leak-free 11-feature schema, normalized power target, chronological splitting, and `POST /api/predict`.
- [x] Exact-timestamp reconciliation, 15%/30% fault alerts, and duplicate prevention.
- [x] Firebase Email/Password auth and per-UID multi-plant isolation (`46` backend + `27` ML tests passing).
- [ ] Ingest multi-day / multi-season genuine solar + weather datasets (e.g., 30–365 days across 2+ PVDAQ systems).
- [ ] Benchmark baseline LinearRegression vs. Random Forest / Gradient Boosting with MAE, RMSE, MAPE, and R² tables.
- [ ] Collect labeled fault events to report precision, recall, and F1-score for fault thresholds.
- [ ] Validate live ESP32 hardware and/or authorized college inverter readings.
- [ ] Retrieve and verify exact IEEE/Elsevier/NREL citations and DOIs before submission.
