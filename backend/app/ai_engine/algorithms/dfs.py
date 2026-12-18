"""Iterative Depth-First Search (DFS) over SupplyProblem with cycle protection."""

from __future__ import annotations

import time

from ..models import FrontierSnapshot, GraphEdge, LegSearchOutput
from ..state_space import SupplyProblem
from ._common import ParentEntry, build_leg_output, record_snapshot, unique_frontier_ids


def search(problem: SupplyProblem) -> LegSearchOutput:
    """Execute iterative Depth-First Search (LIFO stack) on finite graphs."""
    start_ns = time.perf_counter_ns()
    start_id = problem.initial_node_id

    stack: list[tuple[int, int | None, GraphEdge | None]] = [(start_id, None, None)]
    closed_set: set[int] = set()
    parent_map: dict[int, ParentEntry] = {}

    visited_order: list[int] = []
    expanded_edges: list[int] = []
    snapshots: list[FrontierSnapshot] = []
    max_frontier_size = 1

    while stack:
        u, parent_id, via_edge = stack.pop()
        if u in closed_set:
            continue

        closed_set.add(u)
        visited_order.append(u)
        parent_map[u] = (parent_id, via_edge)

        if problem.is_goal(u):
            frontier_ids = unique_frontier_ids((item[0] for item in reversed(stack)), closed_set)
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

        succs = problem.successors(u)
        for edge in succs:
            expanded_edges.append(edge.edge_id)

        # Push in reverse sorted order so the lowest to_node_id is popped first.
        for edge in reversed(succs):
            if edge.to_node_id not in closed_set:
                stack.append((edge.to_node_id, u, edge))

        frontier_ids = unique_frontier_ids((item[0] for item in reversed(stack)), closed_set)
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
