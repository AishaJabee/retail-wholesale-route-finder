"""Comprehensive unit tests for the pure-Python AI search engine."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from app.ai_engine import (
    AlgorithmName,
    GraphEdge,
    GraphNode,
    LegType,
    NodeType,
    OptimizationMode,
    SearchCriteria,
    SupplyNetwork,
    WholesaleStockEntry,
    WholesaleStoreInfo,
    compare_all_algorithms,
    haversine_km,
    run_search,
)
from app.ai_engine.models import SUPER_GOAL_ID


FORBIDDEN_MODULES = {
    "fastapi",
    "sqlalchemy",
    "pydantic",
    "psycopg",
    "httpx",
    "os",
    "app.models",
    "app.repositories",
    "app.services",
    "app.api",
}


def _make_edge(
    edge_id: int,
    u: int,
    v: int,
    nodes: dict[int, GraphNode],
    *,
    road_name: str = "Road",
    road_factor: float = 1.2,
    traffic: float = 1.0,
    toll: float = 0.0,
    blocked: bool = False,
    one_way: bool = False,
) -> GraphEdge:
    """Create an edge whose distance_km >= straight-line Haversine distance."""
    n1, n2 = nodes[u], nodes[v]
    straight = haversine_km(n1.latitude, n1.longitude, n2.latitude, n2.longitude)
    distance_km = max(0.25, round(straight * road_factor, 4))
    return GraphEdge(
        edge_id=edge_id,
        from_node_id=u,
        to_node_id=v,
        road_name=road_name,
        distance_km=distance_km,
        traffic_multiplier=traffic,
        toll_cost=toll,
        is_blocked=blocked,
        is_one_way=one_way,
    )


def _bidir(
    start_edge_id: int,
    u: int,
    v: int,
    nodes: dict[int, GraphNode],
    **kwargs: object,
) -> list[GraphEdge]:
    return [
        _make_edge(start_edge_id, u, v, nodes, **kwargs),  # type: ignore[arg-type]
        _make_edge(start_edge_id + 1, v, u, nodes, **kwargs),  # type: ignore[arg-type]
    ]


def _build_divergence_network(
    *,
    block_optimal_bridge: bool = False,
    w10_stock: int = 100,
    w11_stock: int = 100,
) -> SupplyNetwork:
    """Construct a multi-hop network where BFS, DFS, UCS, and A* visibly diverge.

    Layout (East is +longitude toward goals 10 and 11; West is -longitude decoy):
      - Node 1: Retail store (37.770, -122.420)
      - Western decoy nodes 20, 21, 22 (away from East goals) to force UCS to
        waste expansions westward while A* ignores them using Haversine h(n).
      - Low-ID DFS branch: 1 -> 2 -> 6 -> 7 -> 11 (W2, winding longer detour)
      - Few-hop BFS highway: 1 -> 12 -> 10 (W1, only 2 hops, heavy traffic=3.2 & detour factor=2.2)
      - Optimal arterial path: 1 -> 3 -> 4 -> 5 -> 10 (W1, 4 hops, clean traffic=1.0)
      - Bypass around 4->5: 4 -> 8 -> 5 (used when 4->5 is blocked)
    """
    nodes = {
        1: GraphNode(1, "RET-1", "Downtown Retail", NodeType.RETAIL, 37.770, -122.420),
        # Low-ID DFS winding branch (goes north then far east to W2)
        2: GraphNode(2, "INT-2", "North Ramp", NodeType.INTERSECTION, 37.790, -122.415),
        6: GraphNode(6, "INT-6", "Industrial North", NodeType.INTERSECTION, 37.810, -122.390),
        7: GraphNode(7, "INT-7", "East Overpass", NodeType.INTERSECTION, 37.805, -122.360),
        # Optimal 4-hop arterial corridor east to W1
        3: GraphNode(3, "INT-3", "Market St", NodeType.INTERSECTION, 37.770, -122.408),
        4: GraphNode(4, "INT-4", "Civic Center", NodeType.INTERSECTION, 37.770, -122.396),
        5: GraphNode(5, "INT-5", "Harbor Gate", NodeType.INTERSECTION, 37.770, -122.384),
        8: GraphNode(8, "INT-8", "South Bypass", NodeType.INTERSECTION, 37.756, -122.390),
        # High-ID 2-hop congested bridge (BFS trap)
        12: GraphNode(12, "INT-12", "Congested Viaduct", NodeType.INTERSECTION, 37.765, -122.395),
        # Western decoy branches (short edges away from goals -> expanded by UCS, pruned by A*)
        20: GraphNode(20, "INT-20", "West Ave 1", NodeType.INTERSECTION, 37.770, -122.425),
        21: GraphNode(21, "INT-21", "West Ave 2", NodeType.INTERSECTION, 37.770, -122.430),
        22: GraphNode(22, "INT-22", "West Ave 3", NodeType.INTERSECTION, 37.775, -122.435),
        # Wholesale nodes
        10: GraphNode(10, "WH-10", "Bay Wholesale", NodeType.WHOLESALE, 37.770, -122.372),
        11: GraphNode(11, "WH-11", "Outer Wholesale", NodeType.WHOLESALE, 37.795, -122.345),
    }

    edges: list[GraphEdge] = []
    # DFS branch (smallest node IDs first: 1 -> 2 -> 6 -> 7 -> 11)
    edges.extend(_bidir(100, 1, 2, nodes, road_factor=1.6, traffic=1.4))
    edges.extend(_bidir(102, 2, 6, nodes, road_factor=1.5, traffic=1.3))
    edges.extend(_bidir(104, 6, 7, nodes, road_factor=1.5, traffic=1.3))
    edges.extend(_bidir(106, 7, 11, nodes, road_factor=1.5, traffic=1.2))

    # Optimal 4-hop corridor (1 -> 3 -> 4 -> 5 -> 10)
    edges.extend(_bidir(200, 1, 3, nodes, road_factor=1.05, traffic=1.0))
    edges.extend(_bidir(202, 3, 4, nodes, road_factor=1.05, traffic=1.0))
    edges.extend(
        _bidir(204, 4, 5, nodes, road_factor=1.05, traffic=1.0, blocked=block_optimal_bridge)
    )
    edges.extend(_bidir(206, 5, 10, nodes, road_factor=1.05, traffic=1.0))

    # Bypass around 4->5
    edges.extend(_bidir(210, 4, 8, nodes, road_factor=1.2, traffic=1.1))
    edges.extend(_bidir(212, 8, 5, nodes, road_factor=1.2, traffic=1.1))

    # 2-hop congested bridge for BFS (1 -> 12 -> 10)
    edges.extend(_bidir(300, 1, 12, nodes, road_factor=2.5, traffic=3.0))
    edges.extend(_bidir(302, 12, 10, nodes, road_factor=2.5, traffic=3.0))

    # Western decoys (very short edges so UCS explores them early, A* ignores them)
    edges.extend(_bidir(400, 1, 20, nodes, road_factor=1.05, traffic=1.0))
    edges.extend(_bidir(402, 20, 21, nodes, road_factor=1.05, traffic=1.0))
    edges.extend(_bidir(404, 21, 22, nodes, road_factor=1.05, traffic=1.0))

    stores = {
        10: WholesaleStoreInfo(101, 10, "WH-10", "Bay Wholesale", dispatch_fee=25.0),
        11: WholesaleStoreInfo(102, 11, "WH-11", "Outer Wholesale", dispatch_fee=15.0),
    }
    inventory = {
        (10, 1): WholesaleStockEntry(10, 1, available_qty=w10_stock, unit_price=12.0),
        (11, 1): WholesaleStockEntry(11, 1, available_qty=w11_stock, unit_price=10.0),
    }
    return SupplyNetwork(
        nodes=nodes,
        edges=tuple(edges),
        wholesale_stores=stores,
        inventory=inventory,
    )


def test_ai_engine_has_zero_forbidden_imports() -> None:
    """Verify strict architectural purity inside backend/app/ai_engine/."""
    engine_dir = Path(__file__).resolve().parents[1] / "app" / "ai_engine"
    py_files = list(engine_dir.rglob("*.py"))
    assert len(py_files) >= 8

    for file_path in py_files:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    assert root_mod not in FORBIDDEN_MODULES, (
                        f"Forbidden import {alias.name} in {file_path}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                for forbidden in FORBIDDEN_MODULES:
                    assert not node.module.startswith(forbidden), (
                        f"Forbidden from-import {node.module} in {file_path}"
                    )


def test_four_algorithms_diverge_and_astar_beats_ucs_expansions() -> None:
    """BFS minimizes hops, DFS takes deep detour, UCS & A* match optimal cost, A* expands fewer."""
    network = _build_divergence_network()
    criteria = SearchCriteria(
        retail_node_id=1,
        product_id=1,
        requested_qty=50,
        optimization_mode=OptimizationMode.TRAVEL_COST,
        allow_split_order=False,
        include_return_leg=False,
    )

    results = compare_all_algorithms(network, criteria)
    bfs_res = results[AlgorithmName.BFS]
    dfs_res = results[AlgorithmName.DFS]
    ucs_res = results[AlgorithmName.UCS]
    astar_res = results[AlgorithmName.ASTAR]

    assert all(r.goal_reached for r in results.values())

    # BFS picks the 2-hop congested viaduct (1 -> 12 -> 10)
    assert bfs_res.path_node_ids == (1, 12, 10)
    assert bfs_res.hop_count == 2
    assert bfs_res.route_travel_cost > ucs_res.route_travel_cost

    # DFS plunges down lowest ID branch (1 -> 2 -> 6 -> 7 -> 11)
    assert dfs_res.path_node_ids == (1, 2, 6, 7, 11)
    assert dfs_res.selected_wholesale_node_id == 11
    assert dfs_res.route_travel_cost > ucs_res.route_travel_cost

    # UCS & A* find the exact same optimal 4-hop arterial path (1 -> 3 -> 4 -> 5 -> 10)
    assert ucs_res.path_node_ids == (1, 3, 4, 5, 10)
    assert astar_res.path_node_ids == (1, 3, 4, 5, 10)
    assert astar_res.route_travel_cost == pytest.approx(ucs_res.route_travel_cost)

    # A* expands strictly fewer nodes than UCS by pruning western decoys 20/21/22
    assert astar_res.nodes_expanded < ucs_res.nodes_expanded
    assert 20 not in astar_res.trace.visited_order
    assert 20 in ucs_res.trace.visited_order

    # Verify trace integrity for 3D replay
    for res in results.values():
        assert len(res.trace.frontier_snapshots) == len(res.trace.visited_order)
        assert res.trace.visited_order[0] == 1
        assert res.trace.visited_order[-1] == res.selected_wholesale_node_id
        for idx, snap in enumerate(res.trace.frontier_snapshots):
            assert snap.step == idx
            assert snap.current_node_id == snap.closed_node_ids[-1]
            assert len(set(snap.frontier_node_ids)) == len(snap.frontier_node_ids)
            assert set(snap.frontier_node_ids).isdisjoint(snap.closed_node_ids)
            assert SUPER_GOAL_ID not in snap.frontier_node_ids
            assert SUPER_GOAL_ID not in snap.closed_node_ids


def test_out_of_stock_and_understocked_wholesalers_skipped_as_goals() -> None:
    """Insufficient wholesale nodes can be transited through, never selected as goals."""
    nodes = {
        1: GraphNode(1, "RET-1", "Retail", NodeType.RETAIL, 37.770, -122.420),
        2: GraphNode(2, "WH-EMPTY", "Empty Warehouse", NodeType.WHOLESALE, 37.770, -122.410),
        3: GraphNode(3, "WH-SHORT", "Understocked", NodeType.WHOLESALE, 37.770, -122.400),
        4: GraphNode(4, "WH-FULL", "Stocked Hub", NodeType.WHOLESALE, 37.770, -122.390),
    }
    edges = tuple(
        _bidir(10, 1, 2, nodes)
        + _bidir(20, 2, 3, nodes)
        + _bidir(30, 3, 4, nodes)
    )
    stores = {
        2: WholesaleStoreInfo(1, 2, "WH-EMPTY", "Empty Warehouse", dispatch_fee=10.0),
        3: WholesaleStoreInfo(2, 3, "WH-SHORT", "Understocked", dispatch_fee=10.0),
        4: WholesaleStoreInfo(3, 4, "WH-FULL", "Stocked Hub", dispatch_fee=10.0),
    }
    inventory = {
        (2, 7): WholesaleStockEntry(2, 7, available_qty=0, unit_price=5.0),
        (3, 7): WholesaleStockEntry(3, 7, available_qty=25, unit_price=5.0),
        (4, 7): WholesaleStockEntry(4, 7, available_qty=60, unit_price=6.0),
    }
    network = SupplyNetwork(nodes=nodes, edges=edges, wholesale_stores=stores, inventory=inventory)
    criteria = SearchCriteria(
        retail_node_id=1,
        product_id=7,
        requested_qty=50,
        allow_split_order=False,
        include_return_leg=False,
    )

    results = compare_all_algorithms(network, criteria)
    for res in results.values():
        assert res.goal_reached is True
        assert res.selected_wholesale_node_id == 4
        assert res.path_node_ids == (1, 2, 3, 4)


def test_landed_cost_trades_longer_drive_for_cheaper_wholesale_price() -> None:
    """In LANDED_COST mode, UCS and A* pass an expensive close wholesaler for a cheaper one."""
    nodes = {
        1: GraphNode(1, "RET-1", "Retail", NodeType.RETAIL, 37.770, -122.430),
        2: GraphNode(2, "WH-NEAR", "Expensive Close WH", NodeType.WHOLESALE, 37.770, -122.420),
        3: GraphNode(3, "WH-FAR", "Cheaper Further WH", NodeType.WHOLESALE, 37.770, -122.405),
        4: GraphNode(4, "INT-W", "West Detour", NodeType.INTERSECTION, 37.770, -122.434),
        5: GraphNode(5, "INT-W2", "West Detour 2", NodeType.INTERSECTION, 37.770, -122.438),
    }
    edges = tuple(
        _bidir(10, 1, 2, nodes, road_factor=1.1)
        + _bidir(20, 2, 3, nodes, road_factor=1.1)
        + _bidir(30, 1, 4, nodes, road_factor=1.05)
        + _bidir(40, 4, 5, nodes, road_factor=1.05)
    )
    stores = {
        2: WholesaleStoreInfo(1, 2, "WH-NEAR", "Expensive Close WH", dispatch_fee=50.0),
        3: WholesaleStoreInfo(2, 3, "WH-FAR", "Cheaper Further WH", dispatch_fee=15.0),
    }
    inventory = {
        (2, 1): WholesaleStockEntry(2, 1, available_qty=100, unit_price=20.0),
        (3, 1): WholesaleStockEntry(3, 1, available_qty=100, unit_price=10.0),
    }
    network = SupplyNetwork(nodes=nodes, edges=edges, wholesale_stores=stores, inventory=inventory)

    # Under TRAVEL_COST, nearest wholesaler (2) wins
    travel_astar = run_search(
        network,
        SearchCriteria(1, 1, 50, OptimizationMode.TRAVEL_COST, include_return_leg=False),
        AlgorithmName.ASTAR,
    )
    assert travel_astar.selected_wholesale_node_id == 2

    # Under LANDED_COST, cheaper wholesaler (3) wins for both UCS and A*
    landed_criteria = SearchCriteria(1, 1, 50, OptimizationMode.LANDED_COST, include_return_leg=False)
    ucs_landed = run_search(network, landed_criteria, AlgorithmName.UCS)
    astar_landed = run_search(network, landed_criteria, AlgorithmName.ASTAR)

    assert ucs_landed.goal_reached and astar_landed.goal_reached
    assert ucs_landed.selected_wholesale_node_id == 3
    assert astar_landed.selected_wholesale_node_id == 3
    assert astar_landed.total_landed_cost == pytest.approx(ucs_landed.total_landed_cost)
    assert astar_landed.nodes_expanded <= ucs_landed.nodes_expanded

    # Virtual SUPER_GOAL_ID must never leak into any trace or path
    for res in (ucs_landed, astar_landed):
        assert SUPER_GOAL_ID not in res.path_node_ids
        assert SUPER_GOAL_ID not in res.trace.visited_order
        for snap in res.trace.frontier_snapshots:
            assert SUPER_GOAL_ID not in snap.frontier_node_ids
            assert SUPER_GOAL_ID not in snap.closed_node_ids


def test_split_order_multi_leg_restock_and_insufficient_network_failure() -> None:
    """When no single wholesaler has enough stock, split planner chains multi-stop pickups + return."""
    nodes = {
        1: GraphNode(1, "RET-1", "Retail", NodeType.RETAIL, 37.770, -122.420),
        2: GraphNode(2, "WH-A", "Wholesaler A", NodeType.WHOLESALE, 37.770, -122.405),
        3: GraphNode(3, "WH-B", "Wholesaler B", NodeType.WHOLESALE, 37.775, -122.390),
        4: GraphNode(4, "WH-C", "Wholesaler C", NodeType.WHOLESALE, 37.765, -122.385),
    }
    edges = tuple(
        _bidir(10, 1, 2, nodes)
        + _bidir(20, 2, 3, nodes)
        + _bidir(30, 3, 4, nodes)
        + _bidir(40, 4, 1, nodes)
    )
    stores = {
        2: WholesaleStoreInfo(1, 2, "WH-A", "Wholesaler A", dispatch_fee=20.0),
        3: WholesaleStoreInfo(2, 3, "WH-B", "Wholesaler B", dispatch_fee=20.0),
        4: WholesaleStoreInfo(3, 4, "WH-C", "Wholesaler C", dispatch_fee=20.0),
    }
    inventory = {
        (2, 1): WholesaleStockEntry(2, 1, available_qty=40, unit_price=10.0),
        (3, 1): WholesaleStockEntry(3, 1, available_qty=35, unit_price=11.0),
        (4, 1): WholesaleStockEntry(4, 1, available_qty=50, unit_price=12.0),
    }
    network = SupplyNetwork(nodes=nodes, edges=edges, wholesale_stores=stores, inventory=inventory)

    # Disallowing split order fails cleanly when single max stock (50) < requested (100)
    no_split = run_search(
        network,
        SearchCriteria(1, 1, 100, allow_split_order=False),
        AlgorithmName.ASTAR,
    )
    assert no_split.goal_reached is False
    assert no_split.failure_reason == "INSUFFICIENT_SINGLE_SUPPLIER_STOCK"

    # Requesting more than combined network stock (125) fails cleanly
    too_much = run_search(
        network,
        SearchCriteria(1, 1, 200, allow_split_order=True),
        AlgorithmName.ASTAR,
    )
    assert too_much.goal_reached is False
    assert too_much.failure_reason == "INSUFFICIENT_NETWORK_STOCK"

    # Valid split order across all 4 algorithms
    results = compare_all_algorithms(
        network,
        SearchCriteria(1, 1, 100, allow_split_order=True, include_return_leg=True),
    )
    for res in results.values():
        assert res.goal_reached is True
        assert res.is_split_order is True
        pickup_legs = [leg for leg in res.legs if leg.leg_type == LegType.PICKUP]
        return_legs = [leg for leg in res.legs if leg.leg_type == LegType.RETURN]
        assert len(pickup_legs) == 3
        assert len(return_legs) == 1
        assert sum(leg.allocated_quantity for leg in pickup_legs) == 100
        assert res.path_node_ids[0] == 1
        assert res.path_node_ids[-1] == 1
        # Verify allocated quantities never exceed wholesaler capacity
        for leg in pickup_legs:
            assert leg.to_node_id is not None
            assert leg.allocated_quantity <= inventory[(leg.to_node_id, 1)].available_qty


def test_blocked_road_rerouting_and_one_way_return_failure() -> None:
    """Blocked optimal road forces bypass rerouting; one-way isolation triggers NO_RETURN_PATH."""
    open_net = _build_divergence_network(block_optimal_bridge=False)
    blocked_net = _build_divergence_network(block_optimal_bridge=True)
    criteria = SearchCriteria(1, 1, 50, include_return_leg=False)

    open_astar = run_search(open_net, criteria, AlgorithmName.ASTAR)
    blocked_astar = run_search(blocked_net, criteria, AlgorithmName.ASTAR)
    blocked_ucs = run_search(blocked_net, criteria, AlgorithmName.UCS)

    assert open_astar.path_node_ids == (1, 3, 4, 5, 10)
    assert blocked_astar.goal_reached is True
    assert blocked_astar.path_node_ids == (1, 3, 4, 8, 5, 10)
    assert blocked_astar.route_travel_cost > open_astar.route_travel_cost
    assert blocked_astar.route_travel_cost == pytest.approx(blocked_ucs.route_travel_cost)

    # One-way road from Retail(1) -> WH(2) with no return edges
    nodes = {
        1: GraphNode(1, "RET-1", "Retail", NodeType.RETAIL, 37.770, -122.420),
        2: GraphNode(2, "WH-1", "One-Way WH", NodeType.WHOLESALE, 37.770, -122.410),
    }
    one_way_edge = _make_edge(1, 1, 2, nodes, one_way=True)
    one_way_net = SupplyNetwork(
        nodes=nodes,
        edges=(one_way_edge,),
        wholesale_stores={2: WholesaleStoreInfo(1, 2, "WH-1", "One-Way WH")},
        inventory={(2, 1): WholesaleStockEntry(2, 1, 50, 10.0)},
    )

    with_return = run_search(
        one_way_net,
        SearchCriteria(1, 1, 20, include_return_leg=True),
        AlgorithmName.ASTAR,
    )
    assert with_return.goal_reached is False
    assert with_return.failure_reason == "NO_RETURN_PATH"

    no_return = run_search(
        one_way_net,
        SearchCriteria(1, 1, 20, include_return_leg=False),
        AlgorithmName.ASTAR,
    )
    assert no_return.goal_reached is True
    assert no_return.path_node_ids == (1, 2)

    # Fully isolated retail store -> NO_PATH
    blocked_all_net = SupplyNetwork(
        nodes=nodes,
        edges=(_make_edge(1, 1, 2, nodes, blocked=True),),
        wholesale_stores={2: WholesaleStoreInfo(1, 2, "WH-1", "Blocked WH")},
        inventory={(2, 1): WholesaleStockEntry(2, 1, 50, 10.0)},
    )
    no_path = run_search(
        blocked_all_net,
        SearchCriteria(1, 1, 20, include_return_leg=False),
        AlgorithmName.BFS,
    )
    assert no_path.goal_reached is False
    assert no_path.failure_reason == "NO_PATH"


def test_inactive_wholesaler_heuristic_consistency_and_split_landed_cost() -> None:
    """Verify inactive store filtering, heuristic monotonicity, and split LANDED_COST search."""
    from app.ai_engine import SearchLegMode, SupplyProblem

    nodes = {
        1: GraphNode(1, "RET-1", "Retail", NodeType.RETAIL, 37.770, -122.420),
        2: GraphNode(2, "WH-INACTIVE", "Inactive WH", NodeType.WHOLESALE, 37.770, -122.412),
        3: GraphNode(3, "WH-A", "Wholesaler A", NodeType.WHOLESALE, 37.770, -122.404),
        4: GraphNode(4, "WH-B", "Wholesaler B", NodeType.WHOLESALE, 37.772, -122.394),
        5: GraphNode(5, "WH-BLOCKED", "Isolated WH", NodeType.WHOLESALE, 37.765, -122.385),
    }
    edges = tuple(
        _bidir(10, 1, 2, nodes)
        + _bidir(20, 2, 3, nodes)
        + _bidir(30, 3, 4, nodes)
        + _bidir(40, 4, 1, nodes)
        + _bidir(50, 4, 5, nodes, blocked=True)
    )
    stores = {
        2: WholesaleStoreInfo(1, 2, "WH-INACTIVE", "Inactive WH", dispatch_fee=5.0, is_active=False),
        3: WholesaleStoreInfo(2, 3, "WH-A", "Wholesaler A", dispatch_fee=15.0, is_active=True),
        4: WholesaleStoreInfo(3, 4, "WH-B", "Wholesaler B", dispatch_fee=25.0, is_active=True),
        5: WholesaleStoreInfo(4, 5, "WH-BLOCKED", "Isolated WH", dispatch_fee=10.0, is_active=True),
    }
    inventory = {
        (2, 1): WholesaleStockEntry(2, 1, available_qty=500, unit_price=1.0),
        (3, 1): WholesaleStockEntry(3, 1, available_qty=40, unit_price=10.0),
        (4, 1): WholesaleStockEntry(4, 1, available_qty=40, unit_price=12.0),
        (5, 1): WholesaleStockEntry(5, 1, available_qty=40, unit_price=9.0),
    }
    network = SupplyNetwork(nodes=nodes, edges=edges, wholesale_stores=stores, inventory=inventory)

    # Inactive wholesaler (2) must not satisfy single-supplier order of 30 even though stock=500
    criteria_single = SearchCriteria(1, 1, 30, OptimizationMode.LANDED_COST, allow_split_order=False)
    single_res = run_search(network, criteria_single, AlgorithmName.ASTAR)
    assert single_res.goal_reached is True
    assert single_res.selected_wholesale_node_id == 3

    # Verify consistency h(u) <= step_cost(u, v) + h(v) across all edges in both modes
    for mode in (OptimizationMode.TRAVEL_COST, OptimizationMode.LANDED_COST):
        prob = SupplyProblem(
            network,
            SearchCriteria(1, 1, 30, optimization_mode=mode),
            leg_mode=SearchLegMode.SINGLE,
        )
        assert 2 not in prob.eligible_goal_ids
        for edge in network.edges:
            if not edge.is_blocked:
                h_u = prob.heuristic(edge.from_node_id)
                h_v = prob.heuristic(edge.to_node_id)
                assert h_u <= prob.step_cost(edge) + h_v + 1e-9

    # Split order of 75 units succeeds via WH-A (40) + WH-B (35) in LANDED_COST mode
    split_criteria = SearchCriteria(
        1, 1, 75, OptimizationMode.LANDED_COST, allow_split_order=True, include_return_leg=True
    )
    ucs_split = run_search(network, split_criteria, AlgorithmName.UCS)
    astar_split = run_search(network, split_criteria, AlgorithmName.ASTAR)
    assert ucs_split.goal_reached and astar_split.goal_reached
    assert ucs_split.is_split_order and astar_split.is_split_order
    assert astar_split.total_landed_cost == pytest.approx(ucs_split.total_landed_cost)
    assert astar_split.nodes_expanded <= ucs_split.nodes_expanded

    # Requesting 110 units requires blocked WH-BLOCKED (node 5), so split fails on unreachable leg
    unreachable_split = run_search(
        network,
        SearchCriteria(1, 1, 110, OptimizationMode.TRAVEL_COST, allow_split_order=True),
        AlgorithmName.ASTAR,
    )
    assert unreachable_split.goal_reached is False
    assert unreachable_split.failure_reason == "NO_PATH"
