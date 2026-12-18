"""PostgreSQL repository, seeding, constraint, and atomic fulfillment tests."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai_engine import AlgorithmName, OptimizationMode, SearchCriteria, compare_all_algorithms
from app.db.seed import seed_database
from app.models import GraphEdge, GraphNode, Inventory, Product, Store, User
from app.repositories.exceptions import StateConflictError
from app.repositories.inventory_repo import StoreInventoryRepository
from app.repositories.request_repo import SupplyRequestRepository
from app.services.supply_search_service import build_supply_network_snapshot


def test_seed_is_idempotent_and_meets_topology_requirements(db_session: Session) -> None:
    """Running seed_database twice creates exact counts without duplicating rows."""
    seed_database(db_session)

    node_count = db_session.scalar(select(func.count(GraphNode.id)))
    edge_count = db_session.scalar(select(func.count(GraphEdge.id)))
    store_count = db_session.scalar(select(func.count(Store.id)))
    product_count = db_session.scalar(select(func.count(Product.id)))
    user_count = db_session.scalar(select(func.count(User.id)))

    assert node_count == 32
    assert edge_count == 64
    assert store_count == 9
    assert product_count == 12
    assert user_count == 2


def test_seeded_city_network_produces_meaningful_algorithm_divergence(db_session: Session) -> None:
    """Verify BFS, DFS, UCS, and A* behave distinctly on the seeded 32-node PostgreSQL graph."""
    network = build_supply_network_snapshot(db_session)
    ret_dt = db_session.scalar(select(Store).where(Store.code == "RET-DT"))
    cold_brew = db_session.scalar(select(Product).where(Product.sku == "SKU-BEV-001"))
    assert ret_dt is not None and cold_brew is not None

    criteria = SearchCriteria(
        retail_node_id=ret_dt.node_id,
        product_id=cold_brew.id,
        requested_qty=50,
        optimization_mode=OptimizationMode.TRAVEL_COST,
        allow_split_order=False,
        include_return_leg=False,
    )
    results = compare_all_algorithms(network, criteria)

    bfs_res = results[AlgorithmName.BFS]
    dfs_res = results[AlgorithmName.DFS]
    ucs_res = results[AlgorithmName.UCS]
    astar_res = results[AlgorithmName.ASTAR]

    assert all(r.goal_reached for r in results.values())
    assert bfs_res.hop_count < ucs_res.hop_count
    assert bfs_res.route_travel_cost > ucs_res.route_travel_cost
    assert dfs_res.route_travel_cost > ucs_res.route_travel_cost
    assert astar_res.route_travel_cost == pytest.approx(ucs_res.route_travel_cost)
    assert astar_res.nodes_expanded < ucs_res.nodes_expanded


def test_inventory_non_negative_check_constraint(db_session: Session) -> None:
    """PostgreSQL CHECK constraint rejects negative inventory quantities."""
    inv = db_session.scalar(select(Inventory).limit(1))
    assert inv is not None
    inv.quantity = -1
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_atomic_fulfillment_and_rollback_on_insufficient_stock(db_session: Session) -> None:
    """Atomic fulfillment updates balances; insufficient stock rolls back completely."""
    ret_dt = db_session.scalar(select(Store).where(Store.code == "RET-DT"))
    oat_milk = db_session.scalar(select(Product).where(Product.sku == "SKU-DAI-002"))
    manager = db_session.scalar(select(User).where(User.email == "manager@downtown.retail"))
    assert ret_dt is not None and oat_milk is not None and manager is not None

    network = build_supply_network_snapshot(db_session)
    criteria = SearchCriteria(
        retail_node_id=ret_dt.node_id,
        product_id=oat_milk.id,
        requested_qty=80,
        optimization_mode=OptimizationMode.TRAVEL_COST,
        allow_split_order=True,
        include_return_leg=True,
    )
    from app.ai_engine import run_search

    res = run_search(network, criteria, AlgorithmName.ASTAR)
    assert res.goal_reached is True and res.is_split_order is True

    req = SupplyRequestRepository(db_session).create_with_search_runs(
        created_by_user_id=manager.id,
        retail_store_id=ret_dt.id,
        product_id=oat_milk.id,
        requested_quantity=80,
        allow_split_order=True,
        include_return_leg=True,
        optimization_mode="TRAVEL_COST",
        selected_algorithm="ASTAR",
        results=[res],
    )

    pickup_legs = [
        leg for leg in req.search_runs[0].legs if leg.leg_type == "PICKUP" and leg.allocated_quantity > 0
    ]
    assert len(pickup_legs) >= 2

    # Drain the second wholesaler before fulfillment -> entire transaction must roll back!
    second_wh_id = pickup_legs[1].wholesale_store_id
    assert second_wh_id is not None
    second_wh_inv = db_session.scalar(
        select(Inventory).where(
            Inventory.store_id == second_wh_id,
            Inventory.product_id == oat_milk.id,
        )
    )
    first_wh_inv = db_session.scalar(
        select(Inventory).where(
            Inventory.store_id == pickup_legs[0].wholesale_store_id,
            Inventory.product_id == oat_milk.id,
        )
    )
    assert second_wh_inv is not None and first_wh_inv is not None
    first_wh_before = first_wh_inv.quantity
    second_wh_inv.quantity = 0
    db_session.commit()

    inv_repo = StoreInventoryRepository(db_session)
    with pytest.raises(StateConflictError):
        inv_repo.fulfill_supply_request_atomic(req.id)

    db_session.refresh(first_wh_inv)
    db_session.refresh(req)
    assert first_wh_inv.quantity == first_wh_before
    assert req.status == "ROUTED"
