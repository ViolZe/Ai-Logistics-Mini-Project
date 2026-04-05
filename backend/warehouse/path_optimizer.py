"""
path_optimizer.py
Models a grid warehouse and solves the picking path using
a Nearest Neighbor heuristic (greedy TSP approximation).
"""

import random
import statistics

from warehouse.catalog import WAREHOUSE_LAYOUT, GRID_AISLES, GRID_SHELVES


DEPOT = (0, -1)  # entry/exit point
BASELINE_RANDOM_TRIALS = 100


def _manhattan(a: tuple[int, int], b: tuple[int, int]) -> float:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def nearest_neighbor_path(items: list[str]) -> dict:
    """
    Computes optimized picking path using Nearest Neighbor heuristic.
    Returns ordered item list, path coordinates, and baseline comparison stats.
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

    # --- Baseline: average random-path distance over multiple trials ---
    baseline_trials: list[float] = []
    for _ in range(BASELINE_RANDOM_TRIALS):
        shuffled = valid_items.copy()
        random.shuffle(shuffled)

        trial_dist = _manhattan(DEPOT, WAREHOUSE_LAYOUT[shuffled[0]])
        for i in range(len(shuffled) - 1):
            trial_dist += _manhattan(WAREHOUSE_LAYOUT[shuffled[i]], WAREHOUSE_LAYOUT[shuffled[i + 1]])
        trial_dist += _manhattan(WAREHOUSE_LAYOUT[shuffled[-1]], DEPOT)
        baseline_trials.append(float(trial_dist))

    baseline_mean = float(statistics.mean(baseline_trials))
    baseline_std = float(statistics.pstdev(baseline_trials)) if len(baseline_trials) > 1 else 0.0
    improvement_pct = round((1 - total_distance / baseline_mean) * 100, 2) if baseline_mean > 0 else 0

    return {
        "optimized_order": path_items,
        "path_coordinates": path_coords,
        "optimized_distance_units": round(total_distance, 2),
        "baseline_random_distance_units": round(baseline_mean, 2),
        "baseline_random_mean_distance_units": round(baseline_mean, 2),
        "baseline_random_std_distance_units": round(baseline_std, 2),
        "baseline_random_trials": BASELINE_RANDOM_TRIALS,
        "improvement_percent": improvement_pct,
        "unknown_items": unknown_items,
        "warehouse_layout": WAREHOUSE_LAYOUT,
        "grid_size": {"aisles": GRID_AISLES, "shelves": GRID_SHELVES},
    }
