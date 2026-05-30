"""
warehouse_graph.py

Builds a realistic NetworkX directed graph for the 10x6 warehouse layout.
The graph models:
  - Shelf nodes   (aisle, shelf)  where items are stored
  - Corridor nodes (aisle, -1)   — the aisle access lane in front of each row
  - Depot node    (-1, -1)        — the warehouse entry/exit point

Edges:
  - Depot  <-> Corridor row 0   (entering the warehouse)
  - Corridor row i <-> Corridor row i+1  (walking between aisles)
  - Corridor (aisle, -1) <-> Shelf (aisle, s) for every shelf s

A* with Euclidean heuristic is used to find shortest paths.
OR-Tools TSP is solved over the resulting pairwise distance matrix.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import networkx as nx

from warehouse.catalog import GRID_AISLES, GRID_SHELVES, PRODUCTS, WAREHOUSE_LAYOUT

# ---------------------------------------------------------------------------
# Pixel-space layout constants (for SVG rendering)
# ---------------------------------------------------------------------------
CELL_W = 80          # px per shelf column
CELL_H = 64          # px per aisle row
PAD_X = 60           # left padding  (room for aisle labels)
PAD_Y = 48           # top  padding  (room for shelf labels)
CORRIDOR_Y_OFFSET = 24   # how many px the corridor sits above the shelf row centre

DEPOT_NODE = (-1, -1)


def pixel_xy(aisle: int, shelf: int) -> tuple[float, float]:
    """
    Return (x, y) pixel coordinates for a shelf node.
    Depot  (-1, -1) maps to (PAD_X // 2, PAD_Y // 2).
    Corridor (aisle, -1) maps to the left of the row.
    """
    if aisle == -1 and shelf == -1:  # depot
        return (PAD_X // 2, PAD_Y // 2)
    if shelf == -1:                   # corridor
        return (PAD_X - 12, PAD_Y + aisle * CELL_H + CELL_H // 2)
    x = PAD_X + shelf * CELL_W + CELL_W // 2
    y = PAD_Y + aisle * CELL_H + CELL_H // 2
    return (x, y)


def _euclidean(a: tuple[int, int], b: tuple[int, int]) -> float:
    ax, ay = pixel_xy(*a)
    bx, by = pixel_xy(*b)
    return math.hypot(ax - bx, ay - by)


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def build_warehouse_graph(congestion_weights: dict[tuple, float] | None = None) -> nx.DiGraph:
    """
    Build and return the warehouse directed graph.

    congestion_weights: optional dict mapping (u_node, v_node) -> float multiplier.
    Edges with a congestion multiplier have their weight scaled accordingly.
    """
    G = nx.DiGraph()
    cw = congestion_weights or {}

    def _add_edge(u, v, base_weight: float):
        mult = cw.get((u, v), cw.get((v, u), 1.0))
        w = base_weight * max(0.1, mult)
        G.add_edge(u, v, weight=w)
        G.add_edge(v, u, weight=w)

    # Add all shelf nodes
    for aisle in range(GRID_AISLES):
        for shelf in range(GRID_SHELVES):
            G.add_node((aisle, shelf))

    # Add corridor nodes (one per aisle)
    for aisle in range(GRID_AISLES):
        G.add_node((aisle, -1))  # corridor node

    # Depot node
    G.add_node(DEPOT_NODE)

    # Depot <-> corridor of first aisle
    _add_edge(DEPOT_NODE, (0, -1), _euclidean(DEPOT_NODE, (0, -1)))

    # Corridor walkway: connect adjacent aisle corridors
    for aisle in range(GRID_AISLES - 1):
        _add_edge((aisle, -1), (aisle + 1, -1), _euclidean((aisle, -1), (aisle + 1, -1)))

    # Connect each shelf to its corridor
    for aisle in range(GRID_AISLES):
        for shelf in range(GRID_SHELVES):
            _add_edge((aisle, -1), (aisle, shelf), _euclidean((aisle, -1), (aisle, shelf)))
            # Adjacent shelves within same aisle (faster intra-aisle movement)
            if shelf > 0:
                _add_edge((aisle, shelf - 1), (aisle, shelf), _euclidean((aisle, shelf - 1), (aisle, shelf)))

    return G


@lru_cache(maxsize=1)
def _get_default_graph() -> nx.DiGraph:
    return build_warehouse_graph()


def a_star_distance(G: nx.DiGraph, src: tuple[int, int], dst: tuple[int, int]) -> float:
    """
    Return the A* shortest-path distance (weight sum) between two nodes.
    Falls back to infinity if no path exists.
    """
    try:
        return nx.astar_path_length(G, src, dst, heuristic=_euclidean, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return float("inf")


def a_star_path_nodes(G: nx.DiGraph, src: tuple[int, int], dst: tuple[int, int]) -> list[tuple[int, int]]:
    """
    Return the list of nodes on the A* shortest path from src to dst.
    """
    try:
        return nx.astar_path(G, src, dst, heuristic=_euclidean, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return [src, dst]


def build_pairwise_matrix(
    items: list[str],
    G: nx.DiGraph | None = None,
) -> tuple[list[list[int]], list[tuple[int, int]]]:
    """
    Build an integer distance matrix for the given items plus the depot.

    Returns:
        (matrix, nodes) where:
          - matrix[i][j] is the rounded integer A* distance between nodes[i] and nodes[j]
          - nodes[0] is always the depot
          - nodes[1..n] are item shelf positions in 'items' order
    """
    if G is None:
        G = _get_default_graph()

    # node list: depot first, then item shelf nodes
    nodes: list[tuple[int, int]] = [DEPOT_NODE]
    for item in items:
        if item in WAREHOUSE_LAYOUT:
            nodes.append(WAREHOUSE_LAYOUT[item])
        else:
            nodes.append(DEPOT_NODE)   # unknown item -> depot (will be filtered upstream)

    n = len(nodes)
    matrix: list[list[int]] = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                matrix[i][j] = max(1, round(a_star_distance(G, nodes[i], nodes[j])))

    return matrix, nodes


def layout_graph_json(G: nx.DiGraph | None = None) -> dict[str, Any]:
    """
    Serialize the warehouse graph into a JSON-serialisable dict for the
    /api/warehouse/layout endpoint.

    Returned structure:
    {
      "nodes": [{"id": [aisle, shelf], "x": float, "y": float, "type": str}, ...],
      "edges": [{"u": [a1, s1], "v": [a2, s2], "weight": float}, ...],
      "depot": {"id": [-1, -1], "x": float, "y": float},
      "grid": {"aisles": 10, "shelves": 6},
      "cell_px": {"w": 80, "h": 64}
    }
    """
    if G is None:
        G = _get_default_graph()

    item_to_pos: dict[tuple, str] = {v: k for k, v in WAREHOUSE_LAYOUT.items()}

    nodes_out = []
    for node in G.nodes():
        aisle, shelf = node
        x, y = pixel_xy(aisle, shelf)
        if node == DEPOT_NODE:
            ntype = "depot"
        elif shelf == -1:
            ntype = "corridor"
        else:
            ntype = "shelf"
        entry: dict[str, Any] = {"id": list(node), "x": x, "y": y, "type": ntype}
        item = item_to_pos.get(node)
        if item:
            entry["item"] = item
        nodes_out.append(entry)

    edges_out = []
    seen: set[frozenset] = set()
    for u, v, data in G.edges(data=True):
        key = frozenset([u, v])
        if key not in seen:
            seen.add(key)
            edges_out.append({
                "u": list(u),
                "v": list(v),
                "weight": round(data.get("weight", 0.0), 2),
            })

    depot_x, depot_y = pixel_xy(*DEPOT_NODE)
    return {
        "nodes": nodes_out,
        "edges": edges_out,
        "depot": {"id": list(DEPOT_NODE), "x": depot_x, "y": depot_y},
        "grid": {"aisles": GRID_AISLES, "shelves": GRID_SHELVES},
        "cell_px": {"w": CELL_W, "h": CELL_H},
    }
