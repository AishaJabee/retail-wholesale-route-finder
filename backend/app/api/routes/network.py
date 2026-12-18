"""3D network topology and live road disruption simulation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_supply_admin
from app.db.session import get_db
from app.models import User
from app.repositories.graph_repo import GraphRepository
from app.repositories.inventory_repo import StoreInventoryRepository
from app.schemas.network import (
    EdgeUpdateRequest,
    GraphEdgeOut,
    GraphNodeOut,
    NetworkTopologyOut,
    ResetConditionsOut,
)


router = APIRouter(prefix="/api/network", tags=["3D Network Simulation"])


@router.get("", response_model=NetworkTopologyOut)
def get_network_topology(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NetworkTopologyOut:
    graph_repo = GraphRepository(db)
    stores_by_node = {s.node_id: s for s in StoreInventoryRepository(db).list_stores()}

    nodes_out: list[GraphNodeOut] = []
    for node in graph_repo.list_nodes():
        store = stores_by_node.get(node.id)
        nodes_out.append(
            GraphNodeOut(
                id=node.id,
                code=node.code,
                label=node.label,
                node_type=node.node_type,
                latitude=node.latitude,
                longitude=node.longitude,
                x_coord=node.x_coord,
                y_coord=node.y_coord,
                z_coord=node.z_coord,
                zone=node.zone,
                store_id=store.id if store else None,
                store_code=store.code if store else None,
                store_name=store.name if store else None,
                base_dispatch_fee=store.base_dispatch_fee if store else None,
                store_is_active=store.is_active if store else None,
            )
        )

    edges_out = [GraphEdgeOut.model_validate(e) for e in graph_repo.list_edges()]
    return NetworkTopologyOut(nodes=nodes_out, edges=edges_out)


@router.patch("/edges/{edge_id}", response_model=GraphEdgeOut)
def update_edge_conditions(
    edge_id: int,
    payload: EdgeUpdateRequest,
    _: User = Depends(require_supply_admin),
    db: Session = Depends(get_db),
) -> GraphEdgeOut:
    updated = GraphRepository(db).update_edge_conditions(
        edge_id,
        is_blocked=payload.is_blocked,
        traffic_multiplier=payload.traffic_multiplier,
    )
    return GraphEdgeOut.model_validate(updated)


@router.post("/reset-conditions", response_model=ResetConditionsOut)
def reset_network_conditions(
    _: User = Depends(require_supply_admin),
    db: Session = Depends(get_db),
) -> ResetConditionsOut:
    count = GraphRepository(db).reset_edge_conditions()
    return ResetConditionsOut(
        reset_edges_count=count,
        message=f"Restored {count} road segment(s) to baseline traffic and unblocked state",
    )
