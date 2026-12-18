"""Uniform Cost Search (UCS / Dijkstra) over SupplyProblem."""

from __future__ import annotations

from ..models import LegSearchOutput
from ..state_space import SupplyProblem
from ._common import best_first_priority_search


def search(problem: SupplyProblem) -> LegSearchOutput:
    """Execute Uniform Cost Search minimizing cumulative path cost g(n)."""
    return best_first_priority_search(problem, use_heuristic=False)
