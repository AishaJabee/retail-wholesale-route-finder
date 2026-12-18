"""Shared pure-Python path reconstruction, trace helpers, and priority-queue core."""

from __future__ import annotations

import heapq
import math
import time
from itertools import count
from typing import Iterable

from ..models import (
    SUPER_GOAL_ID,
    FrontierSnapshot,
    GraphEdge,
    LegSearchOutput,
    LegTrace,
)
from ..state_space import SupplyProblem


ParentEntry = tuple[int | None, GraphEdge | None]


def reconstruct_path(
    goal_node_id: int,
    parent_map: dict[int, ParentEntry],
) -> tuple[tuple[int, ...], tuple[int, ...], tuple[GraphEdge, ...]]:
    """Backtrack parent pointers from goal_node_id to start_node_id."""
    node_ids: list[int] = []
    edges: list[GraphEdge] = []
    curr: int | None = goal_node_id

    while curr is not None:
        node_ids.append(curr)
        parent, via_edge = parent_map[curr]
        if via_edge is not None:
            edges.append(via_edge)
        curr = parent

    node_ids.reverse()
    edges.reverse()
    edge_ids = tuple(edge.edge_id for edge in edges)
    return tuple(node_ids), edge_ids, tuple(edges)


def unique_frontier_ids(
    candidates: Iterable[int],
    closed_set: set[int],
) -> tuple[int, ...]:
    """Deduplicate active frontier node IDs while excluding closed and virtual nodes."""
    seen: set[int] = set()
    ordered: list[int] = []
    for node_id in candidates:
        if node_id == SUPER_GOAL_ID or node_id in closed_set or node_id in seen:
            continue
        seen.add(node_id)
        ordered.append(node_id)
    return tuple(ordered)


def record_snapshot(
    snapshots: list[FrontierSnapshot],
    current_node_id: int,
    frontier_ids: tuple[int, ...],
    visited_order: list[int],
    max_frontier_size: int,
) -> int:
    """Append a step snapshot and return updated max_frontier_size."""
    snapshots.append(
        FrontierSnapshot(
            step=len(snapshots),
            current_node_id=current_node_id,
            frontier_node_ids=frontier_ids,
            closed_node_ids=tuple(visited_order),
        )
    )
    return max(max_frontier_size, len(frontier_ids))


def build_leg_output(
    *,
    goal_node_id: int | None,
    parent_map: dict[int, ParentEntry],
    visited_order: list[int],
    expanded_edges: list[int],
    snapshots: list[FrontierSnapshot],
    max_frontier_size: int,
    start_ns: int,
) -> LegSearchOutput:
    """Assemble an immutable LegSearchOutput with elapsed runtime."""
    elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0
    trace = LegTrace(
        visited_order=tuple(visited_order),
        expanded_edges=tuple(expanded_edges),
        frontier_snapshots=tuple(snapshots),
    )

    if goal_node_id is None:
        return LegSearchOutput(
            goal_reached=False,
            goal_node_id=None,
            path_node_ids=(),
            path_edge_ids=(),
            path_edges=(),
            nodes_expanded=len(visited_order),
            max_frontier_size=max_frontier_size,
            execution_time_ms=elapsed_ms,
            trace=trace,
        )

    path_nodes, path_edge_ids, path_edges = reconstruct_path(goal_node_id, parent_map)
    return LegSearchOutput(
        goal_reached=True,
        goal_node_id=goal_node_id,
        path_node_ids=path_nodes,
        path_edge_ids=path_edge_ids,
        path_edges=path_edges,
        nodes_expanded=len(visited_order),
        max_frontier_size=max_frontier_size,
        execution_time_ms=elapsed_ms,
        trace=trace,
    )


def best_first_priority_search(
    problem: SupplyProblem,
    *,
    use_heuristic: bool,
) -> LegSearchOutput:
    """Execute UCS (use_heuristic=False) or A* (use_heuristic=True) on SupplyProblem.

    Both algorithms perform goal checks strictly upon popping from the min-heap
    and support virtual SUPER_GOAL termination in LANDED_COST mode.
    """
    start_ns = time.perf_counter_ns()
    start_id = problem.initial_node_id
    uses_super_goal = problem.uses_virtual_super_goal()

    counter = count()
    start_h = problem.heuristic(start_id) if use_heuristic else 0.0
    # Heap tuple: (f_cost, h_cost, tie_counter, g_cost, node_id, parent_id, via_edge)
    heap: list[tuple[float, float, int, float, int, int | None, GraphEdge | None]] = [
        (start_h, start_h, next(counter), 0.0, start_id, None, None)
    ]
    best_g: dict[int, float] = {start_id: 0.0}
    closed_set: set[int] = set()
    parent_map: dict[int, ParentEntry] = {}

    visited_order: list[int] = []
    expanded_edges: list[int] = []
    snapshots: list[FrontierSnapshot] = []
    max_frontier_size = 1

    while heap:
        _, _, _, g_cost, u, parent_id, via_edge = heapq.heappop(heap)

        if u in closed_set or g_cost > best_g.get(u, math.inf):
            continue

        if u == SUPER_GOAL_ID:
            # parent_id is the optimal wholesale goal node already expanded earlier.
            return build_leg_output(
                goal_node_id=parent_id,
                parent_map=parent_map,
                visited_order=visited_order,
                expanded_edges=expanded_edges,
                snapshots=snapshots,
                max_frontier_size=max_frontier_size,
                start_ns=start_ns,
            )

        closed_set.add(u)
        visited_order.append(u)
        parent_map[u] = (parent_id, via_edge)

        if problem.is_goal(u):
            if not uses_super_goal:
                frontier_ids = unique_frontier_ids((item[4] for item in heap), closed_set)
                max_frontier_size = record_snapshot(
                    snapshots, u, frontier_ids, visited_order, max_frontier_size
                )
                return build_leg_output(
                    goal_node_id=u,
                    parent_map=parent_map,
                    visited_order=visited_order,
                    expanded_edges=expanded_edges,
                    snapshots=snapshots,
                    max_frontier_size=max_frontier_size,
                    start_ns=start_ns,
                )

            # In LANDED_COST mode, push virtual terminal procurement edge to SUPER_GOAL
            # and keep expanding u's road neighbors in case a further wholesaler is cheaper.
            total_landed = g_cost + problem.terminal_cost(u)
            if total_landed < best_g.get(SUPER_GOAL_ID, math.inf):
                best_g[SUPER_GOAL_ID] = total_landed
                heapq.heappush(
                    heap,
                    (total_landed, 0.0, next(counter), total_landed, SUPER_GOAL_ID, u, None),
                )

        for edge in problem.successors(u):
            expanded_edges.append(edge.edge_id)
            v = edge.to_node_id
            if v in closed_set:
                continue
            new_g = g_cost + problem.step_cost(edge)
            if new_g < best_g.get(v, math.inf):
                best_g[v] = new_g
                h_val = problem.heuristic(v) if use_heuristic else 0.0
                heapq.heappush(
                    heap,
                    (new_g + h_val, h_val, next(counter), new_g, v, u, edge),
                )

        frontier_ids = unique_frontier_ids((item[4] for item in heap), closed_set)
        max_frontier_size = record_snapshot(
            snapshots, u, frontier_ids, visited_order, max_frontier_size
        )

    return build_leg_output(
        goal_node_id=None,
        parent_map=parent_map,
        visited_order=visited_order,
        expanded_edges=expanded_edges,
        snapshots=snapshots,
        max_frontier_size=max_frontier_size,
        start_ns=start_ns,
    )
