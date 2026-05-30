# Hybrid AI Logistics Route Optimization System

A B.Tech final-year project implementing a **hybrid AI system** that combines machine learning with classical optimization algorithms for two logistics problems.

---

## Modules

### 🏭 Module 1 — Warehouse Route Optimization

| Technique | Purpose |
|---|---|
| **FP-Growth** (mlxtend) | Find frequently co-picked item combinations |
| **Random Forest Classifier** | Predict next best item to pick given current cart |
| **NetworkX Aisle Graph + A\*** | Model realistic 10-aisle × 6-shelf warehouse layout; compute optimal picking paths through actual aisle geometry with Euclidean heuristic |
| **OR-Tools TSP** | Solve TSP over A\* pairwise distance matrix; OR-Tools with `GUIDED_LOCAL_SEARCH` metaheuristic (2s limit) |
| **Congestion Engine** | Time-aware edge cost weighting derived from historical order traversal frequency (morning/midday/evening multipliers) |
| **Congestion Heatmap** | Visualize high-traffic aisle corridors with color-coded edge overlay (green → amber → red) |

### 🗺️ Module 2 — Delivery Route Optimization

| Technique | Purpose |
|---|---|
| **K-Means Clustering** | Group nearby deliveries into vehicle clusters |
| **Gradient Boosting Regressor** | Predict delivery ETA from distance + traffic + hour |
| **Clarke-Wright Savings** | Solve VRP — merge individual trips into shared routes |
| **OSRM API** | Get real road-network geometries for map overlay |

---

## Tech Stack

- **Backend**: Python 3.11, FastAPI, scikit-learn, mlxtend, httpx, OR-Tools
- **Frontend**: React 18, Vite, Leaflet.js, Recharts, Axios
- **Data**: Simulated CSVs (20,000 warehouse orders, 5,000 deliveries)

---

## Quick Start

### 1. Backend Setup

```powershell
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Generate datasets
python data_gen/generate_warehouse_data.py
python data_gen/generate_delivery_data.py

# Run backend smoke tests
python -m unittest discover tests

# Start API server
uvicorn main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

**Warehouse data notes:**
- Warehouse generator outputs `backend/data/warehouse_orders_v2.csv` (60-SKU catalog, 10×6 layout).
- Metadata endpoint: `GET /api/meta/summary` exposes active dataset counts, model artifact status, and warehouse catalog/layout details used by the frontend.
- `backend/data/sequence_model.pkl` is intentionally not tracked in Git because it exceeds GitHub file size limits; share it separately or regenerate it locally when needed.

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:5173

---

## Project Structure

```
Logistics-Route-Optimisation/
├── backend/
│   ├── main.py                        # FastAPI entry point
│   ├── requirements.txt
│   ├── data/                          # Generated CSVs + trained model PKLs
│   ├── data_gen/                      # Dataset generation scripts
│   ├── warehouse/                     # Module 1 — algorithms
│   │   ├── warehouse_graph.py         # NetworkX graph + A* + pixel coords
│   │   ├── path_optimizer.py          # OR-Tools TSP solver + NN fallback
│   │   ├── heatmap.py                 # Congestion engine + congestion_edges
│   │   ├── association_rules.py       # FP-Growth
│   │   ├── sequence_predictor.py      # Random Forest next-item predictor
│   │   └── catalog.py                 # 60-SKU product catalog + layout
│   ├── delivery/                      # Module 2 — algorithms
│   └── routers/                       # API route handlers
└── frontend/
    └── src/
        ├── pages/WarehousePage.jsx    # Heatmap + path + rules + congestion overlay
        └── pages/DeliveryPage.jsx     # Map + VRP + ETA
```

---

## API Endpoints

### Warehouse

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/warehouse/layout` | **[NEW]** Full warehouse graph — nodes, edges, shelves, depot (pixel-space coordinates for SVG rendering) |
| GET | `/api/warehouse/heatmap` | Congestion heatmap grid + **[NEW]** `congestion_edges` list (`{ edge: [u,v], score: float }`) |
| GET | `/api/warehouse/association-rules` | FP-Growth frequent itemset rules |
| POST | `/api/warehouse/optimize-path` | TSP picking path via A\* graph (min 4 valid items). Optional `?congestion_penalty=0.5–3.0` query param. Response includes `path_node_coords`, `congestion_score`, `algorithm` ("OR-Tools TSP"), and `improvement_percent` vs mean of 100 random baselines. |
| POST | `/api/warehouse/predict-sequence` | Next-item prediction from Random Forest |

### Delivery

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/delivery/train-eta-model` | Train/retrain ETA model |
| POST | `/api/delivery/cluster` | K-Means clustering |
| POST | `/api/delivery/predict-eta` | Single ETA prediction |
| POST | `/api/delivery/solve-vrp` | Clarke-Wright VRP |
| POST | `/api/delivery/full-optimize` | Full pipeline (cluster→VRP→routes) |
