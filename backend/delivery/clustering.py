"""
clustering.py
K-Means clustering of delivery points. Groups nearby deliveries into vehicle clusters.
"""

import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from data_registry import DELIVERY_DATA_PATH, ensure_file

DATA_PATH = DELIVERY_DATA_PATH


def _elbow_optimal_k(coords: np.ndarray, k_min: int = 2, k_max: int = 12) -> int:
    """Find K using the largest inertia drop heuristic."""
    inertias = []
    k_range = range(k_min, k_max + 1)
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        km.fit(coords)
        inertias.append(km.inertia_)

    # Compute second derivative to find elbow
    deltas = [inertias[i] - inertias[i+1] for i in range(len(inertias)-1)]
    if not deltas:
        return k_min
    optimal_idx = deltas.index(max(deltas))
    return k_min + optimal_idx


def cluster_deliveries(n_clusters: int = None, delivery_ids: list[str] = None) -> dict:
    """
    Cluster delivery points. If n_clusters is None, uses elbow method auto-detect.
    If delivery_ids provided, filter to those IDs; otherwise use full dataset.
    """
    df = pd.read_csv(ensure_file(DATA_PATH, "Delivery dataset"))
    if delivery_ids:
        df = df[df["delivery_id"].isin(delivery_ids)].reset_index(drop=True)

    if len(df) < 2:
        return {"error": "Need at least 2 delivery points to cluster"}

    coords = df[["latitude", "longitude"]].values
    auto_k_used = n_clusters is None

    # Auto-detect K if not provided
    if auto_k_used:
        k_max = min(12, len(df) - 1)
        n_clusters = _elbow_optimal_k(coords, k_min=2, k_max=k_max)

    n_clusters = min(n_clusters, len(df))

    km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    labels = km.fit_predict(coords)
    centers = km.cluster_centers_

    df["cluster"] = labels

    # Build per-cluster summary
    clusters_out = []
    COLORS = [
        "#FF6B6B","#4ECDC4","#45B7D1","#96CEB4","#FFEAA7",
        "#DDA0DD","#98D8C8","#F7DC6F","#BB8FCE","#85C1E9",
        "#F0B27A","#82E0AA",
    ]
    for c in range(n_clusters):
        members = df[df["cluster"] == c]
        clusters_out.append({
            "cluster_id": c,
            "color": COLORS[c % len(COLORS)],
            "center_lat": round(float(centers[c][0]), 6),
            "center_lon": round(float(centers[c][1]), 6),
            "num_deliveries": int(len(members)),
            "deliveries": members[["delivery_id", "latitude", "longitude", "distance_km"]].to_dict(orient="records"),
        })

    return {
        "n_clusters": n_clusters,
        "total_deliveries": len(df),
        "depot_lat": float(df["depot_lat"].iloc[0]),
        "depot_lon": float(df["depot_lon"].iloc[0]),
        "auto_k_method": "largest inertia drop" if auto_k_used else "manual selection",
        "clusters": clusters_out,
    }
