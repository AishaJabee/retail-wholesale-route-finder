"""Geographic Haversine distance and admissible multi-goal heuristics for A*."""

from __future__ import annotations

import math
from typing import Iterable, Mapping

from .models import (
    SUPER_GOAL_ID,
    OptimizationMode,
    SearchCriteria,
    SupplyNetwork,
)


EARTH_RADIUS_KM: float = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two geographic coordinates."""
    if lat1 == lat2 and lon1 == lon2:
        return 0.0

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    sin_half_phi = math.sin(d_phi / 2.0)
    sin_half_lambda = math.sin(d_lambda / 2.0)
    a = sin_half_phi * sin_half_phi + math.cos(phi1) * math.cos(phi2) * sin_half_lambda * sin_half_lambda
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def multi_goal_heuristic(
    node_id: int,
    eligible_goal_ids: Iterable[int],
    network: SupplyNetwork,
    criteria: SearchCriteria,
    *,
    remaining_qty: int | None = None,
    is_return_leg: bool = False,
    stock_overrides: Mapping[int, int] | None = None,
) -> float:
    """Compute an admissible and consistent heuristic h(n) toward eligible goals.

    In TRAVEL_COST mode, h(n) is the minimum straight-line Haversine distance (km)
    to any eligible goal node. Because road distance >= Haversine distance and
    traffic_multiplier >= 1.0, h(n) never overestimates remaining travel cost.

    In LANDED_COST mode (pickup legs), h(n) equals:
        min_{g in eligible_goals} (HaversineKm(n, g) * B + P(g, q_alloc(g)))
    where P >= 0 is the terminal procurement edge cost to SUPER_GOAL.
    """
    if node_id == SUPER_GOAL_ID:
        return 0.0

    goals = tuple(eligible_goal_ids)
    if not goals:
        return 0.0

    src = network.nodes.get(node_id)
    if src is None:
        raise ValueError(f"Unknown node_id {node_id} passed to heuristic")

    if is_return_leg:
        best_dist = min(
            haversine_km(
                src.latitude,
                src.longitude,
                network.nodes[g].latitude,
                network.nodes[g].longitude,
            )
            for g in goals
        )
        if criteria.optimization_mode == OptimizationMode.LANDED_COST:
            return best_dist * criteria.base_cost_per_km
        return best_dist

    if criteria.optimization_mode == OptimizationMode.TRAVEL_COST:
        return min(
            haversine_km(
                src.latitude,
                src.longitude,
                network.nodes[g].latitude,
                network.nodes[g].longitude,
            )
            for g in goals
        )

    req_qty = remaining_qty if remaining_qty is not None else criteria.requested_qty
    best_estimate = math.inf
    for goal_id in goals:
        dst = network.nodes[goal_id]
        straight_km = haversine_km(src.latitude, src.longitude, dst.latitude, dst.longitude)
        avail = network.get_available_qty(goal_id, criteria.product_id, stock_overrides)
        alloc_qty = min(req_qty, avail)
        procurement = network.calculate_procurement_cost(goal_id, criteria.product_id, alloc_qty)
        candidate = straight_km * criteria.base_cost_per_km + procurement
        if candidate < best_estimate:
            best_estimate = candidate

    return 0.0 if math.isinf(best_estimate) else best_estimate
