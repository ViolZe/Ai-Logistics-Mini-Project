"""
Shared paths and file helpers for datasets and saved model artifacts.
"""

from __future__ import annotations

import csv
import json
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

WAREHOUSE_ORDERS_PREFERRED = os.path.join(DATA_DIR, "warehouse_orders_v2.csv")
WAREHOUSE_ORDERS_FALLBACK = os.path.join(DATA_DIR, "warehouse_orders.csv")
DELIVERY_DATA_PATH = os.path.join(DATA_DIR, "delivery_data.csv")

SEQUENCE_MODEL_PATH = os.path.join(DATA_DIR, "sequence_model.pkl")
SEQUENCE_MLB_PATH = os.path.join(DATA_DIR, "sequence_mlb.pkl")
ETA_MODEL_PATH = os.path.join(DATA_DIR, "eta_model.pkl")
ETA_SCALER_PATH = os.path.join(DATA_DIR, "eta_scaler.pkl")
DELIVERY_LAST_OPTIMIZE_PATH = os.path.join(DATA_DIR, "delivery_last_optimize.json")


def warehouse_orders_path() -> str:
    return WAREHOUSE_ORDERS_PREFERRED if os.path.exists(WAREHOUSE_ORDERS_PREFERRED) else WAREHOUSE_ORDERS_FALLBACK


def ensure_file(path: str, label: str) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(f"{label} not found at {path}")
    return path


def count_csv_rows(path: str) -> int:
    ensure_file(path, "CSV file")
    with open(path, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        try:
            next(reader)
        except StopIteration:
            return 0
        return sum(1 for _ in reader)


def save_json(path: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)


def load_json(path: str) -> dict:
    ensure_file(path, "JSON file")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
