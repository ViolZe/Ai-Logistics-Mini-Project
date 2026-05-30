"""
path_optimizer.py
Solves the warehouse picking-path TSP using:
  1. NetworkX aisle graph + A* for pairwise distances (realistic aisle geometry)
  2. OR-Tools GUIDED_LOCAL_SEARCH metaheuristic (2-second limit)
  3. Falls back gracefully to Nearest-Neighbor if OR-Tools is not installed.

Response includes:
  - optimized_order        : ordered list of item names
  - path_coordinates       : legacy [{item, aisle, shelf}] for backward compat
  - path_node_coords       : [{node:[a,s], x:float, y:float, item:str|None}] (full A* nodes)
  - optimized_distance_units
  - baseline_random_*      : 100-trial random-baseline statistics
  - improvement_percent
  - congestion_score       : mean congestion intensity along the chosen path
  - algorithm              : "OR-Tools TSP" or "NearestNeighbor (OR-Tools unavailable)"
  - unknown_items, warehouse_layout, grid_size
"""

from __future__ import annotations

import random
import statistics
from typing import Any

from warehouse.catalog import GRID_AISLES, GRID_SHELVES, WAREHOUSE_LAYOUT
from warehouse.warehouse_graph import (
    DEPOT_NODE,
    a_star_distance,
    a_star_path_nodes,
    build_pairwise_matrix,
    build_warehouse_graph,
    pixel_xy,
)

BASELINE_RANDOM_TRIALS = 100


# ---------------------------------------------------------------------------
# OR-Tools TSP solver
# ---------------------------------------------------------------------------

def _solve_ortools_tsp(matrix: list[list[int]]) -> list[int] | None:
    """
    Solve TSP with OR-Tools GUIDED_LOCAL_SEARCH (2-second limit).
    matrix[0] is the depot.  Returns ordered list of node indices, or None
    if OR-Tools is not available.
    """
    try:
        from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    except ImportError:
        return None

    n = len(matrix)
    manager = pywrapcp.RoutingIndexManager(n, 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index, to_index):
        return matrix[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_params.time_limit.seconds = 2

    solution = routing.SolveWithParameters(search_params)
    if solution is None:
        return None

    route: list[int] = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        route.append(manager.IndexToNode(index))
        index = solution.Value(routing.NextVar(index))
    route.append(0)  # return to depot
    return route


# ---------------------------------------------------------------------------
# Nearest-Neighbor fallback
# ---------------------------------------------------------------------------

def _nearest_neighbor_order(valid_items: list[str], G) -> list[str]:
    locations = {item: WAREHOUSE_LAYOUT[item] for item in valid_items}
    unvisited = set(valid_items)
    ordered: list[str] = []
    current_pos = DEPOT_NODE
    while unvisited:
        nearest = min(unvisited, key=lambda item: a_star_distance(G, current_pos, locations[item]))
        ordered.append(nearest)
        current_pos = locations[nearest]
        unvisited.remove(nearest)
    return ordered


# ---------------------------------------------------------------------------
# Path distance helpers
# ---------------------------------------------------------------------------

def _path_distance_astar(ordered_items: list[str], G) -> float:
    """Total A* distance: depot → items[0] → … → items[-1] → depot."""
    nodes = [DEPOT_NODE] + [WAREHOUSE_LAYOUT[i] for i in ordered_items] + [DEPOT_NODE]
    total = 0.0
    for i in range(len(nodes) - 1):
        total += a_star_distance(G, nodes[i], nodes[i + 1])
    return total


def _random_trial_distance(valid_items: list[str], G) -> float:
    shuffled = valid_items.copy()
    random.shuffle(shuffled)
    return _path_distance_astar(shuffled, G)


# ---------------------------------------------------------------------------
# Path node coordinate expansion
# ---------------------------------------------------------------------------

def _expand_path_node_coords(
    ordered_items: list[str],
    G,
    item_to_pos: dict[str, tuple[int, int]],
) -> list[dict[str, Any]]:
    """
    Build full path_node_coords by expanding each leg through A* nodes.
    Each entry: {node:[aisle,shelf], x:float, y:float, item:str|None}
    """
    pos_to_item = {v: k for k, v in item_to_pos.items()}
    nodes_seq = [DEPOT_NODE] + [item_to_pos[i] for i in ordered_items] + [DEPOT_NODE]

    result: list[dict[str, Any]] = []
    seen_positions: set[int] = set()

    for leg_start, leg_end in zip(nodes_seq[:-1], nodes_seq[1:]):
        leg_nodes = a_star_path_nodes(G, leg_start, leg_end)
        for node in leg_nodes:
            uid = hash(node)
            if uid not in seen_positions or node == DEPOT_NODE:
                seen_positions.add(uid)
                x, y = pixel_xy(*node)
                result.append({
                    "node": list(node),
                    "x": round(x, 1),
                    "y": round(y, 1),
                    "item": pos_to_item.get(node),
                })

    return result


# ---------------------------------------------------------------------------
# Congestion score
# ---------------------------------------------------------------------------

def _compute_congestion_score(
    ordered_items: list[str],
    G,
    item_to_pos: dict[str, tuple[int, int]],
    heatmap_intensities: dict[tuple, float] | None,
) -> float:
    """
    Average congestion intensity (0-1) across shelves visited in the path.
    Uses heatmap_intensities if provided, otherwise 0.
    """
    if not heatmap_intensities:
        return 0.0
    intensities = [
        heatmap_intensities.get(item_to_pos[item], 0.0)
        for item in ordered_items
        if item in item_to_pos
    ]
    return round(statistics.mean(intensities), 4) if intensities else 0.0


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def optimize_path(
    items: list[str],
    congestion_penalty: float = 1.0,
    heatmap_intensities: dict[tuple, float] | None = None,
) -> dict[str, Any]:
    """
    Compute the optimised picking path.

    Args:
        items               : requested item names (may include unknowns)
        congestion_penalty  : multiplier (0.5–3.0) applied to congested edges
        heatmap_intensities : optional {(aisle,shelf): intensity} for congestion weighting

    Returns a dict suitable for PathOptimizeResponse serialisation.
    """
    valid_items = [item for item in items if item in WAREHOUSE_LAYOUT]
    unknown_items = [item for item in items if item not in WAREHOUSE_LAYOUT]

    if not valid_items:
        return {"error": "None of the requested items found in warehouse layout"}

    item_to_pos = {item: WAREHOUSE_LAYOUT[item] for item in valid_items}

    # Build congestion-aware edge weights
    congestion_weights: dict[tuple, float] = {}
    if heatmap_intensities and congestion_penalty != 1.0:
        for (aisle, shelf), intensity in heatmap_intensities.items():
            node = (aisle, shelf)
            w = 1.0 + (congestion_penalty - 1.0) * intensity
            congestion_weights[node] = w   # keyed by node; graph uses (u,v)

    G = build_warehouse_graph(congestion_weights=None)   # graph with adjusted weights
    if heatmap_intensities and congestion_penalty != 1.0:
        # Re-build with proper edge-based weights
        edge_cw: dict[tuple, float] = {}
        for (aisle, shelf), intensity in heatmap_intensities.items():
            node = (aisle, shelf)
            corridor = (aisle, -1)
            mult = 1.0 + (congestion_penalty - 1.0) * intensity
            edge_cw[(corridor, node)] = mult
            edge_cw[(node, corridor)] = mult
        G = build_warehouse_graph(congestion_weights=edge_cw)

    # --- Build pairwise distance matrix (depot = index 0, then valid_items) ---
    matrix, nodes = build_pairwise_matrix(valid_items, G)

    # --- OR-Tools TSP ---
    or_route = _solve_ortools_tsp(matrix)
    algorithm = "OR-Tools TSP"

    if or_route is not None:
        # or_route = [0, i1, i2, ..., 0]  (depot = 0)
        ordered_items = [valid_items[i - 1] for i in or_route if i != 0 and i <= len(valid_items)]
    else:
        # Fallback to nearest-neighbor
        ordered_items = _nearest_neighbor_order(valid_items, G)
        algorithm = "NearestNeighbor (OR-Tools unavailable)"

    # --- Distances ---
    total_distance = _path_distance_astar(ordered_items, G)

    # --- Baseline: 100 random trials ---
    baseline_trials: list[float] = [
        _random_trial_distance(valid_items, G)
        for _ in range(BASELINE_RANDOM_TRIALS)
    ]
    baseline_mean = float(statistics.mean(baseline_trials))
    baseline_std = float(statistics.pstdev(baseline_trials)) if len(baseline_trials) > 1 else 0.0
    improvement_pct = round((1 - total_distance / baseline_mean) * 100, 2) if baseline_mean > 0 else 0.0

    # --- Path coordinates (legacy) ---
    path_coordinates = [{"item": "DEPOT", "aisle": DEPOT_NODE[0], "shelf": DEPOT_NODE[1]}]
    for item in ordered_items:
        aisle, shelf = item_to_pos[item]
        path_coordinates.append({"item": item, "aisle": aisle, "shelf": shelf})
    path_coordinates.append({"item": "DEPOT", "aisle": DEPOT_NODE[0], "shelf": DEPOT_NODE[1]})

    # --- Full A*-expanded path node coords ---
    path_node_coords = _expand_path_node_coords(ordered_items, G, item_to_pos)

    # --- Congestion score ---
    congestion_score = _compute_congestion_score(ordered_items, G, item_to_pos, heatmap_intensities)

    return {
        "optimized_order": ordered_items,
        "path_coordinates": path_coordinates,
        "path_node_coords": path_node_coords,
        "optimized_distance_units": round(total_distance, 2),
        "baseline_random_distance_units": round(baseline_mean, 2),
        "baseline_random_mean_distance_units": round(baseline_mean, 2),
        "baseline_random_std_distance_units": round(baseline_std, 2),
        "baseline_random_trials": BASELINE_RANDOM_TRIALS,
        "improvement_percent": improvement_pct,
        "congestion_score": congestion_score,
        "algorithm": algorithm,
        "unknown_items": unknown_items,
        "warehouse_layout": WAREHOUSE_LAYOUT,
        "grid_size": {"aisles": GRID_AISLES, "shelves": GRID_SHELVES},
    }


# ---------------------------------------------------------------------------
# Legacy shim — keeps existing router call working during transition
# ---------------------------------------------------------------------------

def nearest_neighbor_path(items: list[str]) -> dict[str, Any]:
    """Backward-compatible shim; now delegates to optimize_path."""
    return optimize_path(items)
