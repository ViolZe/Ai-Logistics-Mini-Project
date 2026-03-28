"""
delivery_router.py
FastAPI router for all /api/delivery/* endpoints.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from delivery.clustering import cluster_deliveries
from delivery.time_predictor import train_model as train_eta_model, predict_eta, predict_eta_batch
from delivery.vrp_solver import clarke_wright
from delivery.osrm_client import get_route, get_distance_matrix

router = APIRouter(prefix="/api/delivery", tags=["Delivery"])


# ── Model Training ─────────────────────────────────────────────────────────────

@router.post("/train-eta-model")
def train_eta_model_endpoint():
    """Train (or retrain) the delivery ETA prediction model."""
    stats = train_eta_model()
    return {"message": "ETA model trained successfully", **stats}


# ── Clustering ─────────────────────────────────────────────────────────────────

class ClusterRequest(BaseModel):
    n_clusters: Optional[int] = None
    delivery_ids: Optional[list[str]] = None

@router.post("/cluster")
def cluster(body: ClusterRequest):
    """Cluster delivery points using K-Means. Auto-detects K if not provided."""
    result = cluster_deliveries(
        n_clusters=body.n_clusters,
        delivery_ids=body.delivery_ids,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


# ── ETA Prediction ─────────────────────────────────────────────────────────────

class ETARequest(BaseModel):
    distance_km: float
    hour_of_day: int
    traffic_level: int          # 1=low, 2=medium, 3=high
    # ── New realistic noise features (optional, backward-compatible) ──────────
    delivery_attempt_no: int   = 1    # 1=first attempt, 2=retry, 3=third try
    road_closure: int          = 0    # 1 if a road closure was encountered
    zone_intercept: float      = 0.0  # hospital / IT-park waiting-time offset

class ETABatchRequest(BaseModel):
    deliveries: list[ETARequest]

@router.post("/predict-eta")
def predict_eta_endpoint(body: ETARequest):
    """Predict delivery duration for a single delivery."""
    return predict_eta(
        body.distance_km,
        body.hour_of_day,
        body.traffic_level,
        body.delivery_attempt_no,
        body.road_closure,
        body.zone_intercept,
    )

@router.post("/predict-eta-batch")
def predict_eta_batch_endpoint(body: ETABatchRequest):
    """Predict delivery durations for a batch of deliveries."""
    deliveries = [d.model_dump() for d in body.deliveries]
    return {"predictions": predict_eta_batch(deliveries)}


# ── VRP Solver ─────────────────────────────────────────────────────────────────

class DeliveryPoint(BaseModel):
    id: str
    lat: float
    lon: float

class VRPRequest(BaseModel):
    depot_lat: float
    depot_lon: float
    deliveries: list[DeliveryPoint]
    max_stops_per_vehicle: int = 15

@router.post("/solve-vrp")
def solve_vrp(body: VRPRequest):
    """Solve VRP using Clarke-Wright Savings Algorithm."""
    if not body.deliveries:
        raise HTTPException(status_code=400, detail="deliveries cannot be empty")
    depot = {"lat": body.depot_lat, "lon": body.depot_lon}
    deliveries = [d.model_dump() for d in body.deliveries]
    return clarke_wright(depot, deliveries, body.max_stops_per_vehicle)


# ── Route Geometry ─────────────────────────────────────────────────────────────

class RouteRequest(BaseModel):
    waypoints: list[dict]   # [{"lat": float, "lon": float}, ...]

@router.post("/route-geometry")
def route_geometry(body: RouteRequest):
    """Get road-network route geometry (GeoJSON) via OSRM for map rendering."""
    if len(body.waypoints) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 waypoints")
    return get_route(body.waypoints)


# ── Full Pipeline ──────────────────────────────────────────────────────────────

@router.post("/full-optimize")
def full_optimize(body: ClusterRequest):
    """
    One-shot: cluster deliveries → solve VRP per cluster → get route geometries.
    Returns complete optimization result ready for frontend map rendering.
    """
    # 1. Cluster
    cluster_result = cluster_deliveries(
        n_clusters=body.n_clusters,
        delivery_ids=body.delivery_ids,
    )
    if "error" in cluster_result:
        raise HTTPException(status_code=400, detail=cluster_result["error"])

    depot = {"lat": cluster_result["depot_lat"], "lon": cluster_result["depot_lon"]}
    vehicle_offset = 0
    all_routes = []
    total_opt_km = 0.0
    total_naive_km = 0.0

    for cluster in cluster_result["clusters"]:
        deliveries = [
            {"id": d["delivery_id"], "lat": d["latitude"], "lon": d["longitude"]}
            for d in cluster["deliveries"]
        ]
        vrp_result = clarke_wright(depot, deliveries, max_stops_per_vehicle=15)

        for route in vrp_result["routes"]:
            # Build waypoints: depot → stops → depot
            waypoints = (
                [{"lat": depot["lat"], "lon": depot["lon"]}]
                + [{"lat": s["lat"], "lon": s["lon"]} for s in route["stops"]]
                + [{"lat": depot["lat"], "lon": depot["lon"]}]
            )
            geometry = get_route(waypoints)

            all_routes.append({
                "vehicle_id": vehicle_offset + route["vehicle_id"],
                "cluster_id": cluster["cluster_id"],
                "color": cluster["color"],
                "stops": route["stops"],
                "num_stops": route["num_stops"],
                "distance_km": route["distance_km"],
                "geometry": geometry.get("geometry"),
                "geometry_source": geometry.get("source"),
            })
        total_opt_km += vrp_result["total_distance_km"]
        total_naive_km += vrp_result["naive_total_distance_km"]
        vehicle_offset += len(vrp_result["routes"])

    improvement = round((1 - total_opt_km / total_naive_km) * 100, 2) if total_naive_km > 0 else 0

    return {
        "depot": depot,
        "n_clusters": cluster_result["n_clusters"],
        "total_deliveries": cluster_result["total_deliveries"],
        "num_vehicles": len(all_routes),
        "routes": all_routes,
        "total_optimized_distance_km": round(total_opt_km, 3),
        "total_naive_distance_km": round(total_naive_km, 3),
        "improvement_percent": improvement,
    }
