"""
vrp_solver.py
Clarke-Wright Savings Algorithm for Vehicle Routing Problem.
Groups delivery points (within a cluster) into optimal vehicle routes.
"""

import math
from typing import Optional


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2*R*math.asin(math.sqrt(a))


def _route_distance(route: list[dict], depot: dict) -> float:
    """Total distance for a single route starting and ending at depot."""
    if not route:
        return 0.0
    points = [depot] + route + [depot]
    total = sum(
        _haversine(points[i]["lat"], points[i]["lon"],
                   points[i+1]["lat"], points[i+1]["lon"])
        for i in range(len(points) - 1)
    )
    return total


def clarke_wright(
    depot: dict,          # {"lat": float, "lon": float}
    deliveries: list[dict],  # [{"id": str, "lat": float, "lon": float}, ...]
    max_stops_per_vehicle: int = 15,
) -> dict:
    """
    Clarke-Wright Savings Algorithm.
    Returns optimized routes per vehicle and total distance.
    """
    n = len(deliveries)
    if n == 0:
        return {"routes": [], "total_distance_km": 0.0}

    if n == 1:
        dist = _route_distance(
            [{"lat": deliveries[0]["lat"], "lon": deliveries[0]["lon"]}], depot
        )
        return {
            "routes": [{"vehicle_id": 0, "stops": deliveries, "distance_km": round(dist, 3)}],
            "total_distance_km": round(dist, 3),
            "naive_total_distance_km": round(dist, 3),
            "improvement_percent": 0.0,
        }

    # Step 1: Compute savings S(i,j) = d(depot,i) + d(depot,j) - d(i,j)
    depot_dists = [
        _haversine(depot["lat"], depot["lon"], d["lat"], d["lon"])
        for d in deliveries
    ]
    savings = []
    for i in range(n):
        for j in range(i+1, n):
            d_ij = _haversine(deliveries[i]["lat"], deliveries[i]["lon"],
                              deliveries[j]["lat"], deliveries[j]["lon"])
            s = depot_dists[i] + depot_dists[j] - d_ij
            savings.append((s, i, j))

    savings.sort(reverse=True)

    # Step 2: Build initial routes (one per delivery)
    routes = [[i] for i in range(n)]
    membership = list(range(n))  # membership[i] = route index

    def find_route(idx):
        for r_idx, r in enumerate(routes):
            if r and idx in r:
                return r_idx
        return -1

    # Step 3: Merge routes using savings
    for s, i, j in savings:
        r_i = find_route(i)
        r_j = find_route(j)
        if r_i == -1 or r_j == -1 or r_i == r_j:
            continue
        merged_len = len(routes[r_i]) + len(routes[r_j])
        if merged_len > max_stops_per_vehicle:
            continue
        # Check i is at end of r_i and j is at start of r_j (or reversals)
        ri = routes[r_i]
        rj = routes[r_j]
        if ri[-1] == i and rj[0] == j:
            routes[r_i] = ri + rj
            routes[r_j] = []
        elif ri[0] == i and rj[0] == j:
            routes[r_i] = ri[::-1] + rj
            routes[r_j] = []
        elif ri[-1] == i and rj[-1] == j:
            routes[r_i] = ri + rj[::-1]
            routes[r_j] = []
        elif ri[0] == i and rj[-1] == j:
            routes[r_j] = rj + ri
            routes[r_i] = []

    # Remove empty routes
    routes = [r for r in routes if r]

    # Build output
    total_opt_dist = 0.0
    routes_out = []
    for v_id, r in enumerate(routes):
        stops = [deliveries[idx] for idx in r]
        stop_coords = [{"lat": d["lat"], "lon": d["lon"]} for d in stops]
        dist = _route_distance(stop_coords, depot)
        total_opt_dist += dist
        routes_out.append({
            "vehicle_id": v_id,
            "stops": stops,
            "distance_km": round(dist, 3),
            "num_stops": len(stops),
        })

    # Naive baseline: each delivery is its own out-and-back trip
    naive_dist = sum(2 * depot_dists[i] for i in range(n))
    improvement = round((1 - total_opt_dist / naive_dist) * 100, 2) if naive_dist > 0 else 0

    return {
        "routes": routes_out,
        "num_vehicles": len(routes_out),
        "total_distance_km": round(total_opt_dist, 3),
        "naive_total_distance_km": round(naive_dist, 3),
        "improvement_percent": improvement,
    }
