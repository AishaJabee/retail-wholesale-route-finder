"""Graph topology repository for nodes, directed edges, and live disruption updates."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.db.seed import BASELINE_EDGE_CONDITIONS
from app.models import GraphEdge, GraphNode
from app.repositories.exceptions import EntityNotFoundError


class GraphRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_nodes(self) -> list[GraphNode]:
        return list(self.db.scalars(select(GraphNode).order_by(GraphNode.id)).all())

    def list_edges(self) -> list[GraphEdge]:
        return list(self.db.scalars(select(GraphEdge).order_by(GraphEdge.id)).all())

    def get_edge_by_id(self, edge_id: int) -> GraphEdge | None:
        return self.db.get(GraphEdge, edge_id)

    def update_edge_conditions(
        self,
        edge_id: int,
        *,
        is_blocked: bool | None = None,
        traffic_multiplier: float | None = None,
    ) -> GraphEdge:
        edge = self.db.get(GraphEdge, edge_id)
        if edge is None:
            raise EntityNotFoundError(f"GraphEdge {edge_id} not found")

        if is_blocked is not None:
            edge.is_blocked = is_blocked
        if traffic_multiplier is not None:
            edge.traffic_multiplier = traffic_multiplier

        self.db.commit()
        self.db.refresh(edge)
        return edge

    def reset_edge_conditions(self) -> int:
        """Restore all edges to unblocked baseline traffic conditions."""
        src_node = aliased(GraphNode)
        dst_node = aliased(GraphNode)
        rows = self.db.execute(
            select(GraphEdge, src_node.code, dst_node.code)
            .join(src_node, GraphEdge.from_node_id == src_node.id)
            .join(dst_node, GraphEdge.to_node_id == dst_node.id)
        ).all()

        updated_count = 0
        for edge, src_code, dst_code in rows:
            baseline_traffic, baseline_blocked = BASELINE_EDGE_CONDITIONS.get(
                (src_code, dst_code), (1.0, False)
            )
            if (
                edge.traffic_multiplier != baseline_traffic
                or edge.is_blocked != baseline_blocked
            ):
                edge.traffic_multiplier = baseline_traffic
                edge.is_blocked = baseline_blocked
                updated_count += 1

        self.db.commit()
        return updated_count
