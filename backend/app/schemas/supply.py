"""Pydantic v2 schemas for AI supply searches, multi-leg traces, and request history."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


AlgorithmLiteral = Literal["BFS", "DFS", "UCS", "ASTAR"]
OptimizationLiteral = Literal["TRAVEL_COST", "LANDED_COST"]


class SupplySearchRequest(BaseModel):
    retail_store_id: int
    product_id: int
    requested_quantity: int = Field(gt=0, le=100_000)
    optimization_mode: OptimizationLiteral = "TRAVEL_COST"
    algorithm: AlgorithmLiteral = "ASTAR"
    allow_split_order: bool = True
    include_return_leg: bool = True


class SupplyCompareRequest(BaseModel):
    retail_store_id: int
    product_id: int
    requested_quantity: int = Field(gt=0, le=100_000)
    optimization_mode: OptimizationLiteral = "TRAVEL_COST"
    selected_algorithm: AlgorithmLiteral = "ASTAR"
    allow_split_order: bool = True
    include_return_leg: bool = True


class FrontierSnapshotOut(BaseModel):
    step: int
    current_node_id: int
    frontier_node_ids: list[int]
    closed_node_ids: list[int]


class SearchRunLegOut(BaseModel):
    id: int
    leg_order: int
    leg_type: Literal["PICKUP", "RETURN"]
    from_node_id: int
    to_node_id: int
    wholesale_store_id: int | None
    wholesale_store_code: str | None = None
    wholesale_store_name: str | None = None
    allocated_quantity: int
    unit_price: float
    dispatch_fee: float
    leg_distance_km: float
    leg_travel_cost: float
    nodes_expanded: int
    path_node_ids: list[int]
    path_edge_ids: list[int]
    visited_order: list[int]
    frontier_snapshots: list[FrontierSnapshotOut]


class SearchRunOut(BaseModel):
    id: int
    algorithm: AlgorithmLiteral
    optimization_mode: OptimizationLiteral
    goal_reached: bool
    failure_reason: str | None
    is_split_result: bool
    total_hop_count: int
    total_distance_km: float
    total_travel_cost: float
    total_procurement_cost: float
    total_landed_cost: float
    total_nodes_expanded: int
    max_frontier_size: int
    execution_time_ms: float
    created_at: datetime
    legs: list[SearchRunLegOut]


class SupplyRequestOut(BaseModel):
    id: int
    request_code: str
    created_by_user_id: int
    created_by_email: str
    retail_store_id: int
    retail_store_code: str
    retail_store_name: str
    retail_node_id: int
    product_id: int
    product_sku: str
    product_name: str
    product_unit: str
    requested_quantity: int
    allow_split_order: bool
    include_return_leg: bool
    is_split_order: bool
    optimization_mode: OptimizationLiteral
    selected_algorithm: AlgorithmLiteral
    status: Literal["ROUTED", "FULFILLED", "CANCELLED"]
    created_at: datetime
    fulfilled_at: datetime | None
    search_runs: list[SearchRunOut]
