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
)
from warehouse.association_rules import run_fpgrowth
from warehouse.catalog import WAREHOUSE_LAYOUT
from warehouse.heatmap import generate_heatmap
from warehouse.path_optimizer import nearest_neighbor_path
from warehouse.sequence_predictor import predict_next, train_model as train_seq_model

router = APIRouter(prefix="/api/warehouse", tags=["Warehouse"])


@router.get("/association-rules", response_model=AssociationRulesResponse)
def get_association_rules(
    min_support: float = Query(0.05, ge=0.01, le=0.5),
    min_confidence: float = Query(0.4, ge=0.1, le=1.0),
):
    return run_fpgrowth(min_support=min_support, min_confidence=min_confidence)


@router.post("/train-sequence-model", response_model=TrainSequenceResponse)
def train_sequence_model():
    stats = train_seq_model()
    return {"message": "Model trained successfully", **stats}


@router.post("/predict-sequence", response_model=PredictSequenceResponse)
def predict_sequence(body: CartRequest):
    if not body.current_cart:
        raise HTTPException(status_code=400, detail="current_cart cannot be empty")
    return {"predictions": predict_next(body.current_cart)}


@router.post("/optimize-path", response_model=PathOptimizeResponse)
def optimize_path(body: PathRequest):
    if not body.items:
        raise HTTPException(status_code=400, detail="items cannot be empty")
    valid_items = [item for item in body.items if item in WAREHOUSE_LAYOUT]
    if len(valid_items) < 4:
        raise HTTPException(
            status_code=400,
            detail="At least 4 valid items are required for meaningful route optimization",
        )
    result = nearest_neighbor_path(body.items)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/heatmap", response_model=HeatmapResponse)
def get_heatmap():
    return generate_heatmap()
