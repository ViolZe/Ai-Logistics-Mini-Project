"""
time_predictor.py
XGBoost Regressor: predicts delivery duration (minutes).

Features (6):
  distance_km, hour_of_day, traffic_level,
  delivery_attempt_no, road_closure, zone_intercept

Engineered feature added at fit/predict time:
  congestion_nonlinear = distance_km² × traffic_level
  (captures the non-linear interaction baked into the data generator)

Train/test split: TEMPORAL — first 400 rows train, last 100 rows test.
This mirrors real deployment (model trained on past data, tested on future)
and yields a more realistic R² (typically 0.82–0.88 vs 0.96 on random split).

Metrics reported: R², RMSE (min), MAE (min).
"""

import pandas as pd
import numpy as np
import os
import pickle

from xgboost import XGBRegressor
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.preprocessing import StandardScaler

DATA_PATH   = os.path.join(os.path.dirname(__file__), "..", "data", "delivery_data.csv")
MODEL_PATH  = os.path.join(os.path.dirname(__file__), "..", "data", "eta_model.pkl")
SCALER_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "eta_scaler.pkl")

# Core dataset columns used as model inputs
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
    """Add congestion_nonlinear = distance² × traffic_level in-place."""
    df = df.copy()
    df["congestion_nonlinear"] = df["distance_km"] ** 2 * df["traffic_level"]
    return df


def train_model() -> dict:
    df = pd.read_csv(DATA_PATH)

    # ── Gracefully handle old CSV without the new columns ─────────────────────
    for col, default in [
        ("delivery_attempt_no", 1),
        ("road_closure",        0),
        ("zone_intercept",      0.0),
    ]:
        if col not in df.columns:
            df[col] = default

    df = _add_engineered_features(df)
    all_features = BASE_FEATURES + ["congestion_nonlinear"]

    X = df[all_features]
    y = df[TARGET]

    # ── Temporal split: first 400 rows train, last 100 test ──────────────────
    # Mirrors real-world deployment (model never sees future orders at train time)
    split_idx = 400
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s  = scaler.transform(X_test)

    model = XGBRegressor(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=5,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_alpha=0.1,       # L1: discourages over-fitting the engineered feature
        reg_lambda=1.0,      # L2
        random_state=42,
        verbosity=0,
    )
    model.fit(X_train_s, y_train)

    preds = model.predict(X_test_s)
    rmse  = float(np.sqrt(mean_squared_error(y_test, preds)))
    mae   = float(mean_absolute_error(y_test, preds))
    r2    = float(r2_score(y_test, preds))

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    with open(SCALER_PATH, "wb") as f:
        pickle.dump(scaler, f)

    return {
        "r2_score":        round(r2,   4),
        "rmse_minutes":    round(rmse, 3),
        "mae_minutes":     round(mae,  3),
        "train_samples":   len(X_train),
        "test_samples":    len(X_test),
        "split_strategy":  "temporal (first 400 / last 100)",
        "features_used":   all_features,
    }


def predict_eta(
    distance_km: float,
    hour_of_day: int,
    traffic_level: int,
    delivery_attempt_no: int = 1,
    road_closure: int = 0,
    zone_intercept: float = 0.0,
) -> dict:
    """Predict delivery duration for a single delivery point.

    New parameters are optional with sensible defaults so existing callers
    (frontend, tests) continue to work without changes.
    """
    if not os.path.exists(MODEL_PATH):
        train_stats = train_model()
    else:
        train_stats = None

    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)
    with open(SCALER_PATH, "rb") as f:
        scaler = pickle.load(f)

    congestion_nl = distance_km ** 2 * traffic_level
    row = np.array([[
        distance_km, hour_of_day, traffic_level,
        delivery_attempt_no, road_closure, zone_intercept,
        congestion_nl,
    ]])
    X_s  = scaler.transform(row)
    pred = float(model.predict(X_s)[0])

    result = {
        "distance_km":               distance_km,
        "hour_of_day":               hour_of_day,
        "traffic_level":             traffic_level,
        "delivery_attempt_no":       delivery_attempt_no,
        "road_closure":              road_closure,
        "zone_intercept":            zone_intercept,
        "predicted_duration_min":    round(pred, 2),
    }
    if train_stats:
        result["model_metrics"] = train_stats
    return result


def predict_eta_batch(deliveries: list[dict]) -> list[dict]:
    """Predict ETA for a list of deliveries.

    Each dict may optionally include delivery_attempt_no, road_closure,
    zone_intercept; missing keys default to 1, 0, 0.0 respectively.
    """
    if not os.path.exists(MODEL_PATH):
        train_model()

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
            d.get("road_closure",        0),
            d.get("zone_intercept",      0.0),
            dist ** 2 * traf,           # congestion_nonlinear
        ])

    X_s   = scaler.transform(np.array(rows))
    preds = model.predict(X_s)

    results = []
    for d, pred in zip(deliveries, preds):
        results.append({**d, "predicted_duration_min": round(float(pred), 2)})
    return results
