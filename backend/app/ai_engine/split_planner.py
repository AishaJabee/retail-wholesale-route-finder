"""Single-supplier and sequential multi-stop split-order planning."""

from __future__ import annotations

import time
from typing import Callable

from .algorithms import astar, bfs, dfs, ucs
from .models import (
    AlgorithmName,
    FrontierSnapshot,
    LegResult,
    LegSearchOutput,
    LegTrace,
    LegType,
    SearchCriteria,
    SearchLegMode,
    SearchResult,
    SupplyNetwork,
)
from .state_space import SupplyProblem


AlgorithmFn = Callable[[SupplyProblem], LegSearchOutput]

ALGORITHM_RUNNERS: dict[AlgorithmName, AlgorithmFn] = {
    AlgorithmName.BFS: bfs.search,
    AlgorithmName.DFS: dfs.search,
    AlgorithmName.UCS: ucs.search,
    AlgorithmName.ASTAR: astar.search,
}


def _to_leg_result(
    *,
    leg_order: int,
    leg_type: LegType,
    from_node_id: int,
    output: LegSearchOutput,
    network: SupplyNetwork,
    criteria: SearchCriteria,
    allocated_qty: int,
) -> LegResult:
    leg_distance_km = sum(edge.distance_km for edge in output.path_edges)
    leg_travel_cost = sum(edge.distance_km * edge.traffic_multiplier for edge in output.path_edges)
    leg_transit_cost = sum(
        edge.distance_km * edge.traffic_multiplier * criteria.base_cost_per_km + edge.toll_cost
        for edge in output.path_edges
    )

    wholesale_store_id: int | None = None
    unit_price = 0.0
    dispatch_fee = 0.0
    procurement_cost = 0.0

    if leg_type == LegType.PICKUP and output.goal_reached and output.goal_node_id is not None:
        store = network.wholesale_stores[output.goal_node_id]
        wholesale_store_id = store.store_id
        unit_price = network.get_unit_price(output.goal_node_id, criteria.product_id)
        dispatch_fee = network.get_dispatch_fee(output.goal_node_id)
        procurement_cost = allocated_qty * unit_price + dispatch_fee

    return LegResult(
        leg_order=leg_order,
        leg_type=leg_type,
        from_node_id=from_node_id,
        to_node_id=output.goal_node_id,
        wholesale_store_id=wholesale_store_id,
        goal_reached=output.goal_reached,
        allocated_quantity=allocated_qty if output.goal_reached else 0,
        unit_price=unit_price,
        dispatch_fee=dispatch_fee,
        procurement_cost=procurement_cost,
        leg_distance_km=leg_distance_km,
        leg_travel_cost=leg_travel_cost,
        leg_transit_cost=leg_transit_cost,
        hop_count=len(output.path_edge_ids),
        nodes_expanded=output.nodes_expanded,
        max_frontier_size=output.max_frontier_size,
        execution_time_ms=output.execution_time_ms,
        path_node_ids=output.path_node_ids,
        path_edge_ids=output.path_edge_ids,
        trace=output.trace,
    )


def _merge_traces(legs: tuple[LegResult, ...]) -> LegTrace:
    if len(legs) == 1:
        return legs[0].trace

    visited: list[int] = []
    edges: list[int] = []
    snapshots: list[FrontierSnapshot] = []
    for leg in legs:
        visited.extend(leg.trace.visited_order)
        edges.extend(leg.trace.expanded_edges)
        for snap in leg.trace.frontier_snapshots:
            snapshots.append(
                FrontierSnapshot(
                    step=len(snapshots),
                    current_node_id=snap.current_node_id,
                    frontier_node_ids=snap.frontier_node_ids,
                    closed_node_ids=snap.closed_node_ids,
                )
            )
    return LegTrace(
        visited_order=tuple(visited),
        expanded_edges=tuple(edges),
        frontier_snapshots=tuple(snapshots),
    )


def _aggregate_result(
    *,
    algorithm: AlgorithmName,
    criteria: SearchCriteria,
    goal_reached: bool,
    failure_reason: str | None,
    legs: tuple[LegResult, ...],
    fallback_elapsed_ms: float = 0.0,
) -> SearchResult:
    if not legs:
        return SearchResult(
            algorithm=algorithm,
            optimization_mode=criteria.optimization_mode,
            goal_reached=False,
            is_split_order=False,
            failure_reason=failure_reason,
            selected_wholesale_node_id=None,
            selected_wholesale_node_ids=(),
            path_node_ids=(),
            path_edge_ids=(),
            hop_count=0,
            route_distance_km=0.0,
            route_travel_cost=0.0,
            route_transit_cost=0.0,
            procurement_cost=0.0,
            total_landed_cost=0.0,
            nodes_expanded=0,
            max_frontier_size=0,
            execution_time_ms=fallback_elapsed_ms,
            trace=LegTrace(visited_order=(), expanded_edges=(), frontier_snapshots=()),
            legs=(),
        )

    combined_nodes: list[int] = []
    combined_edges: list[int] = []
    selected_wholesale_ids: list[int] = []

    for leg in legs:
        if leg.path_node_ids:
            if not combined_nodes:
                combined_nodes.extend(leg.path_node_ids)
            elif combined_nodes[-1] == leg.path_node_ids[0]:
                combined_nodes.extend(leg.path_node_ids[1:])
            else:
                combined_nodes.extend(leg.path_node_ids)
        combined_edges.extend(leg.path_edge_ids)
        if leg.leg_type == LegType.PICKUP and leg.goal_reached and leg.to_node_id is not None:
            selected_wholesale_ids.append(leg.to_node_id)

    pickup_legs = [leg for leg in legs if leg.leg_type == LegType.PICKUP and leg.goal_reached]
    route_distance = sum(leg.leg_distance_km for leg in legs)
    route_travel = sum(leg.leg_travel_cost for leg in legs)
    route_transit = sum(leg.leg_transit_cost for leg in legs)
    procurement = sum(leg.procurement_cost for leg in legs)

    return SearchResult(
        algorithm=algorithm,
        optimization_mode=criteria.optimization_mode,
        goal_reached=goal_reached,
        is_split_order=len(pickup_legs) > 1,
        failure_reason=failure_reason,
        selected_wholesale_node_id=selected_wholesale_ids[0] if selected_wholesale_ids else None,
        selected_wholesale_node_ids=tuple(selected_wholesale_ids),
        path_node_ids=tuple(combined_nodes),
        path_edge_ids=tuple(combined_edges),
        hop_count=len(combined_edges),
        route_distance_km=route_distance,
        route_travel_cost=route_travel,
        route_transit_cost=route_transit,
        procurement_cost=procurement,
        total_landed_cost=route_transit + procurement,
        nodes_expanded=sum(leg.nodes_expanded for leg in legs),
        max_frontier_size=max((leg.max_frontier_size for leg in legs), default=0),
        execution_time_ms=sum(leg.execution_time_ms for leg in legs),
        trace=_merge_traces(legs),
        legs=legs,
    )


def _append_return_leg(
    *,
    legs: list[LegResult],
    from_node_id: int,
    network: SupplyNetwork,
    criteria: SearchCriteria,
    algo_fn: AlgorithmFn,
) -> bool:
    return_problem = SupplyProblem(
        network,
        criteria,
        initial_node_id=from_node_id,
        leg_mode=SearchLegMode.RETURN,
    )
    ret_output = algo_fn(return_problem)
    legs.append(
        _to_leg_result(
            leg_order=len(legs) + 1,
            leg_type=LegType.RETURN,
            from_node_id=from_node_id,
            output=ret_output,
            network=network,
            criteria=criteria,
            allocated_qty=0,
        )
    )
    return ret_output.goal_reached


def plan_supply_route(
    network: SupplyNetwork,
    criteria: SearchCriteria,
    algorithm: AlgorithmName,
) -> SearchResult:
    """Plan a single-supplier or sequential multi-stop split-order restock route."""
    start_ns = time.perf_counter_ns()
    if criteria.retail_node_id not in network.nodes:
        raise ValueError(f"Unknown retail_node_id {criteria.retail_node_id}")

    algo_fn = ALGORITHM_RUNNERS[algorithm]
    stock_by_node = {
        node_id: network.get_available_qty(node_id, criteria.product_id)
        for node_id in sorted(network.wholesale_stores)
    }
    max_single_stock = max(stock_by_node.values(), default=0)
    total_stock = sum(stock_by_node.values())

    # Case 1: At least one wholesaler can fulfill the entire order alone.
    if max_single_stock >= criteria.requested_qty:
        problem = SupplyProblem(
            network,
            criteria,
            initial_node_id=criteria.retail_node_id,
            leg_mode=SearchLegMode.SINGLE,
            remaining_qty=criteria.requested_qty,
        )
        output = algo_fn(problem)
        legs = [
            _to_leg_result(
                leg_order=1,
                leg_type=LegType.PICKUP,
                from_node_id=criteria.retail_node_id,
                output=output,
                network=network,
                criteria=criteria,
                allocated_qty=criteria.requested_qty if output.goal_reached else 0,
            )
        ]
        if not output.goal_reached or output.goal_node_id is None:
            return _aggregate_result(
                algorithm=algorithm,
                criteria=criteria,
                goal_reached=False,
                failure_reason="NO_PATH",
                legs=tuple(legs),
            )

        if criteria.include_return_leg:
            ret_ok = _append_return_leg(
                legs=legs,
                from_node_id=output.goal_node_id,
                network=network,
                criteria=criteria,
                algo_fn=algo_fn,
            )
            if not ret_ok:
                return _aggregate_result(
                    algorithm=algorithm,
                    criteria=criteria,
                    goal_reached=False,
                    failure_reason="NO_RETURN_PATH",
                    legs=tuple(legs),
                )

        return _aggregate_result(
            algorithm=algorithm,
            criteria=criteria,
            goal_reached=True,
            failure_reason=None,
            legs=tuple(legs),
        )

    # Case 2: No single wholesaler covers requested_qty, and split orders are disallowed.
    if not criteria.allow_split_order:
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0
        reason = (
            "INSUFFICIENT_NETWORK_STOCK"
            if total_stock < criteria.requested_qty
            else "INSUFFICIENT_SINGLE_SUPPLIER_STOCK"
        )
        return _aggregate_result(
            algorithm=algorithm,
            criteria=criteria,
            goal_reached=False,
            failure_reason=reason,
            legs=(),
            fallback_elapsed_ms=elapsed_ms,
        )

    # Case 3: Split order enabled, check network feasibility first.
    if total_stock < criteria.requested_qty:
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0
        return _aggregate_result(
            algorithm=algorithm,
            criteria=criteria,
            goal_reached=False,
            failure_reason="INSUFFICIENT_NETWORK_STOCK",
            legs=(),
            fallback_elapsed_ms=elapsed_ms,
        )

    # Case 4: Sequential multi-stop pickup legs using the exact chosen algorithm.
    virtual_stock = dict(stock_by_node)
    remaining_qty = criteria.requested_qty
    current_node_id = criteria.retail_node_id
    legs: list[LegResult] = []

    while remaining_qty > 0:
        leg_problem = SupplyProblem(
            network,
            criteria,
            initial_node_id=current_node_id,
            leg_mode=SearchLegMode.SPLIT_LEG,
            remaining_qty=remaining_qty,
            stock_overrides=virtual_stock,
        )
        output = algo_fn(leg_problem)
        if not output.goal_reached or output.goal_node_id is None:
            legs.append(
                _to_leg_result(
                    leg_order=len(legs) + 1,
                    leg_type=LegType.PICKUP,
                    from_node_id=current_node_id,
                    output=output,
                    network=network,
                    criteria=criteria,
                    allocated_qty=0,
                )
            )
            return _aggregate_result(
                algorithm=algorithm,
                criteria=criteria,
                goal_reached=False,
                failure_reason="NO_PATH",
                legs=tuple(legs),
            )

        goal_node_id = output.goal_node_id
        alloc = min(remaining_qty, virtual_stock[goal_node_id])
        virtual_stock[goal_node_id] -= alloc
        remaining_qty -= alloc

        legs.append(
            _to_leg_result(
                leg_order=len(legs) + 1,
                leg_type=LegType.PICKUP,
                from_node_id=current_node_id,
                output=output,
                network=network,
                criteria=criteria,
                allocated_qty=alloc,
            )
        )
        current_node_id = goal_node_id

    if criteria.include_return_leg:
        ret_ok = _append_return_leg(
            legs=legs,
            from_node_id=current_node_id,
            network=network,
            criteria=criteria,
            algo_fn=algo_fn,
        )
        if not ret_ok:
            return _aggregate_result(
                algorithm=algorithm,
                criteria=criteria,
                goal_reached=False,
                failure_reason="NO_RETURN_PATH",
                legs=tuple(legs),
            )

    return _aggregate_result(
        algorithm=algorithm,
        criteria=criteria,
        goal_reached=True,
        failure_reason=None,
        legs=tuple(legs),
    )
