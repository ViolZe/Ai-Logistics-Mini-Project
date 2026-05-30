"""
FastAPI router for all /api/warehouse/* endpoints.
"""

from fastapi import APIRouter, HTTPException, Query

from api_models import (
    AssociationRulesResponse,
    CartRequest,
    HeatmapResponse,
    PathOptimizeResponse,
    PathRequest,
    PredictSequenceResponse,
    TrainSequenceResponse,
    WarehouseLayoutResponse,
)
from warehouse.association_rules import run_fpgrowth
from warehouse.catalog import WAREHOUSE_LAYOUT
from warehouse.heatmap import generate_heatmap
from warehouse.path_optimizer import optimize_path
from warehouse.sequence_predictor import predict_next, train_model as train_seq_model
from warehouse.warehouse_graph import layout_graph_json

router = APIRouter(prefix="/api/warehouse", tags=["Warehouse"])


# ---------------------------------------------------------------------------
# GET /api/warehouse/layout
# ---------------------------------------------------------------------------

@router.get("/layout", response_model=WarehouseLayoutResponse)
def get_warehouse_layout():
    """
    Full warehouse graph — nodes (shelves + corridors + depot), edges, and
    pixel-space coordinates for SVG rendering on the frontend.
    """
    return layout_graph_json()


# ---------------------------------------------------------------------------
# GET /api/warehouse/heatmap
# ---------------------------------------------------------------------------

@router.get("/heatmap", response_model=HeatmapResponse)
def get_heatmap():
    """
    Congestion heatmap grid + congestion_edges list.
    Each congestion_edge is { edge: [[a1,s1],[a2,s2]], score: float }.
    Time-aware pick counts use morning/midday/evening multipliers.
    """
    return generate_heatmap()


# ---------------------------------------------------------------------------
# GET /api/warehouse/association-rules
# ---------------------------------------------------------------------------

@router.get("/association-rules", response_model=AssociationRulesResponse)
def get_association_rules(
    min_support: float = Query(0.05, ge=0.01, le=0.5),
    min_confidence: float = Query(0.4, ge=0.1, le=1.0),
):
    return run_fpgrowth(min_support=min_support, min_confidence=min_confidence)


# ---------------------------------------------------------------------------
# POST /api/warehouse/train-sequence-model
# ---------------------------------------------------------------------------

@router.post("/train-sequence-model", response_model=TrainSequenceResponse)
def train_sequence_model():
    stats = train_seq_model()
    return {"message": "Model trained successfully", **stats}


# ---------------------------------------------------------------------------
# POST /api/warehouse/predict-sequence
# ---------------------------------------------------------------------------

@router.post("/predict-sequence", response_model=PredictSequenceResponse)
def predict_sequence(body: CartRequest):
    if not body.current_cart:
        raise HTTPException(status_code=400, detail="current_cart cannot be empty")
    return {"predictions": predict_next(body.current_cart)}


# ---------------------------------------------------------------------------
# POST /api/warehouse/optimize-path
# ---------------------------------------------------------------------------

@router.post("/optimize-path", response_model=PathOptimizeResponse)
def optimize_path_endpoint(
    body: PathRequest,
    congestion_penalty: float = Query(
        default=1.0,
        ge=0.5,
        le=3.0,
        description=(
            "Multiply edge cost by this factor on congested corridors. "
            "1.0 = no penalty; 3.0 = heavily penalise busy aisles."
        ),
    ),
):
    """
    TSP picking path via A* graph (min 4 valid items).

    - Uses OR-Tools GUIDED_LOCAL_SEARCH (2 s time limit).
    - `?congestion_penalty=0.5–3.0` query param scales edge weights on busy aisles.
    - Response includes `path_node_coords`, `congestion_score`, `algorithm`, and
      `improvement_percent` vs mean of 100 random baselines.
    """
    if not body.items:
        raise HTTPException(status_code=400, detail="items cannot be empty")

    valid_items = [item for item in body.items if item in WAREHOUSE_LAYOUT]
    if len(valid_items) < 4:
        raise HTTPException(
            status_code=400,
            detail="At least 4 valid items are required for meaningful route optimization",
        )

    # Use congestion_penalty from body if provided, otherwise from query param
    penalty = body.congestion_penalty if body.congestion_penalty is not None else congestion_penalty

    result = optimize_path(body.items, congestion_penalty=penalty)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result
