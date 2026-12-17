# SolSense — ML Phase D Report: Flask + MySQL Prediction Integration

## 1. Files Created & Modified
- **Created:**
  - `backend/app/services/prediction_service.py` — Connects Flask/MySQL (`Plant`, `PredictionResult`) to `ml/predict.py` (`predict_solar_power`), computes `deviation_percent` when `actual_solar_power` is provided, and handles DB transactions/rollback.
  - `backend/app/routes/predictions.py` — Implements `POST /api/predict` and `GET /api/predictions`.
  - `backend/tests/test_phase_d.py` — 6 automated tests covering persistence, capacity scaling, 404/400/503 errors, and DB rollback.
  - `backend/PHASE_D_REPORT.md` — This report.
- **Modified:**
  - `backend/app/routes/__init__.py` — Exported `predictions_bp`.
  - `backend/app/__init__.py` — Registered `predictions_bp` under `/api`.

## 2. API Examples
- **Generate & Store Prediction (`POST /api/predict`):**
  ```json
  {
    "plant_id": "PVDAQ-10",
    "timestamp": "2023-01-01T12:00:00",
    "solar_irradiance": 820.0,
    "panel_temperature": 25.0,
    "ambient_temperature": 4.0,
    "actual_solar_power": 0.80
  }
  ```
- **Retrieve Predictions (`GET /api/predictions?plant_id=PVDAQ-10&limit=50`):** Returns stored `prediction_results` ordered by `timestamp DESC`.

## 3. Verification
- Backend tests (`pytest tests/ -v` in `backend/`) and ML tests (`pytest ml/tests/ -v`) executed and passed.
- **Pending:** Multi-day/multi-season retraining for `solar_power_model_v2.joblib` and automated fault detection integration.
