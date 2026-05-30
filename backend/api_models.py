"""
Typed API request and response models.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class RootResponse(BaseModel):
    system: str
    version: str
    modules: list[str]
    docs: str


class HealthResponse(BaseModel):
    status: str


class GridSize(BaseModel):
    aisles: int
    shelves: int


class FileSummary(BaseModel):
    path: str
    exists: bool
    size_bytes: Optional[int] = None


class WarehouseDatasetSummary(BaseModel):
    path: str
    rows: int
    catalog_size: int
    grid_size: GridSize
    random_seed: int


class DeliveryDatasetSummary(BaseModel):
    path: str
    rows: int
    random_seed: int


class DatasetGroupSummary(BaseModel):
    warehouse: WarehouseDatasetSummary
    delivery: DeliveryDatasetSummary


class ModelGroupSummary(BaseModel):
    warehouse_sequence_model: FileSummary
    warehouse_sequence_encoder: FileSummary
    delivery_eta_model: FileSummary
    delivery_eta_scaler: FileSummary


class AppSummaryResponse(BaseModel):
    datasets: DatasetGroupSummary
    models: ModelGroupSummary
    warehouse_catalog_size: int
    warehouse_catalog_items: list[str]
    warehouse_grid: GridSize


class TrainSequenceResponse(BaseModel):
    message: str
    accuracy: float
    num_training_samples: int


class CartRequest(BaseModel):
    current_cart: list[str]


class SequencePrediction(BaseModel):
    item: str
    probability: float


class PredictSequenceResponse(BaseModel):
    predictions: list[SequencePrediction]


class PathRequest(BaseModel):
    items: list[str]
    congestion_penalty: Optional[float] = None


class PathCoordinate(BaseModel):
    item: str
    aisle: int
    shelf: int


class PathNodeCoord(BaseModel):
    """Full A*-expanded node in pixel space."""
    node: list[int]
    x: float
    y: float
    item: Optional[str] = None


class PathOptimizeResponse(BaseModel):
    optimized_order: list[str]
    path_coordinates: list[PathCoordinate]
    path_node_coords: list[PathNodeCoord] = []
    optimized_distance_units: float
    baseline_random_distance_units: float
    baseline_random_mean_distance_units: float
    baseline_random_std_distance_units: float
    baseline_random_trials: int
    improvement_percent: float
    congestion_score: float = 0.0
    algorithm: str = "OR-Tools TSP"
    unknown_items: list[str]
    warehouse_layout: dict[str, tuple[int, int]]
    grid_size: GridSize


class HeatmapItem(BaseModel):
    item: str
    aisle: int
    shelf: int
    pick_count: float
    intensity: float


class CongestionEdge(BaseModel):
    """A pair of adjacent shelf positions and their mean congestion score."""
    edge: list[list[int]]   # [[aisle_a, shelf_a], [aisle_b, shelf_b]]
    score: float


class HeatmapResponse(BaseModel):
    grid: list[list[float]]
    items: list[HeatmapItem]
    total_picks: int
    grid_size: GridSize
    congestion_edges: list[CongestionEdge] = []


class WarehouseLayoutNode(BaseModel):
    id: list[int]
    x: float
    y: float
    type: str   # "shelf" | "corridor" | "depot"
    item: Optional[str] = None


class WarehouseLayoutEdge(BaseModel):
    u: list[int]
    v: list[int]
    weight: float


class WarehouseLayoutDepot(BaseModel):
    id: list[int]
    x: float
    y: float


class WarehouseLayoutCellPx(BaseModel):
    w: int
    h: int


class WarehouseLayoutResponse(BaseModel):
    nodes: list[WarehouseLayoutNode]
    edges: list[WarehouseLayoutEdge]
    depot: WarehouseLayoutDepot
    grid: GridSize
    cell_px: WarehouseLayoutCellPx


class FrequentItemset(BaseModel):
    itemset: list[str]
    support: float


class AssociationRule(BaseModel):
    antecedents: list[str]
    consequents: list[str]
    support: float
    confidence: float
    lift: float


class AssociationRulesResponse(BaseModel):
    frequent_itemsets: list[FrequentItemset]
    rules: list[AssociationRule]
    total_transactions: int


class TrainETAModelResponse(BaseModel):
    message: str
    r2_score: float
    rmse_minutes: float
    mae_minutes: float
    train_samples: int
    test_samples: int
    split_strategy: str
    features_used: list[str]


class ClusterRequest(BaseModel):
    n_clusters: Optional[int] = None
    delivery_ids: Optional[list[str]] = None


class ClusterDeliveryPoint(BaseModel):
    delivery_id: str
    latitude: float
    longitude: float
    distance_km: float


class ClusterSummary(BaseModel):
    cluster_id: int
    color: str
    center_lat: float
    center_lon: float
    num_deliveries: int
    deliveries: list[ClusterDeliveryPoint]


class ClusterResponse(BaseModel):
    n_clusters: int
    total_deliveries: int
    depot_lat: float
    depot_lon: float
    auto_k_method: str
    clusters: list[ClusterSummary]


class ETARequest(BaseModel):
    distance_km: float
    hour_of_day: int
    traffic_level: int = Field(..., ge=1, le=3)
    delivery_attempt_no: int = Field(1, ge=1, le=3)
    road_closure: int = Field(0, ge=0, le=1)
    zone_intercept: float = 0.0


class ETAResponse(BaseModel):
    distance_km: float
    hour_of_day: int
    traffic_level: int
    delivery_attempt_no: int
    road_closure: int
    zone_intercept: float
    predicted_duration_min: float
    model_metrics: Optional[dict[str, Any]] = None


class ETABatchRequest(BaseModel):
    deliveries: list[ETARequest]


class ETABatchResponse(BaseModel):
    predictions: list[dict[str, Any]]


class DeliveryPoint(BaseModel):
    id: str
    lat: float
    lon: float


class VRPRequest(BaseModel):
    depot_lat: float
    depot_lon: float
    deliveries: list[DeliveryPoint]
    max_stops_per_vehicle: int = 15


class VRPRoute(BaseModel):
    vehicle_id: int
    stops: list[dict[str, Any]]
    distance_km: float
    num_stops: int


class VRPResponse(BaseModel):
    routes: list[VRPRoute]
    num_vehicles: Optional[int] = None
    total_distance_km: float
    naive_total_distance_km: Optional[float] = None
    improvement_percent: Optional[float] = None


class RouteRequest(BaseModel):
    waypoints: list[dict[str, float]]


class RouteGeometryResponse(BaseModel):
    source: Optional[str] = None
    distance_km: Optional[float] = None
    duration_min: Optional[float] = None
    geometry: Optional[dict[str, Any]] = None
    warning: Optional[str] = None
    error: Optional[str] = None


class FullOptimizeRoute(BaseModel):
    vehicle_id: int
    cluster_id: int
    color: str
    stops: list[dict[str, Any]]
    num_stops: int
    distance_km: float
    geometry: Optional[dict[str, Any]] = None
    geometry_source: Optional[str] = None
    geometry_warning: Optional[str] = None


class FullOptimizeResponse(BaseModel):
    depot: dict[str, float]
    n_clusters: int
    total_deliveries: int
    num_vehicles: int
    routes: list[FullOptimizeRoute]
    total_optimized_distance_km: float
    total_naive_distance_km: float
    improvement_percent: float
    auto_k_method: str
    fallback_route_count: int
