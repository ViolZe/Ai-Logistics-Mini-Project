"""
Shared data file path helpers.
"""

from __future__ import annotations

import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def warehouse_orders_path() -> str:
    preferred = os.path.join(DATA_DIR, "warehouse_orders_v2.csv")
    fallback = os.path.join(DATA_DIR, "warehouse_orders.csv")
    return preferred if os.path.exists(preferred) else fallback

