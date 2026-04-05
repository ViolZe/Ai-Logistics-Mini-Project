"""
Metadata helpers for datasets, models, and project-wide summary information.
"""

from __future__ import annotations

import os

from data_registry import (
    DELIVERY_DATA_PATH,
    ETA_MODEL_PATH,
    ETA_SCALER_PATH,
    SEQUENCE_MLB_PATH,
    SEQUENCE_MODEL_PATH,
    count_csv_rows,
    warehouse_orders_path,
)
from warehouse.catalog import GRID_AISLES, GRID_SHELVES, PRODUCTS

WAREHOUSE_RANDOM_SEED = 42
DELIVERY_RANDOM_SEED = 42


def _file_summary(path: str) -> dict:
    return {
        "path": path,
        "exists": os.path.exists(path),
        "size_bytes": os.path.getsize(path) if os.path.exists(path) else None,
    }


def dataset_summary() -> dict:
    warehouse_path = warehouse_orders_path()
    return {
        "warehouse": {
            "path": warehouse_path,
            "rows": count_csv_rows(warehouse_path),
            "catalog_size": len(PRODUCTS),
            "grid_size": {"aisles": GRID_AISLES, "shelves": GRID_SHELVES},
            "random_seed": WAREHOUSE_RANDOM_SEED,
        },
        "delivery": {
            "path": DELIVERY_DATA_PATH,
            "rows": count_csv_rows(DELIVERY_DATA_PATH),
            "random_seed": DELIVERY_RANDOM_SEED,
        },
    }


def model_summary() -> dict:
    return {
        "warehouse_sequence_model": _file_summary(SEQUENCE_MODEL_PATH),
        "warehouse_sequence_encoder": _file_summary(SEQUENCE_MLB_PATH),
        "delivery_eta_model": _file_summary(ETA_MODEL_PATH),
        "delivery_eta_scaler": _file_summary(ETA_SCALER_PATH),
    }


def app_summary() -> dict:
    return {
        "datasets": dataset_summary(),
        "models": model_summary(),
        "warehouse_catalog_size": len(PRODUCTS),
        "warehouse_catalog_items": PRODUCTS,
        "warehouse_grid": {"aisles": GRID_AISLES, "shelves": GRID_SHELVES},
    }
