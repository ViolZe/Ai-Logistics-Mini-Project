"""
main.py
FastAPI application entry point for Logistics Route Optimization System.
Run: uvicorn main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api_models import HealthResponse, RootResponse
from routers.delivery_router import router as delivery_router
from routers.meta_router import router as meta_router
from routers.warehouse_router import router as warehouse_router

app = FastAPI(
    title="Hybrid AI Logistics Route Optimization API",
    description=(
        "A hybrid AI system combining machine learning and classical optimization "
        "algorithms for warehouse picking route optimization and last-mile delivery "
        "route planning using VRP with K-Means clustering.\n\n"
        "**Module 1** — Warehouse: FP-Growth association rules, sequence prediction, "
        "nearest-neighbor path optimization, congestion heatmap.\n\n"
        "**Module 2** — Delivery: K-Means clustering, Gradient Boosting ETA prediction, "
        "Clarke-Wright VRP solver, OSRM road-network routing."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Allow Vite dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(warehouse_router)
app.include_router(delivery_router)
app.include_router(meta_router)


@app.get("/", response_model=RootResponse)
def root():
    return {
        "system": "Hybrid AI Logistics Route Optimization",
        "version": "1.0.0",
        "modules": ["warehouse", "delivery"],
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse)
def health():
    return {"status": "ok"}
