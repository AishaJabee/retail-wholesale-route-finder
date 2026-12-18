"""Pure-Python AI State-Space Search Engine (zero FastAPI/SQLAlchemy dependencies)."""

from .heuristics import haversine_km, multi_goal_heuristic
from .models import (
    BASE_COST_PER_KM,
    AlgorithmName,
    FrontierSnapshot,
    GraphEdge,
    GraphNode,
    LegResult,
    LegSearchOutput,
    LegTrace,
    LegType,
    NodeType,
    OptimizationMode,
    SearchCriteria,
    SearchLegMode,
    SearchResult,
    SupplyNetwork,
    WholesaleStockEntry,
    WholesaleStoreInfo,
)
from .runner import compare_all_algorithms, run_search
from .state_space import SupplyProblem

__all__ = [
    "AlgorithmName",
    "BASE_COST_PER_KM",
    "FrontierSnapshot",
    "GraphEdge",
    "GraphNode",
    "LegResult",
    "LegSearchOutput",
    "LegTrace",
    "LegType",
    "NodeType",
    "OptimizationMode",
    "SearchCriteria",
    "SearchLegMode",
    "SearchResult",
    "SupplyNetwork",
    "SupplyProblem",
    "WholesaleStockEntry",
    "WholesaleStoreInfo",
    "compare_all_algorithms",
    "haversine_km",
    "multi_goal_heuristic",
    "run_search",
]
