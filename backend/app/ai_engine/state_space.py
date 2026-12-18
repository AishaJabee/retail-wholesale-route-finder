"""Shared state-space problem definition operated on by BFS, DFS, UCS, and A*."""

from __future__ import annotations

from typing import Mapping

from .heuristics import multi_goal_heuristic
from .models import (
    GraphEdge,
    OptimizationMode,
    SearchCriteria,
    SearchLegMode,
    SupplyNetwork,
)


class SupplyProblem:
    """State-space formulation for a single restock leg (or return leg)."""

    def __init__(
        self,
        network: SupplyNetwork,
        criteria: SearchCriteria,
        *,
        initial_node_id: int | None = None,
        leg_mode: SearchLegMode = SearchLegMode.SINGLE,
        remaining_qty: int | None = None,
        stock_overrides: Mapping[int, int] | None = None,
    ) -> None:
        self.network = network
        self.criteria = criteria
        self.initial_node_id = (
            initial_node_id if initial_node_id is not None else criteria.retail_node_id
        )
        if self.initial_node_id not in network.nodes:
            raise ValueError(f"Unknown initial_node_id {self.initial_node_id}")

        self.leg_mode = leg_mode
        self.effective_qty = remaining_qty if remaining_qty is not None else criteria.requested_qty
        if self.effective_qty <= 0 and leg_mode != SearchLegMode.RETURN:
            raise ValueError(f"effective_qty must be > 0 for pickup leg, got {self.effective_qty}")

        self.stock_overrides = dict(stock_overrides) if stock_overrides is not None else None
        self.sorted_eligible_goal_ids = self._compute_eligible_goals()
        self.eligible_goal_ids = frozenset(self.sorted_eligible_goal_ids)

    def _compute_eligible_goals(self) -> tuple[int, ...]:
        if self.leg_mode == SearchLegMode.RETURN:
            if self.criteria.retail_node_id not in self.network.nodes:
                return ()
            return (self.criteria.retail_node_id,)

        eligible: list[int] = []
        for node_id in sorted(self.network.wholesale_stores):
            avail = self.network.get_available_qty(
                node_id,
                self.criteria.product_id,
                self.stock_overrides,
            )
            if self.leg_mode == SearchLegMode.SINGLE:
                if avail >= self.effective_qty:
                    eligible.append(node_id)
            else:  # SearchLegMode.SPLIT_LEG
                if avail > 0:
                    eligible.append(node_id)
        return tuple(eligible)

    def is_goal(self, node_id: int) -> bool:
        """True iff node_id satisfies this leg's goal predicate."""
        return node_id in self.eligible_goal_ids

    def successors(self, node_id: int) -> tuple[GraphEdge, ...]:
        """Deterministic unblocked outgoing edges ordered by (to_node_id, edge_id)."""
        return self.network.outgoing_edges(node_id, include_blocked=False)

    def step_cost(self, edge: GraphEdge) -> float:
        """Objective edge transition cost under the selected optimization mode."""
        if self.criteria.optimization_mode == OptimizationMode.TRAVEL_COST:
            return edge.distance_km * edge.traffic_multiplier
        return edge.distance_km * edge.traffic_multiplier * self.criteria.base_cost_per_km + edge.toll_cost

    def uses_virtual_super_goal(self) -> bool:
        """True when UCS/A* must defer goal termination via virtual SUPER_GOAL."""
        return (
            self.criteria.optimization_mode == OptimizationMode.LANDED_COST
            and self.leg_mode != SearchLegMode.RETURN
        )

    def allocated_qty_at(self, goal_node_id: int) -> int:
        """Units allocated if this leg terminates at goal_node_id."""
        if self.leg_mode == SearchLegMode.RETURN:
            return 0
        avail = self.network.get_available_qty(
            goal_node_id,
            self.criteria.product_id,
            self.stock_overrides,
        )
        return min(self.effective_qty, avail)

    def terminal_cost(self, goal_node_id: int) -> float:
        """Terminal procurement edge cost from goal_node_id to SUPER_GOAL in LANDED_COST mode."""
        if not self.uses_virtual_super_goal():
            return 0.0
        alloc_qty = self.allocated_qty_at(goal_node_id)
        return self.network.calculate_procurement_cost(
            goal_node_id,
            self.criteria.product_id,
            alloc_qty,
        )

    def heuristic(self, node_id: int) -> float:
        """Admissible & consistent heuristic h(n) to the nearest eligible goal."""
        return multi_goal_heuristic(
            node_id,
            self.sorted_eligible_goal_ids,
            self.network,
            self.criteria,
            remaining_qty=self.effective_qty,
            is_return_leg=(self.leg_mode == SearchLegMode.RETURN),
            stock_overrides=self.stock_overrides,
        )
