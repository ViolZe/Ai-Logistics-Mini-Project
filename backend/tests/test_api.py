import os
import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

import main
from data_registry import DELIVERY_DATA_PATH
from warehouse.catalog import PRODUCTS


client = TestClient(main.app)
TEST_CACHE_DIR = os.path.join(os.path.dirname(__file__), "_tmp")


class ReliabilityApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.delivery_ids = pd.read_csv(DELIVERY_DATA_PATH)["delivery_id"].head(25).tolist()

    # ------------------------------------------------------------------
    # Meta
    # ------------------------------------------------------------------

    def test_meta_summary_reports_active_dataset_counts(self):
        response = client.get("/api/meta/summary")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["warehouse_catalog_size"], len(PRODUCTS))
        self.assertEqual(len(data["warehouse_catalog_items"]), len(PRODUCTS))
        self.assertGreater(data["datasets"]["warehouse"]["rows"], 0)
        self.assertGreater(data["datasets"]["delivery"]["rows"], 0)

    # ------------------------------------------------------------------
    # Warehouse — layout endpoint (NEW)
    # ------------------------------------------------------------------

    def test_warehouse_layout_returns_graph_structure(self):
        response = client.get("/api/warehouse/layout")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("nodes", data)
        self.assertIn("edges", data)
        self.assertIn("depot", data)
        self.assertIn("grid", data)
        self.assertIn("cell_px", data)

        # Depot node must be present
        self.assertEqual(data["depot"]["id"], [-1, -1])

        # Grid dimensions must match catalog
        self.assertEqual(data["grid"]["aisles"], 10)
        self.assertEqual(data["grid"]["shelves"], 6)

        # At least one shelf node per product
        shelf_nodes = [n for n in data["nodes"] if n["type"] == "shelf"]
        self.assertGreaterEqual(len(shelf_nodes), len(PRODUCTS))

        # All edges have a weight
        for edge in data["edges"]:
            self.assertIn("weight", edge)
            self.assertGreater(edge["weight"], 0)

    # ------------------------------------------------------------------
    # Warehouse — heatmap with congestion_edges (ENHANCED)
    # ------------------------------------------------------------------

    def test_heatmap_shape_and_catalog_coverage(self):
        response = client.get("/api/warehouse/heatmap")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["grid_size"]["aisles"], 10)
        self.assertEqual(data["grid_size"]["shelves"], 6)
        self.assertEqual(len(data["grid"]), 10)
        self.assertTrue(all(len(row) == 6 for row in data["grid"]))
        self.assertEqual(len(data["items"]), len(PRODUCTS))

    def test_heatmap_returns_congestion_edges(self):
        response = client.get("/api/warehouse/heatmap")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("congestion_edges", data)
        self.assertIsInstance(data["congestion_edges"], list)
        self.assertGreater(len(data["congestion_edges"]), 0)

        # Each edge has correct structure
        first_edge = data["congestion_edges"][0]
        self.assertIn("edge", first_edge)
        self.assertIn("score", first_edge)
        self.assertEqual(len(first_edge["edge"]), 2)
        self.assertGreaterEqual(first_edge["score"], 0.0)
        self.assertLessEqual(first_edge["score"], 1.0)

        # Edges must be sorted by score descending
        scores = [e["score"] for e in data["congestion_edges"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    # ------------------------------------------------------------------
    # Warehouse — optimize-path (ENHANCED)
    # ------------------------------------------------------------------

    def test_optimize_path_rejects_too_few_items(self):
        response = client.post("/api/warehouse/optimize-path", json={"items": PRODUCTS[:3]})
        self.assertEqual(response.status_code, 400)
        self.assertIn("At least 4 valid items", response.json()["detail"])

    def test_optimize_path_returns_new_response_fields(self):
        response = client.post("/api/warehouse/optimize-path", json={"items": PRODUCTS[:5]})
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Legacy fields still present
        self.assertEqual(data["baseline_random_trials"], 100)
        self.assertGreater(data["baseline_random_mean_distance_units"], 0)
        self.assertIn("baseline_random_distance_units", data)
        self.assertIn("baseline_random_std_distance_units", data)
        self.assertEqual(data["grid_size"], {"aisles": 10, "shelves": 6})

        # NEW fields
        self.assertIn("algorithm", data)
        self.assertIn("OR-Tools TSP", data["algorithm"] + "NearestNeighbor")  # either is valid
        self.assertIn("congestion_score", data)
        self.assertGreaterEqual(data["congestion_score"], 0.0)
        self.assertIn("path_node_coords", data)
        self.assertIsInstance(data["path_node_coords"], list)
        self.assertGreater(len(data["path_node_coords"]), 0)

        # Each path_node_coord has x, y, node
        first_coord = data["path_node_coords"][0]
        self.assertIn("node", first_coord)
        self.assertIn("x", first_coord)
        self.assertIn("y", first_coord)

    def test_optimize_path_congestion_penalty_query_param(self):
        """Congestion penalty param accepted without error at both extremes."""
        for penalty in [0.5, 3.0]:
            response = client.post(
                f"/api/warehouse/optimize-path?congestion_penalty={penalty}",
                json={"items": PRODUCTS[:5]},
            )
            self.assertEqual(response.status_code, 200, msg=f"Failed at penalty={penalty}")
            data = response.json()
            self.assertIn("algorithm", data)
            self.assertGreater(data["optimized_distance_units"], 0)

    def test_optimize_path_congestion_penalty_body_param(self):
        """Congestion penalty can also be passed in the request body."""
        response = client.post(
            "/api/warehouse/optimize-path",
            json={"items": PRODUCTS[:6], "congestion_penalty": 2.0},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("algorithm", response.json())

    # ------------------------------------------------------------------
    # Delivery
    # ------------------------------------------------------------------

    def test_cluster_rejects_too_small_filtered_input(self):
        response = client.post("/api/delivery/cluster", json={"delivery_ids": self.delivery_ids[:1]})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Need at least 2 delivery points", response.json()["detail"])

    def test_cluster_returns_auto_k_method_for_normal_input(self):
        response = client.post("/api/delivery/cluster", json={"delivery_ids": self.delivery_ids})
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["total_deliveries"], len(self.delivery_ids))
        self.assertEqual(data["auto_k_method"], "largest inertia drop")
        self.assertGreaterEqual(data["n_clusters"], 2)

    def test_eta_train_and_predict_happy_path(self):
        train_response = client.post("/api/delivery/train-eta-model")
        self.assertEqual(train_response.status_code, 200)
        train_data = train_response.json()

        self.assertIn("temporal", train_data["split_strategy"].lower())
        self.assertGreater(train_data["train_samples"], 0)
        self.assertGreater(train_data["test_samples"], 0)

        predict_response = client.post(
            "/api/delivery/predict-eta",
            json={"distance_km": 8.5, "hour_of_day": 9, "traffic_level": 2},
        )
        self.assertEqual(predict_response.status_code, 200)
        self.assertGreater(predict_response.json()["predicted_duration_min"], 0)

    @patch("delivery.osrm_client.httpx.get", side_effect=RuntimeError("OSRM offline"))
    def test_route_geometry_explicitly_reports_fallback(self, _mock_get):
        response = client.post(
            "/api/delivery/route-geometry",
            json={
                "waypoints": [
                    {"lat": 18.5204, "lon": 73.8567},
                    {"lat": 18.5314, "lon": 73.8446},
                ]
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["source"], "fallback_haversine")
        self.assertIsNotNone(data["geometry"])
        self.assertIn("warning", data)

    def test_last_optimize_returns_404_when_no_saved_result_exists(self):
        os.makedirs(TEST_CACHE_DIR, exist_ok=True)
        cache_path = os.path.join(TEST_CACHE_DIR, "delivery_last_optimize_missing.json")
        if os.path.exists(cache_path):
            os.remove(cache_path)

        with patch("routers.delivery_router.DELIVERY_LAST_OPTIMIZE_PATH", cache_path):
            response = client.get("/api/delivery/last-optimize")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No saved delivery optimization found", response.json()["detail"])

    def test_full_optimize_persists_and_restores_latest_result(self):
        def fake_get_route(waypoints):
            return {
                "source": "fallback_haversine",
                "distance_km": 1.234,
                "duration_min": None,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[point["lon"], point["lat"]] for point in waypoints],
                },
                "warning": "test fallback",
            }

        os.makedirs(TEST_CACHE_DIR, exist_ok=True)
        cache_path = os.path.join(TEST_CACHE_DIR, "delivery_last_optimize_saved.json")
        if os.path.exists(cache_path):
            os.remove(cache_path)

        with (
            patch("routers.delivery_router.DELIVERY_LAST_OPTIMIZE_PATH", cache_path),
            patch("routers.delivery_router.get_route", side_effect=fake_get_route),
        ):
            post_response = client.post("/api/delivery/full-optimize", json={"delivery_ids": self.delivery_ids})
            self.assertEqual(post_response.status_code, 200)

            get_response = client.get("/api/delivery/last-optimize")
            self.assertEqual(get_response.status_code, 200)

        post_data = post_response.json()
        get_data = get_response.json()
        self.assertEqual(get_data["total_deliveries"], len(self.delivery_ids))
        self.assertEqual(get_data["total_deliveries"], post_data["total_deliveries"])
        self.assertEqual(get_data["num_vehicles"], post_data["num_vehicles"])
        self.assertEqual(get_data["fallback_route_count"], post_data["fallback_route_count"])
        self.assertTrue(os.path.exists(cache_path))


if __name__ == "__main__":
    unittest.main()
