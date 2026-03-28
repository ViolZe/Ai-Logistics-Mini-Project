"""
warehouse_router.py
FastAPI router for all /api/warehouse/* endpoints.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from warehouse.association_rules import run_fpgrowth
from warehouse.sequence_predictor import train_model as train_seq_model, predict_next
from warehouse.path_optimizer import nearest_neighbor_path
from warehouse.heatmap import generate_heatmap

router = APIRouter(prefix="/api/warehouse", tags=["Warehouse"])


# ── Association Rules ──────────────────────────────────────────────────────────

@router.get("/association-rules")
def get_association_rules(
    min_support: float = Query(0.05, ge=0.01, le=0.5),
    min_confidence: float = Query(0.4, ge=0.1, le=1.0),
):
    """Run FP-Growth and return frequent itemsets + association rules."""
    return run_fpgrowth(min_support=min_support, min_confidence=min_confidence)


# ── Sequence Predictor ─────────────────────────────────────────────────────────

@router.post("/train-sequence-model")
def train_sequence_model():
    """Train (or retrain) the picking sequence predictor."""
    stats = train_seq_model()
    return {"message": "Model trained successfully", **stats}


class CartRequest(BaseModel):
    current_cart: list[str]

@router.post("/predict-sequence")
def predict_sequence(body: CartRequest):
    """Given current cart contents, predict the next best items to pick."""
    if not body.current_cart:
        raise HTTPException(status_code=400, detail="current_cart cannot be empty")
    return {"predictions": predict_next(body.current_cart)}


# ── Path Optimizer ─────────────────────────────────────────────────────────────

class PathRequest(BaseModel):
    items: list[str]

@router.post("/optimize-path")
def optimize_path(body: PathRequest):
    """Optimize the picking path for a list of items using nearest-neighbor TSP."""
    if not body.items:
        raise HTTPException(status_code=400, detail="items cannot be empty")
    return nearest_neighbor_path(body.items)


# ── Heatmap ────────────────────────────────────────────────────────────────────

@router.get("/heatmap")
def get_heatmap():
    """Return the warehouse congestion heatmap grid."""
    return generate_heatmap()
