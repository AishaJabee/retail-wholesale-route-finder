"""A* Search over SupplyProblem using admissible Haversine multi-goal heuristics."""

from __future__ import annotations

from ..models import LegSearchOutput
from ..state_space import SupplyProblem
from ._common import best_first_priority_search


def search(problem: SupplyProblem) -> LegSearchOutput:
    """Execute A* Search minimizing f(n) = g(n) + h(n) with goal check on pop."""
    return best_first_priority_search(problem, use_heuristic=True)
