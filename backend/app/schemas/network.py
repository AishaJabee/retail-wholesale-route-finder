"""Pydantic v2 schemas for 3D road network nodes, edges, and traffic disruptions."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class GraphNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    label: str
    node_type: str
    latitude: float
    longitude: float
    x_coord: float
    y_coord: float
    z_coord: float
    zone: str
    store_id: int | None = None
    store_code: str | None = None
    store_name: str | None = None
    base_dispatch_fee: float | None = None
    store_is_active: bool | None = None


class GraphEdgeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_node_id: int
    to_node_id: int
    road_name: str
    distance_km: float
    traffic_multiplier: float
    toll_cost: float
    is_blocked: bool
    is_one_way: bool


class NetworkTopologyOut(BaseModel):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]


class EdgeUpdateRequest(BaseModel):
    is_blocked: bool | None = None
    traffic_multiplier: float | None = Field(default=None, ge=1.0, le=10.0)


class ResetConditionsOut(BaseModel):
    reset_edges_count: int
    message: str
