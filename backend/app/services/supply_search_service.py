"""Orchestration service translating PostgreSQL state into AI search execution."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.ai_engine import (
    AlgorithmName,
    GraphEdge as EngineEdge,
    GraphNode as EngineNode,
    NodeType,
    OptimizationMode,
    SearchCriteria,
    SupplyNetwork,
    WholesaleStockEntry,
    WholesaleStoreInfo,
    compare_all_algorithms,
    run_search,
)
from app.models import Store, SupplyRequest, User
from app.repositories.exceptions import EntityNotFoundError
from app.repositories.graph_repo import GraphRepository
from app.repositories.inventory_repo import StoreInventoryRepository
from app.repositories.request_repo import SupplyRequestRepository
from app.schemas.supply import (
    FrontierSnapshotOut,
    SearchRunLegOut,
    SearchRunOut,
    SupplyCompareRequest,
    SupplyRequestOut,
    SupplySearchRequest,
)
from app.services.exceptions import ForbiddenAccessError, ValidationError


def assert_retail_store_access(user: User, retail_store_id: int) -> None:
    """Enforce that RETAIL_MANAGER users only operate on their assigned retail branch."""
    if user.role == "SUPPLY_ADMIN":
        return
    if user.assigned_store_id != retail_store_id:
        raise ForbiddenAccessError(
            "Retail managers can only submit or fulfill requests for their assigned retail store"
        )


def _validate_request_entities(
    db: Session,
    user: User,
    *,
    retail_store_id: int,
    product_id: int,
) -> Store:
    assert_retail_store_access(user, retail_store_id)
    inv_repo = StoreInventoryRepository(db)

    retail_store = inv_repo.get_store_by_id(retail_store_id)
    if retail_store is None:
        raise EntityNotFoundError(f"Retail store {retail_store_id} not found")
    if retail_store.store_type != "RETAIL":
        raise ValidationError(f"Store {retail_store.code} is not a RETAIL store")
    if not retail_store.is_active:
        raise ValidationError(f"Retail store {retail_store.code} is inactive")

    product = inv_repo.get_product_by_id(product_id)
    if product is None:
        raise EntityNotFoundError(f"Product {product_id} not found")

    return retail_store


def build_supply_network_snapshot(db: Session) -> SupplyNetwork:
    """Translate live PostgreSQL graph and wholesale inventory into pure-Python SupplyNetwork."""
    graph_repo = GraphRepository(db)
    inv_repo = StoreInventoryRepository(db)

    db_nodes = graph_repo.list_nodes()
    db_edges = graph_repo.list_edges()
    wholesale_stores = inv_repo.list_stores(store_type="WHOLESALE")
    wholesale_inventory = inv_repo.list_inventory(store_type="WHOLESALE")

    engine_nodes = {
        n.id: EngineNode(
            node_id=n.id,
            code=n.code,
            label=n.label,
            node_type=NodeType(n.node_type),
            latitude=n.latitude,
            longitude=n.longitude,
            x_coord=n.x_coord,
            y_coord=n.y_coord,
            z_coord=n.z_coord,
            zone=n.zone,
        )
        for n in db_nodes
    }

    engine_edges = tuple(
        EngineEdge(
            edge_id=e.id,
            from_node_id=e.from_node_id,
            to_node_id=e.to_node_id,
            road_name=e.road_name,
            distance_km=e.distance_km,
            traffic_multiplier=e.traffic_multiplier,
            toll_cost=e.toll_cost,
            is_blocked=e.is_blocked,
            is_one_way=e.is_one_way,
        )
        for e in db_edges
    )

    stores_by_node = {
        s.node_id: WholesaleStoreInfo(
            store_id=s.id,
            node_id=s.node_id,
            code=s.code,
            name=s.name,
            dispatch_fee=s.base_dispatch_fee,
            is_active=s.is_active,
        )
        for s in wholesale_stores
    }

    inv_map = {
        (inv.store.node_id, inv.product_id): WholesaleStockEntry(
            node_id=inv.store.node_id,
            product_id=inv.product_id,
            available_qty=inv.quantity,
            unit_price=inv.wholesale_unit_price,
        )
        for inv in wholesale_inventory
    }

    return SupplyNetwork(
        nodes=engine_nodes,
        edges=engine_edges,
        wholesale_stores=stores_by_node,
        inventory=inv_map,
    )


def serialize_supply_request(req: SupplyRequest) -> SupplyRequestOut:
    """Convert hydrated SupplyRequest ORM hierarchy into API response DTO."""
    runs_out: list[SearchRunOut] = []
    for run in req.search_runs:
        legs_out: list[SearchRunLegOut] = []
        for leg in run.legs:
            snapshots_out = [
                FrontierSnapshotOut(
                    step=snap["step"],
                    current_node_id=snap["current_node_id"],
                    frontier_node_ids=list(snap["frontier_node_ids"]),
                    closed_node_ids=list(snap["closed_node_ids"]),
                )
                for snap in leg.frontier_snapshots_json
            ]
            legs_out.append(
                SearchRunLegOut(
                    id=leg.id,
                    leg_order=leg.leg_order,
                    leg_type=leg.leg_type,  # type: ignore[arg-type]
                    from_node_id=leg.from_node_id,
                    to_node_id=leg.to_node_id,
                    wholesale_store_id=leg.wholesale_store_id,
                    wholesale_store_code=leg.wholesale_store.code if leg.wholesale_store else None,
                    wholesale_store_name=leg.wholesale_store.name if leg.wholesale_store else None,
                    allocated_quantity=leg.allocated_quantity,
                    unit_price=leg.unit_price,
                    dispatch_fee=leg.dispatch_fee,
                    leg_distance_km=leg.leg_distance_km,
                    leg_travel_cost=leg.leg_travel_cost,
                    nodes_expanded=leg.nodes_expanded,
                    path_node_ids=list(leg.path_node_ids_json),
                    path_edge_ids=list(leg.path_edge_ids_json),
                    visited_order=list(leg.visited_order_json),
                    frontier_snapshots=snapshots_out,
                )
            )
        runs_out.append(
            SearchRunOut(
                id=run.id,
                algorithm=run.algorithm,  # type: ignore[arg-type]
                optimization_mode=run.optimization_mode,  # type: ignore[arg-type]
                goal_reached=run.goal_reached,
                failure_reason=run.failure_reason,
                is_split_result=run.is_split_result,
                total_hop_count=run.total_hop_count,
                total_distance_km=run.total_distance_km,
                total_travel_cost=run.total_travel_cost,
                total_procurement_cost=run.total_procurement_cost,
                total_landed_cost=run.total_landed_cost,
                total_nodes_expanded=run.total_nodes_expanded,
                max_frontier_size=run.max_frontier_size,
                execution_time_ms=run.execution_time_ms,
                created_at=run.created_at,
                legs=legs_out,
            )
        )

    return SupplyRequestOut(
        id=req.id,
        request_code=req.request_code,
        created_by_user_id=req.created_by_user_id,
        created_by_email=req.created_by.email,
        retail_store_id=req.retail_store_id,
        retail_store_code=req.retail_store.code,
        retail_store_name=req.retail_store.name,
        retail_node_id=req.retail_store.node_id,
        product_id=req.product_id,
        product_sku=req.product.sku,
        product_name=req.product.name,
        product_unit=req.product.unit,
        requested_quantity=req.requested_quantity,
        allow_split_order=req.allow_split_order,
        include_return_leg=req.include_return_leg,
        is_split_order=req.is_split_order,
        optimization_mode=req.optimization_mode,  # type: ignore[arg-type]
        selected_algorithm=req.selected_algorithm,  # type: ignore[arg-type]
        status=req.status,  # type: ignore[arg-type]
        created_at=req.created_at,
        fulfilled_at=req.fulfilled_at,
        search_runs=runs_out,
    )


def execute_single_search(
    db: Session,
    user: User,
    payload: SupplySearchRequest,
) -> SupplyRequestOut:
    """Execute one AI algorithm against live PostgreSQL topology/stock and persist trace."""
    retail_store = _validate_request_entities(
        db,
        user,
        retail_store_id=payload.retail_store_id,
        product_id=payload.product_id,
    )
    network = build_supply_network_snapshot(db)
    criteria = SearchCriteria(
        retail_node_id=retail_store.node_id,
        product_id=payload.product_id,
        requested_qty=payload.requested_quantity,
        optimization_mode=OptimizationMode(payload.optimization_mode),
        allow_split_order=payload.allow_split_order,
        include_return_leg=payload.include_return_leg,
    )

    result = run_search(network, criteria, AlgorithmName(payload.algorithm))
    persisted = SupplyRequestRepository(db).create_with_search_runs(
        created_by_user_id=user.id,
        retail_store_id=retail_store.id,
        product_id=payload.product_id,
        requested_quantity=payload.requested_quantity,
        allow_split_order=payload.allow_split_order,
        include_return_leg=payload.include_return_leg,
        optimization_mode=payload.optimization_mode,
        selected_algorithm=payload.algorithm,
        results=[result],
    )
    return serialize_supply_request(persisted)


def execute_compare_search(
    db: Session,
    user: User,
    payload: SupplyCompareRequest,
) -> SupplyRequestOut:
    """Execute BFS, DFS, UCS, and A* identically against live PostgreSQL state and persist all 4."""
    retail_store = _validate_request_entities(
        db,
        user,
        retail_store_id=payload.retail_store_id,
        product_id=payload.product_id,
    )
    network = build_supply_network_snapshot(db)
    criteria = SearchCriteria(
        retail_node_id=retail_store.node_id,
        product_id=payload.product_id,
        requested_qty=payload.requested_quantity,
        optimization_mode=OptimizationMode(payload.optimization_mode),
        allow_split_order=payload.allow_split_order,
        include_return_leg=payload.include_return_leg,
    )

    results_by_algo = compare_all_algorithms(network, criteria)
    persisted = SupplyRequestRepository(db).create_with_search_runs(
        created_by_user_id=user.id,
        retail_store_id=retail_store.id,
        product_id=payload.product_id,
        requested_quantity=payload.requested_quantity,
        allow_split_order=payload.allow_split_order,
        include_return_leg=payload.include_return_leg,
        optimization_mode=payload.optimization_mode,
        selected_algorithm=payload.selected_algorithm,
        results=list(results_by_algo.values()),
    )
    return serialize_supply_request(persisted)
