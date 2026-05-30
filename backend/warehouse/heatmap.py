"""
heatmap.py
Generates a congestion heatmap from warehouse order history.

Enhancements over v1:
  - Time-aware edge cost weighting (morning/midday/evening multipliers)
  - Returns `congestion_edges` list: [{edge:[u,v], score:float}] for
    the /api/warehouse/heatmap response, enabling the frontend to
    render a color-coded aisle-corridor overlay (green → amber → red).
"""

from __future__ import annotations

import pandas as pd

from warehouse.catalog import WAREHOUSE_LAYOUT
from data_registry import ensure_file, warehouse_orders_path


# ---------------------------------------------------------------------------
# Time-of-day congestion multipliers
# hour -> bucket -> multiplier applied to pick counts
# ---------------------------------------------------------------------------
def _time_bucket(hour: int) -> str:
    if 6 <= hour < 10:
        return "morning"
    if 10 <= hour < 14:
        return "midday"
    return "evening"


TIME_MULTIPLIERS: dict[str, float] = {
    "morning": 1.35,   # busiest inbound shift
    "midday": 1.0,
    "evening": 0.75,   # lighter late-shift traffic
}


# ---------------------------------------------------------------------------
# Congestion edge helpers
# ---------------------------------------------------------------------------

def _build_congestion_edges(
    item_counts: dict[str, float],
    max_count: float,
) -> list[dict]:
    """
    Derive an edge congestion score for every pair of adjacent shelves that
    share an aisle (same row, consecutive shelf index).

    Score is the mean normalised pick-count of the two endpoints, representing
    how busy the corridor segment between them is.
    """
    edges: list[dict] = []
    seen: set[frozenset] = set()

    for item_a, (aisle_a, shelf_a) in WAREHOUSE_LAYOUT.items():
        for item_b, (aisle_b, shelf_b) in WAREHOUSE_LAYOUT.items():
            if item_a == item_b:
                continue
            # Adjacent shelves in the same aisle
            if aisle_a == aisle_b and abs(shelf_a - shelf_b) == 1:
                key = frozenset([item_a, item_b])
                if key in seen:
                    continue
                seen.add(key)
                score_a = item_counts.get(item_a, 0.0) / max_count
                score_b = item_counts.get(item_b, 0.0) / max_count
                score = round((score_a + score_b) / 2, 4)
                edges.append({
                    "edge": [
                        [aisle_a, shelf_a],
                        [aisle_b, shelf_b],
                    ],
                    "score": score,
                })

    # Sort highest congestion first
    edges.sort(key=lambda e: e["score"], reverse=True)
    return edges


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_heatmap() -> dict:
    data_path = ensure_file(warehouse_orders_path(), "Warehouse orders dataset")
    df = pd.read_csv(data_path)

    # Parse timestamps if present
    has_timestamp = "timestamp" in df.columns
    if has_timestamp:
        df["_hour"] = pd.to_datetime(df["timestamp"], errors="coerce").dt.hour.fillna(11).astype(int)
    else:
        df["_hour"] = 11  # default to midday

    # Count picks per item with time-of-day multipliers
    item_counts: dict[str, float] = {}
    for _, row in df.iterrows():
        multiplier = TIME_MULTIPLIERS.get(_time_bucket(int(row["_hour"])), 1.0)
        for item in str(row["items"]).strip().split("|"):
            item_counts[item] = item_counts.get(item, 0.0) + multiplier

    max_aisle = max(pos[0] for pos in WAREHOUSE_LAYOUT.values())
    max_shelf = max(pos[1] for pos in WAREHOUSE_LAYOUT.values())
    grid = [[0.0] * (max_shelf + 1) for _ in range(max_aisle + 1)]
    max_count = max(item_counts.values()) if item_counts else 1.0

    heatmap_data = []
    for item, (aisle, shelf) in WAREHOUSE_LAYOUT.items():
        count = item_counts.get(item, 0.0)
        intensity = round(count / max_count, 4)
        grid[aisle][shelf] = intensity
        heatmap_data.append({
            "item": item,
            "aisle": aisle,
            "shelf": shelf,
            "pick_count": round(count, 2),
            "intensity": intensity,
        })

    heatmap_data.sort(key=lambda x: x["pick_count"], reverse=True)

    congestion_edges = _build_congestion_edges(item_counts, max_count)

    return {
        "grid": grid,
        "items": heatmap_data,
        "total_picks": round(sum(item_counts.values())),
        "grid_size": {"aisles": max_aisle + 1, "shelves": max_shelf + 1},
        "congestion_edges": congestion_edges,
    }
