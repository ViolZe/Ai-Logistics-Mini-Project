"""
heatmap.py
Generates a congestion heatmap from warehouse order history.
Returns a 2D grid of pick frequency derived from the warehouse layout.
"""

import pandas as pd

from warehouse.catalog import WAREHOUSE_LAYOUT
from data_registry import ensure_file, warehouse_orders_path


def generate_heatmap() -> dict:
    data_path = ensure_file(warehouse_orders_path(), "Warehouse orders dataset")
    df = pd.read_csv(data_path)

    # Count how often each item appears across all orders
    item_counts: dict[str, int] = {}
    for row in df["items"]:
        for item in row.strip().split("|"):
            item_counts[item] = item_counts.get(item, 0) + 1

    max_aisle = max(pos[0] for pos in WAREHOUSE_LAYOUT.values())
    max_shelf = max(pos[1] for pos in WAREHOUSE_LAYOUT.values())
    grid = [[0] * (max_shelf + 1) for _ in range(max_aisle + 1)]
    max_count = max(item_counts.values()) if item_counts else 1

    heatmap_data = []
    for item, (aisle, shelf) in WAREHOUSE_LAYOUT.items():
        count = item_counts.get(item, 0)
        intensity = round(count / max_count, 4)  # normalized 0-1
        grid[aisle][shelf] = intensity
        heatmap_data.append(
            {
                "item": item,
                "aisle": aisle,
                "shelf": shelf,
                "pick_count": count,
                "intensity": intensity,
            }
        )

    # Sort by congestion
    heatmap_data.sort(key=lambda x: x["pick_count"], reverse=True)

    return {
        "grid": grid,
        "items": heatmap_data,
        "total_picks": sum(item_counts.values()),
        "grid_size": {"aisles": max_aisle + 1, "shelves": max_shelf + 1},
    }
