"""
heatmap.py
Generates a congestion heatmap from warehouse order history.
Returns a 2D grid (6 aisles × 5 shelves) of pick frequency.
"""

import pandas as pd
import os
from warehouse.path_optimizer import WAREHOUSE_LAYOUT

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "warehouse_orders.csv")


def generate_heatmap() -> dict:
    df = pd.read_csv(DATA_PATH)

    # Count how often each item appears across all orders
    item_counts: dict[str, int] = {}
    for row in df["items"]:
        for item in row.strip().split("|"):
            item_counts[item] = item_counts.get(item, 0) + 1

    # Build 6x5 grid
    grid = [[0] * 5 for _ in range(6)]
    max_count = max(item_counts.values()) if item_counts else 1

    heatmap_data = []
    for item, (aisle, shelf) in WAREHOUSE_LAYOUT.items():
        count = item_counts.get(item, 0)
        intensity = round(count / max_count, 4)  # normalized 0–1
        grid[aisle][shelf] = intensity
        heatmap_data.append({
            "item": item,
            "aisle": aisle,
            "shelf": shelf,
            "pick_count": count,
            "intensity": intensity,
        })

    # Sort by congestion
    heatmap_data.sort(key=lambda x: x["pick_count"], reverse=True)

    return {
        "grid": grid,           # 6x5 2D array of intensities
        "items": heatmap_data,  # per-item detail
        "total_picks": sum(item_counts.values()),
        "grid_size": {"aisles": 6, "shelves": 5},
    }
