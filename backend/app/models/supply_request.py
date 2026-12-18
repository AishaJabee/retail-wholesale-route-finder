"""SupplyRequest, SearchRun, and SearchRunLeg ORM models with JSONB search traces."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.network import GraphNode
    from app.models.store import Product, Store
    from app.models.user import User


class SupplyRequest(Base):
    __tablename__ = "supply_requests"
    __table_args__ = (
        CheckConstraint("requested_quantity > 0", name="ck_supply_requests_qty_pos"),
        CheckConstraint(
            "optimization_mode IN ('TRAVEL_COST', 'LANDED_COST')",
            name="ck_supply_requests_opt_mode",
        ),
        CheckConstraint(
            "selected_algorithm IN ('BFS', 'DFS', 'UCS', 'ASTAR')",
            name="ck_supply_requests_algorithm",
        ),
        CheckConstraint(
            "status IN ('ROUTED', 'FULFILLED', 'CANCELLED')",
            name="ck_supply_requests_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_code: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    created_by_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )
    retail_store_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("stores.id"),
        nullable=False,
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id"),
        nullable=False,
    )
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    allow_split_order: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("TRUE"),
    )
    include_return_leg: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("TRUE"),
    )
    is_split_order: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("FALSE"),
    )
    optimization_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    selected_algorithm: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_by: Mapped[User] = relationship("User")
    retail_store: Mapped[Store] = relationship("Store")
    product: Mapped[Product] = relationship("Product")
    search_runs: Mapped[list[SearchRun]] = relationship(
        "SearchRun",
        back_populates="supply_request",
        cascade="all, delete-orphan",
        order_by="SearchRun.id",
    )


class SearchRun(Base):
    __tablename__ = "search_runs"
    __table_args__ = (
        CheckConstraint(
            "algorithm IN ('BFS', 'DFS', 'UCS', 'ASTAR')",
            name="ck_search_runs_algorithm",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("supply_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    algorithm: Mapped[str] = mapped_column(String(16), nullable=False)
    optimization_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    goal_reached: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_split_result: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("FALSE"),
    )
    total_hop_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    total_distance_km: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    total_travel_cost: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    total_procurement_cost: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    total_landed_cost: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    total_nodes_expanded: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    max_frontier_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    execution_time_ms: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    supply_request: Mapped[SupplyRequest] = relationship(
        "SupplyRequest",
        back_populates="search_runs",
    )
    legs: Mapped[list[SearchRunLeg]] = relationship(
        "SearchRunLeg",
        back_populates="search_run",
        cascade="all, delete-orphan",
        order_by="SearchRunLeg.leg_order",
    )


class SearchRunLeg(Base):
    __tablename__ = "search_run_legs"
    __table_args__ = (
        CheckConstraint("leg_order >= 1", name="ck_search_run_legs_order_pos"),
        CheckConstraint("leg_type IN ('PICKUP', 'RETURN')", name="ck_search_run_legs_type"),
        CheckConstraint("allocated_quantity >= 0", name="ck_search_run_legs_alloc_nonneg"),
        UniqueConstraint("search_run_id", "leg_order", name="uq_search_run_legs_run_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    search_run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("search_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    leg_order: Mapped[int] = mapped_column(Integer, nullable=False)
    leg_type: Mapped[str] = mapped_column(String(16), nullable=False)
    from_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("graph_nodes.id"),
        nullable=False,
    )
    to_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("graph_nodes.id"),
        nullable=False,
    )
    wholesale_store_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("stores.id"),
        nullable=True,
    )
    allocated_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    unit_price: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    dispatch_fee: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    leg_distance_km: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    leg_travel_cost: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    nodes_expanded: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    path_node_ids_json: Mapped[list[int]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    path_edge_ids_json: Mapped[list[int]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    visited_order_json: Mapped[list[int]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    frontier_snapshots_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    search_run: Mapped[SearchRun] = relationship("SearchRun", back_populates="legs")
    from_node: Mapped[GraphNode] = relationship("GraphNode", foreign_keys=[from_node_id])
    to_node: Mapped[GraphNode] = relationship("GraphNode", foreign_keys=[to_node_id])
    wholesale_store: Mapped[Store | None] = relationship("Store")
