"""Urban road network node and directed edge ORM models."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Double,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.store import Store


class GraphNode(Base):
    __tablename__ = "graph_nodes"
    __table_args__ = (
        CheckConstraint(
            "node_type IN ('INTERSECTION', 'RETAIL', 'WHOLESALE')",
            name="ck_graph_nodes_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    node_type: Mapped[str] = mapped_column(String(24), nullable=False)
    latitude: Mapped[float] = mapped_column(Double, nullable=False)
    longitude: Mapped[float] = mapped_column(Double, nullable=False)
    x_coord: Mapped[float] = mapped_column(Double, nullable=False)
    y_coord: Mapped[float] = mapped_column(Double, nullable=False, default=0.0, server_default=text("0.0"))
    z_coord: Mapped[float] = mapped_column(Double, nullable=False)
    zone: Mapped[str] = mapped_column(String(64), nullable=False)

    store: Mapped[Store | None] = relationship("Store", back_populates="node", uselist=False)
    outgoing_edges: Mapped[list[GraphEdge]] = relationship(
        "GraphEdge",
        foreign_keys="GraphEdge.from_node_id",
        back_populates="from_node",
        cascade="all, delete-orphan",
    )


class GraphEdge(Base):
    __tablename__ = "graph_edges"
    __table_args__ = (
        CheckConstraint("distance_km > 0", name="ck_graph_edges_distance_pos"),
        CheckConstraint("traffic_multiplier >= 1.0", name="ck_graph_edges_traffic_min"),
        CheckConstraint("toll_cost >= 0.0", name="ck_graph_edges_toll_nonneg"),
        CheckConstraint("from_node_id <> to_node_id", name="ck_graph_edges_no_self_loop"),
        UniqueConstraint("from_node_id", "to_node_id", name="uq_graph_edges_from_to"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("graph_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    to_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("graph_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    road_name: Mapped[str] = mapped_column(String(120), nullable=False)
    distance_km: Mapped[float] = mapped_column(Double, nullable=False)
    traffic_multiplier: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=1.0,
        server_default=text("1.0"),
    )
    toll_cost: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    is_blocked: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("FALSE"),
    )
    is_one_way: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("FALSE"),
    )

    from_node: Mapped[GraphNode] = relationship(
        "GraphNode",
        foreign_keys=[from_node_id],
        back_populates="outgoing_edges",
    )
    to_node: Mapped[GraphNode] = relationship("GraphNode", foreign_keys=[to_node_id])
