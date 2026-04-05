"""
FastAPI router for all /api/delivery/* endpoints.
"""

from fastapi import APIRouter, HTTPException

from api_models import (
    ClusterRequest,
    ClusterResponse,
    ETABatchRequest,
    ETABatchResponse,
    ETARequest,
    ETAResponse,
    FullOptimizeResponse,
    RouteGeometryResponse,
    RouteRequest,
    TrainETAModelResponse,
    VRPRequest,
    VRPResponse,
)
from data_registry import DELIVERY_LAST_OPTIMIZE_PATH, load_json, save_json
from delivery.clustering import cluster_deliveries
from delivery.osrm_client import get_route
from delivery.time_predictor import predict_eta, predict_eta_batch, train_model as train_eta_model
from delivery.vrp_solver import clarke_wright

router = APIRouter(prefix="/api/delivery", tags=["Delivery"])


@router.post("/train-eta-model", response_model=TrainETAModelResponse)
def train_eta_model_endpoint():
    stats = train_eta_model()
    return {"message": "ETA model trained successfully", **stats}


@router.post("/cluster", response_model=ClusterResponse)
def cluster(body: ClusterRequest):
    result = cluster_deliveries(n_clusters=body.n_clusters, delivery_ids=body.delivery_ids)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/predict-eta", response_model=ETAResponse)
def predict_eta_endpoint(body: ETARequest):
    return predict_eta(
        body.distance_km,
        body.hour_of_day,
        body.traffic_level,
        body.delivery_attempt_no,
        body.road_closure,
        body.zone_intercept,
    )


@router.post("/predict-eta-batch", response_model=ETABatchResponse)
def predict_eta_batch_endpoint(body: ETABatchRequest):
    deliveries = [d.model_dump() for d in body.deliveries]
    return {"predictions": predict_eta_batch(deliveries)}


@router.post("/solve-vrp", response_model=VRPResponse)
def solve_vrp(body: VRPRequest):
    if not body.deliveries:
        raise HTTPException(status_code=400, detail="deliveries cannot be empty")
    depot = {"lat": body.depot_lat, "lon": body.depot_lon}
    deliveries = [d.model_dump() for d in body.deliveries]
    return clarke_wright(depot, deliveries, body.max_stops_per_vehicle)


@router.post("/route-geometry", response_model=RouteGeometryResponse)
def route_geometry(body: RouteRequest):
    if len(body.waypoints) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 waypoints")
    return get_route(body.waypoints)


@router.get("/last-optimize", response_model=FullOptimizeResponse)
def get_last_optimize():
    try:
        return load_json(DELIVERY_LAST_OPTIMIZE_PATH)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="No saved delivery optimization found")


@router.post("/full-optimize", response_model=FullOptimizeResponse)
def full_optimize(body: ClusterRequest):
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
    fallback_route_count = 0

    for cluster in cluster_result["clusters"]:
        deliveries = [
            {"id": d["delivery_id"], "lat": d["latitude"], "lon": d["longitude"]}
            for d in cluster["deliveries"]
        ]
        vrp_result = clarke_wright(depot, deliveries, max_stops_per_vehicle=15)

        for route in vrp_result["routes"]:
            waypoints = (
                [{"lat": depot["lat"], "lon": depot["lon"]}]
                + [{"lat": s["lat"], "lon": s["lon"]} for s in route["stops"]]
                + [{"lat": depot["lat"], "lon": depot["lon"]}]
            )
            geometry = get_route(waypoints)
            if geometry.get("source") != "osrm":
                fallback_route_count += 1

            all_routes.append({
                "vehicle_id": vehicle_offset + route["vehicle_id"],
                "cluster_id": cluster["cluster_id"],
                "color": cluster["color"],
                "stops": route["stops"],
                "num_stops": route["num_stops"],
                "distance_km": route["distance_km"],
                "geometry": geometry.get("geometry"),
                "geometry_source": geometry.get("source"),
                "geometry_warning": geometry.get("warning"),
            })
        total_opt_km += vrp_result["total_distance_km"]
        total_naive_km += vrp_result["naive_total_distance_km"]
        vehicle_offset += len(vrp_result["routes"])

    improvement = round((1 - total_opt_km / total_naive_km) * 100, 2) if total_naive_km > 0 else 0

    response = {
        "depot": depot,
        "n_clusters": cluster_result["n_clusters"],
        "total_deliveries": cluster_result["total_deliveries"],
        "num_vehicles": len(all_routes),
        "routes": all_routes,
        "total_optimized_distance_km": round(total_opt_km, 3),
        "total_naive_distance_km": round(total_naive_km, 3),
        "improvement_percent": improvement,
        "auto_k_method": cluster_result["auto_k_method"],
        "fallback_route_count": fallback_route_count,
    }
    save_json(DELIVERY_LAST_OPTIMIZE_PATH, response)
    return response
