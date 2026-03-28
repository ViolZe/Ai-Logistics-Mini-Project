"""
osrm_client.py
Calls the public OSRM routing API for road-network route geometry.
Falls back to straight-line Haversine if OSRM is unavailable.
"""

import httpx
import math
import asyncio
from typing import Optional

OSRM_BASE = "http://router.project-osrm.org"


def _haversine(lat1, lon1, lat2, lon2) -> float:
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2*R*math.asin(math.sqrt(a))


def get_route(waypoints: list[dict]) -> dict:
    """
    Get road-network route for a list of waypoints.
    waypoints: [{"lat": float, "lon": float}, ...]
    Returns: GeoJSON LineString geometry + distance/duration.
    """
    if len(waypoints) < 2:
        return {"error": "Need at least 2 waypoints"}

    # Format: lon,lat;lon,lat;...
    coords_str = ";".join(f"{w['lon']},{w['lat']}" for w in waypoints)
    url = f"{OSRM_BASE}/route/v1/driving/{coords_str}"
    params = {"overview": "full", "geometries": "geojson", "steps": "false"}

    try:
        resp = httpx.get(url, params=params, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != "Ok" or not data.get("routes"):
            raise ValueError("OSRM returned no valid route")

        route = data["routes"][0]
        return {
            "source": "osrm",
            "distance_km": round(route["distance"] / 1000, 3),
            "duration_min": round(route["duration"] / 60, 2),
            "geometry": route["geometry"],  # GeoJSON LineString
        }

    except Exception as e:
        # Fallback: straight-line segments
        coordinates = [[w["lon"], w["lat"]] for w in waypoints]
        total_dist = sum(
            _haversine(waypoints[i]["lat"], waypoints[i]["lon"],
                       waypoints[i+1]["lat"], waypoints[i+1]["lon"])
            for i in range(len(waypoints) - 1)
        )
        return {
            "source": "fallback_haversine",
            "distance_km": round(total_dist, 3),
            "duration_min": None,
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates,
            },
            "warning": f"OSRM unavailable ({str(e)}), using straight-line geometry",
        }


def get_distance_matrix(points: list[dict]) -> list[list[float]]:
    """
    Get distance matrix (km) between all pairs of points via OSRM Table API.
    Falls back to Haversine matrix if OSRM unavailable.
    """
    coords_str = ";".join(f"{p['lon']},{p['lat']}" for p in points)
    url = f"{OSRM_BASE}/table/v1/driving/{coords_str}"

    try:
        resp = httpx.get(url, params={"annotations": "distance"}, timeout=15.0)
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != "Ok":
            raise ValueError("OSRM table API failed")

        matrix_m = data["distances"]
        matrix_km = [[round(d / 1000, 3) for d in row] for row in matrix_m]
        return matrix_km

    except Exception:
        # Fallback: Haversine matrix
        n = len(points)
        matrix = []
        for i in range(n):
            row = []
            for j in range(n):
                d = _haversine(points[i]["lat"], points[i]["lon"],
                               points[j]["lat"], points[j]["lon"])
                row.append(round(d, 3))
            matrix.append(row)
        return matrix
