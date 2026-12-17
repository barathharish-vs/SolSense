# SolSense — ML Phase C Report: Prediction Engine

## 1. Files Inspected
- `ml/features.py` (`STANDARD_FEATURE_NAMES`, `extract_feature_vector`, `FeatureValidationError`)
- `ml/data_loader.py` (`filter_real_records`, canonical loaders)
- `ml/train_model.py` (`train_and_save`, `DAYLIGHT_IRRADIANCE_THRESHOLD = 20.0`)
- `ml/models/solar_power_model_v2.joblib` (`LinearRegression`, `v2.0`, `['imputer', 'model']`)
- `ml/tests/test_features.py`, `ml/tests/test_train_pipeline.py`

## 2. Files Created
- `ml/predict.py` — Prediction engine (`load_model_artifact`, `predict_solar_power`, `ModelLoadError`, `PredictionInputError`)
- `ml/tests/test_predict.py` — Automated unit tests for prediction, scaling, missing optional sensors, validation, artifact errors, and consistency
- `ml/PHASE_C_REPORT.md` — This report

## 3. Prediction Engine Architecture
1. **Cached Model Loading (`load_model_artifact`):** Loads `ml/models/solar_power_model_v2.joblib` once per path into `_MODEL_CACHE`, verifies artifact keys (`model`, `feature_names`), and checks exact parity with `STANDARD_FEATURE_NAMES`.
2. **Input Validation & Feature Extraction (`predict_solar_power`):** Requires `plant_id`, `timestamp`, `capacity_kw > 0`, and `solar_irradiance`; allows missing optional `panel_temperature` and `ambient_temperature` (`None` → `np.nan` for the pipeline's `SimpleImputer`).
3. **Capacity Scaling:** Computes `predicted_power_kw = predicted_normalized_power * capacity_kw` without silently clamping outputs. Flags physically unusual outputs (`< 0` or `> 1.2` normalized) via `status = "warning_unusual_prediction"`.

## 4. Input & Output Format
- **Input:**
  ```json
  {
    "plant_id": "PVDAQ-10",
    "timestamp": "2023-01-01T12:00:00",
    "capacity_kw": 1.12,
    "solar_irradiance": 820.0,
    "panel_temperature": 25.0,
    "ambient_temperature": 4.0
  }
  ```
- **Output:**
  ```json
  {
    "plant_id": "PVDAQ-10",
    "timestamp": "2023-01-01T12:00:00",
    "model_version": "v2.0",
    "capacity_kw": 1.12,
    "predicted_normalized_power": 0.72,
    "predicted_power_kw": 0.8064,
    "status": "ok"
  }
  ```

## 5. Additional Training Data Requirements & Known Limitations
- The current model (`v2.0`) was trained on **1 single winter day** (`system_10__date_2023_01_01.csv`, `1,440` rows). It **cannot** generalize across seasons, cloudy/rainy weather, or multiple plant topologies.
- For production generalization, future training should combine **multi-day, multi-season, multi-plant** canonical datasets (such as additional NREL PVDAQ days/systems with `poa_irradiance`, `ambient_temp`, `module_temp`, and `ac_power` in W/kW).
