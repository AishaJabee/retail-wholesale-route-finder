"""Breadth-First Search (BFS) over SupplyProblem."""

from __future__ import annotations

import time
from collections import deque

from ..models import FrontierSnapshot, GraphEdge, LegSearchOutput
from ..state_space import SupplyProblem
from ._common import ParentEntry, build_leg_output, record_snapshot


def search(problem: SupplyProblem) -> LegSearchOutput:
    """Execute Breadth-First Search (FIFO queue) finding the minimum-hop path."""
    start_ns = time.perf_counter_ns()
    start_id = problem.initial_node_id

    queue: deque[tuple[int, int | None, GraphEdge | None]] = deque([(start_id, None, None)])
    enqueued: set[int] = {start_id}
    parent_map: dict[int, ParentEntry] = {}

    visited_order: list[int] = []
    expanded_edges: list[int] = []
    snapshots: list[FrontierSnapshot] = []
    max_frontier_size = 1

    while queue:
        u, parent_id, via_edge = queue.popleft()
        visited_order.append(u)
        parent_map[u] = (parent_id, via_edge)

        if problem.is_goal(u):
            frontier_ids = tuple(item[0] for item in queue)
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

        for edge in problem.successors(u):
            expanded_edges.append(edge.edge_id)
            v = edge.to_node_id
            if v not in enqueued:
                enqueued.add(v)
                queue.append((v, u, edge))

        frontier_ids = tuple(item[0] for item in queue)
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
