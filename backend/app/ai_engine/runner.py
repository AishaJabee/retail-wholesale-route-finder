"""Public runner entrypoints for executing and comparing all 4 AI search algorithms."""

from __future__ import annotations

from .models import AlgorithmName, SearchCriteria, SearchResult, SupplyNetwork
from .split_planner import plan_supply_route


def run_search(
    network: SupplyNetwork,
    criteria: SearchCriteria,
    algorithm: AlgorithmName,
) -> SearchResult:
    """Execute a single search algorithm on SupplyNetwork for the given SearchCriteria."""
    return plan_supply_route(network, criteria, algorithm)


def compare_all_algorithms(
    network: SupplyNetwork,
    criteria: SearchCriteria,
) -> dict[AlgorithmName, SearchResult]:
    """Run BFS, DFS, UCS, and A* identically on the same SupplyNetwork snapshot."""
    return {
        algorithm: plan_supply_route(network, criteria, algorithm)
        for algorithm in (
            AlgorithmName.BFS,
            AlgorithmName.DFS,
            AlgorithmName.UCS,
            AlgorithmName.ASTAR,
        )
    }
