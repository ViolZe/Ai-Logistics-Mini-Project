"""
path_optimizer.py
Models a grid warehouse and solves the picking path using
a Nearest Neighbor heuristic (greedy TSP approximation).
"""

import math
import random

# --- Warehouse grid definition ---
# 30 items mapped to (aisle, shelf) positions on a 6x5 grid
WAREHOUSE_LAYOUT: dict[str, tuple[int, int]] = {
    "Engine Oil":            (0, 0),
    "Oil Filter":            (0, 1),
    "Air Filter":            (0, 2),
    "Spark Plug":            (0, 3),
    "Brake Pad":             (0, 4),
    "Wiper Blade":           (1, 0),
    "Coolant":               (1, 1),
    "Transmission Fluid":    (1, 2),
    "Battery":               (1, 3),
    "Headlight Bulb":        (1, 4),
    "Tail Light":            (2, 0),
    "Fuel Filter":           (2, 1),
    "Timing Belt":           (2, 2),
    "Alternator":            (2, 3),
    "Starter Motor":         (2, 4),
    "Radiator":              (3, 0),
    "Thermostat":            (3, 1),
    "Water Pump":            (3, 2),
    "Power Steering Fluid":  (3, 3),
    "Clutch Plate":          (3, 4),
    "Shock Absorber":        (4, 0),
    "CV Joint":              (4, 1),
    "Tie Rod":               (4, 2),
    "Ball Joint":            (4, 3),
    "Brake Disc":            (4, 4),
    "Exhaust Pipe":          (5, 0),
    "Oxygen Sensor":         (5, 1),
    "MAF Sensor":            (5, 2),
    "Cabin Filter":          (5, 3),
    "TPMS Sensor":           (5, 4),
}

DEPOT = (0, -1)  # entry/exit point


def _manhattan(a: tuple[int, int], b: tuple[int, int]) -> float:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def nearest_neighbor_path(items: list[str]) -> dict:
    """
    Computes optimized picking path using Nearest Neighbor heuristic.
    Returns ordered item list, path coordinates, and total distance.
    """
    # Filter items that exist in the warehouse
    valid_items = [item for item in items if item in WAREHOUSE_LAYOUT]
    unknown_items = [item for item in items if item not in WAREHOUSE_LAYOUT]

    if not valid_items:
        return {"error": "None of the requested items found in warehouse layout"}

    locations = {item: WAREHOUSE_LAYOUT[item] for item in valid_items}
    unvisited = set(valid_items)
    path_items = []
    path_coords = [{"item": "DEPOT", "aisle": DEPOT[0], "shelf": DEPOT[1]}]

    current_pos = DEPOT
    total_distance = 0.0

    while unvisited:
        # Pick nearest unvisited item
        nearest = min(unvisited, key=lambda item: _manhattan(current_pos, locations[item]))
        dist = _manhattan(current_pos, locations[nearest])
        total_distance += dist
        current_pos = locations[nearest]
        path_items.append(nearest)
        path_coords.append({
            "item": nearest,
            "aisle": current_pos[0],
            "shelf": current_pos[1],
        })
        unvisited.remove(nearest)

    # Return to depot
    total_distance += _manhattan(current_pos, DEPOT)
    path_coords.append({"item": "DEPOT", "aisle": DEPOT[0], "shelf": DEPOT[1]})

    # --- Baseline: random path distance for comparison ---
    shuffled = valid_items.copy()
    random.shuffle(shuffled)
    baseline_dist = _manhattan(DEPOT, WAREHOUSE_LAYOUT[shuffled[0]])
    for i in range(len(shuffled) - 1):
        baseline_dist += _manhattan(WAREHOUSE_LAYOUT[shuffled[i]], WAREHOUSE_LAYOUT[shuffled[i+1]])
    baseline_dist += _manhattan(WAREHOUSE_LAYOUT[shuffled[-1]], DEPOT)

    improvement_pct = round((1 - total_distance / baseline_dist) * 100, 2) if baseline_dist > 0 else 0

    return {
        "optimized_order": path_items,
        "path_coordinates": path_coords,
        "optimized_distance_units": round(total_distance, 2),
        "baseline_random_distance_units": round(baseline_dist, 2),
        "improvement_percent": improvement_pct,
        "unknown_items": unknown_items,
        "warehouse_layout": WAREHOUSE_LAYOUT,
    }
