"""
time_predictor.py
XGBoost Regressor: predicts delivery duration (minutes).

Features (6):
  distance_km, hour_of_day, traffic_level,
  delivery_attempt_no, road_closure, zone_intercept

Engineered feature added at fit/predict time:
  congestion_nonlinear = distance_km^2 * traffic_level

Train/test split: TEMPORAL - first 80% rows train, last 20% rows test.
This mirrors real deployment and scales with larger regenerated datasets.

Metrics reported: R^2, RMSE (min), MAE (min).
"""

import os
import pickle

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
from data_registry import DELIVERY_DATA_PATH, ETA_MODEL_PATH, ETA_SCALER_PATH, ensure_file

DATA_PATH = DELIVERY_DATA_PATH
MODEL_PATH = ETA_MODEL_PATH
SCALER_PATH = ETA_SCALER_PATH

BASE_FEATURES = [
    "distance_km",
    "hour_of_day",
    "traffic_level",
    "delivery_attempt_no",
    "road_closure",
    "zone_intercept",
]
TARGET = "actual_duration_min"


def _add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["congestion_nonlinear"] = df["distance_km"] ** 2 * df["traffic_level"]
    return df


def train_model() -> dict:
    df = pd.read_csv(ensure_file(DATA_PATH, "Delivery dataset"))

    for col, default in [
        ("delivery_attempt_no", 1),
        ("road_closure", 0),
        ("zone_intercept", 0.0),
    ]:
        if col not in df.columns:
            df[col] = default

    df = _add_engineered_features(df)
    all_features = BASE_FEATURES + ["congestion_nonlinear"]

    x = df[all_features]
    y = df[TARGET]

    split_idx = max(100, int(len(df) * 0.8))
    x_train, x_test = x.iloc[:split_idx], x.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    scaler = StandardScaler()
    x_train_s = scaler.fit_transform(x_train)
    x_test_s = scaler.transform(x_test)

    model = XGBRegressor(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=5,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=42,
        verbosity=0,
    )
    model.fit(x_train_s, y_train)

    preds = model.predict(x_test_s)
    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    mae = float(mean_absolute_error(y_test, preds))
    r2 = float(r2_score(y_test, preds))

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    with open(SCALER_PATH, "wb") as f:
        pickle.dump(scaler, f)

    return {
        "r2_score": round(r2, 4),
        "rmse_minutes": round(rmse, 3),
        "mae_minutes": round(mae, 3),
        "train_samples": len(x_train),
        "test_samples": len(x_test),
        "split_strategy": f"temporal (first {len(x_train)} / last {len(x_test)})",
        "features_used": all_features,
    }


def predict_eta(
    distance_km: float,
    hour_of_day: int,
    traffic_level: int,
    delivery_attempt_no: int = 1,
    road_closure: int = 0,
    zone_intercept: float = 0.0,
) -> dict:
    if not os.path.exists(MODEL_PATH):
        train_stats = train_model()
    else:
        train_stats = None
    ensure_file(MODEL_PATH, "ETA model artifact")
    ensure_file(SCALER_PATH, "ETA scaler artifact")

    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)
    with open(SCALER_PATH, "rb") as f:
        scaler = pickle.load(f)

    congestion_nl = distance_km ** 2 * traffic_level
    row = np.array([[
        distance_km,
        hour_of_day,
        traffic_level,
        delivery_attempt_no,
        road_closure,
        zone_intercept,
        congestion_nl,
    ]])
    x_s = scaler.transform(row)
    pred = float(model.predict(x_s)[0])

    result = {
        "distance_km": distance_km,
        "hour_of_day": hour_of_day,
        "traffic_level": traffic_level,
        "delivery_attempt_no": delivery_attempt_no,
        "road_closure": road_closure,
        "zone_intercept": zone_intercept,
        "predicted_duration_min": round(pred, 2),
    }
    if train_stats:
        result["model_metrics"] = train_stats
    return result


def predict_eta_batch(deliveries: list[dict]) -> list[dict]:
    if not os.path.exists(MODEL_PATH):
        train_model()
    ensure_file(MODEL_PATH, "ETA model artifact")
    ensure_file(SCALER_PATH, "ETA scaler artifact")

    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)
    with open(SCALER_PATH, "rb") as f:
        scaler = pickle.load(f)

    rows = []
    for d in deliveries:
        dist = d["distance_km"]
        traf = d["traffic_level"]
        rows.append([
            dist,
            d["hour_of_day"],
            traf,
            d.get("delivery_attempt_no", 1),
            d.get("road_closure", 0),
            d.get("zone_intercept", 0.0),
            dist ** 2 * traf,
        ])

    x_s = scaler.transform(np.array(rows))
    preds = model.predict(x_s)

    results = []
    for d, pred in zip(deliveries, preds):
        results.append({**d, "predicted_duration_min": round(float(pred), 2)})
    return results
