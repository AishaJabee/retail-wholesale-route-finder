"""Pure-Python immutable domain models for the supply state-space search engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping


BASE_COST_PER_KM: float = 1.50
SUPER_GOAL_ID: int = -1


class NodeType(str, Enum):
    INTERSECTION = "INTERSECTION"
    RETAIL = "RETAIL"
    WHOLESALE = "WHOLESALE"


class OptimizationMode(str, Enum):
    TRAVEL_COST = "TRAVEL_COST"
    LANDED_COST = "LANDED_COST"


class AlgorithmName(str, Enum):
    BFS = "BFS"
    DFS = "DFS"
    UCS = "UCS"
    ASTAR = "ASTAR"


class SearchLegMode(str, Enum):
    SINGLE = "SINGLE"
    SPLIT_LEG = "SPLIT_LEG"
    RETURN = "RETURN"


class LegType(str, Enum):
    PICKUP = "PICKUP"
    RETURN = "RETURN"


@dataclass(frozen=True, slots=True)
class GraphNode:
    """A vertex in the urban road supply graph with geographic and 3D coords."""

    node_id: int
    code: str
    label: str
    node_type: NodeType
    latitude: float
    longitude: float
    x_coord: float = 0.0
    y_coord: float = 0.0
    z_coord: float = 0.0
    zone: str = ""


@dataclass(frozen=True, slots=True)
class GraphEdge:
    """A directed road link connecting two GraphNodes."""

    edge_id: int
    from_node_id: int
    to_node_id: int
    road_name: str
    distance_km: float
    traffic_multiplier: float = 1.0
    toll_cost: float = 0.0
    is_blocked: bool = False
    is_one_way: bool = False

    def __post_init__(self) -> None:
        if self.distance_km <= 0.0:
            raise ValueError(f"Edge {self.edge_id} distance_km must be > 0, got {self.distance_km}")
        if self.traffic_multiplier < 1.0:
            raise ValueError(
                f"Edge {self.edge_id} traffic_multiplier must be >= 1.0, got {self.traffic_multiplier}"
            )
        if self.toll_cost < 0.0:
            raise ValueError(f"Edge {self.edge_id} toll_cost must be >= 0.0, got {self.toll_cost}")


@dataclass(frozen=True, slots=True)
class WholesaleStoreInfo:
    """Metadata for a wholesale store node."""

    store_id: int
    node_id: int
    code: str
    name: str
    dispatch_fee: float = 0.0
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class WholesaleStockEntry:
    """Available wholesale stock and unit price for a (node_id, product_id) pair."""

    node_id: int
    product_id: int
    available_qty: int
    unit_price: float


@dataclass(frozen=True, slots=True)
class SupplyNetwork:
    """Immutable snapshot of road topology, wholesale stores, and inventory."""

    nodes: Mapping[int, GraphNode]
    edges: tuple[GraphEdge, ...]
    wholesale_stores: Mapping[int, WholesaleStoreInfo]
    inventory: Mapping[tuple[int, int], WholesaleStockEntry]
    _adjacency: dict[int, tuple[GraphEdge, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        grouped: dict[int, list[GraphEdge]] = {node_id: [] for node_id in self.nodes}
        for edge in self.edges:
            if edge.from_node_id not in self.nodes or edge.to_node_id not in self.nodes:
                raise ValueError(
                    f"Edge {edge.edge_id} references unknown node ({edge.from_node_id} -> {edge.to_node_id})"
                )
            grouped[edge.from_node_id].append(edge)

        sorted_adj: dict[int, tuple[GraphEdge, ...]] = {}
        for node_id, out_edges in grouped.items():
            out_edges.sort(key=lambda e: (e.to_node_id, e.edge_id))
            sorted_adj[node_id] = tuple(out_edges)
        object.__setattr__(self, "_adjacency", sorted_adj)

    def outgoing_edges(self, node_id: int, include_blocked: bool = False) -> tuple[GraphEdge, ...]:
        """Return deterministically sorted outgoing edges from node_id."""
        edges = self._adjacency.get(node_id, ())
        if include_blocked:
            return edges
        return tuple(edge for edge in edges if not edge.is_blocked)

    def get_available_qty(
        self,
        node_id: int,
        product_id: int,
        stock_overrides: Mapping[int, int] | None = None,
    ) -> int:
        """Return available stock at a wholesale node for product_id."""
        store = self.wholesale_stores.get(node_id)
        if store is None or not store.is_active:
            return 0
        if stock_overrides is not None and node_id in stock_overrides:
            return max(0, stock_overrides[node_id])
        entry = self.inventory.get((node_id, product_id))
        return max(0, entry.available_qty) if entry is not None else 0

    def get_unit_price(self, node_id: int, product_id: int) -> float:
        entry = self.inventory.get((node_id, product_id))
        return entry.unit_price if entry is not None else 0.0

    def get_dispatch_fee(self, node_id: int) -> float:
        store = self.wholesale_stores.get(node_id)
        return store.dispatch_fee if store is not None else 0.0

    def calculate_procurement_cost(self, node_id: int, product_id: int, allocated_qty: int) -> float:
        if allocated_qty <= 0:
            return 0.0
        return allocated_qty * self.get_unit_price(node_id, product_id) + self.get_dispatch_fee(node_id)


@dataclass(frozen=True, slots=True)
class SearchCriteria:
    """User parameters governing a retail restock search."""

    retail_node_id: int
    product_id: int
    requested_qty: int
    optimization_mode: OptimizationMode = OptimizationMode.TRAVEL_COST
    allow_split_order: bool = True
    include_return_leg: bool = True
    base_cost_per_km: float = BASE_COST_PER_KM

    def __post_init__(self) -> None:
        if self.requested_qty <= 0:
            raise ValueError(f"requested_qty must be > 0, got {self.requested_qty}")
        if self.base_cost_per_km <= 0.0:
            raise ValueError(f"base_cost_per_km must be > 0, got {self.base_cost_per_km}")


@dataclass(frozen=True, slots=True)
class FrontierSnapshot:
    """Step-level search state captured for 3D replay visualization."""

    step: int
    current_node_id: int
    frontier_node_ids: tuple[int, ...]
    closed_node_ids: tuple[int, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "step": self.step,
            "current_node_id": self.current_node_id,
            "frontier_node_ids": list(self.frontier_node_ids),
            "closed_node_ids": list(self.closed_node_ids),
        }


@dataclass(frozen=True, slots=True)
class LegTrace:
    """Complete execution trace emitted by a single leg search."""

    visited_order: tuple[int, ...]
    expanded_edges: tuple[int, ...]
    frontier_snapshots: tuple[FrontierSnapshot, ...]


@dataclass(frozen=True, slots=True)
class LegSearchOutput:
    """Low-level output returned by an individual algorithm on one SupplyProblem."""

    goal_reached: bool
    goal_node_id: int | None
    path_node_ids: tuple[int, ...]
    path_edge_ids: tuple[int, ...]
    path_edges: tuple[GraphEdge, ...]
    nodes_expanded: int
    max_frontier_size: int
    execution_time_ms: float
    trace: LegTrace


@dataclass(frozen=True, slots=True)
class LegResult:
    """Complete domain metrics and trace for one pickup or return leg."""

    leg_order: int
    leg_type: LegType
    from_node_id: int
    to_node_id: int | None
    wholesale_store_id: int | None
    goal_reached: bool
    allocated_quantity: int
    unit_price: float
    dispatch_fee: float
    procurement_cost: float
    leg_distance_km: float
    leg_travel_cost: float
    leg_transit_cost: float
    hop_count: int
    nodes_expanded: int
    max_frontier_size: int
    execution_time_ms: float
    path_node_ids: tuple[int, ...]
    path_edge_ids: tuple[int, ...]
    trace: LegTrace


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Aggregated single-supplier or multi-stop split-order AI search result."""

    algorithm: AlgorithmName
    optimization_mode: OptimizationMode
    goal_reached: bool
    is_split_order: bool
    failure_reason: str | None
    selected_wholesale_node_id: int | None
    selected_wholesale_node_ids: tuple[int, ...]
    path_node_ids: tuple[int, ...]
    path_edge_ids: tuple[int, ...]
    hop_count: int
    route_distance_km: float
    route_travel_cost: float
    route_transit_cost: float
    procurement_cost: float
    total_landed_cost: float
    nodes_expanded: int
    max_frontier_size: int
    execution_time_ms: float
    trace: LegTrace
    legs: tuple[LegResult, ...]
