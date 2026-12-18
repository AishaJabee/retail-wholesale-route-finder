"""FastAPI REST API, JWT auth, RBAC, split-order, and reroute integration tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Inventory, Product, Store


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_auth_login_register_me_and_invalid_credentials(client: TestClient, db_session: Session) -> None:
    """Verify JWT login, invalid credential 401, /me, and retail manager registration."""
    bad_resp = client.post(
        "/api/auth/login",
        json={"email": "manager@downtown.retail", "password": "WrongPassword!"},
    )
    assert bad_resp.status_code == 401

    unauth_me = client.get("/api/auth/me")
    assert unauth_me.status_code == 401

    token = _login(client, "manager@downtown.retail", "RetailPass123!")
    me_resp = client.get("/api/auth/me", headers=_auth_headers(token))
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "RETAIL_MANAGER"
    assert me_resp.json()["assigned_store_code"] == "RET-DT"

    ret_mid = db_session.scalar(select(Store).where(Store.code == "RET-MID"))
    assert ret_mid is not None
    reg_resp = client.post(
        "/api/auth/register",
        json={
            "email": "new.midtown@retail.io",
            "full_name": "Jordan Lee",
            "password": "StrongPassword99!",
            "assigned_store_id": ret_mid.id,
        },
    )
    assert reg_resp.status_code == 201
    assert reg_resp.json()["user"]["role"] == "RETAIL_MANAGER"
    assert reg_resp.json()["user"]["assigned_store_id"] == ret_mid.id


def test_rbac_enforcement_403_across_network_inventory_and_stores(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify RETAIL_MANAGER receives 403 on admin and cross-store mutations."""
    mgr_token = _login(client, "manager@downtown.retail", "RetailPass123!")
    headers = _auth_headers(mgr_token)

    net_resp = client.get("/api/network", headers=headers)
    assert net_resp.status_code == 200
    first_edge_id = net_resp.json()["edges"][0]["id"]

    # Retail manager cannot mutate road conditions
    assert (
        client.patch(
            f"/api/network/edges/{first_edge_id}",
            json={"is_blocked": True},
            headers=headers,
        ).status_code
        == 403
    )
    assert client.post("/api/network/reset-conditions", headers=headers).status_code == 403

    # Retail manager cannot edit wholesale inventory or another retail store's inventory
    wh_inv = db_session.scalar(
        select(Inventory).join(Inventory.store).where(Store.store_type == "WHOLESALE").limit(1)
    )
    other_ret_inv = db_session.scalar(
        select(Inventory).join(Inventory.store).where(Store.code == "RET-MID").limit(1)
    )
    assert wh_inv is not None and other_ret_inv is not None

    assert (
        client.patch(f"/api/inventory/{wh_inv.id}", json={"quantity": 999}, headers=headers).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/inventory/{other_ret_inv.id}", json={"quantity": 999}, headers=headers
        ).status_code
        == 403
    )

    # Retail manager cannot run AI search for another retail store
    ret_mid = db_session.scalar(select(Store).where(Store.code == "RET-MID"))
    prod = db_session.scalar(select(Product).limit(1))
    assert ret_mid is not None and prod is not None
    cross_search = client.post(
        "/api/supply-requests/search",
        json={
            "retail_store_id": ret_mid.id,
            "product_id": prod.id,
            "requested_quantity": 20,
            "algorithm": "ASTAR",
        },
        headers=headers,
    )
    assert cross_search.status_code == 403


def test_compare_all_four_and_live_edge_blocking_reroute(
    client: TestClient,
    db_session: Session,
) -> None:
    """Compare all 4 algorithms, block an optimal A* edge as Admin, and verify rerouting."""
    admin_token = _login(client, "admin@supplytwin.io", "AdminPass123!")
    headers = _auth_headers(admin_token)

    ret_dt = db_session.scalar(select(Store).where(Store.code == "RET-DT"))
    cold_brew = db_session.scalar(select(Product).where(Product.sku == "SKU-BEV-001"))
    assert ret_dt is not None and cold_brew is not None

    compare_resp = client.post(
        "/api/supply-requests/compare",
        json={
            "retail_store_id": ret_dt.id,
            "product_id": cold_brew.id,
            "requested_quantity": 50,
            "optimization_mode": "TRAVEL_COST",
            "selected_algorithm": "ASTAR",
            "allow_split_order": False,
            "include_return_leg": False,
        },
        headers=headers,
    )
    assert compare_resp.status_code == 201, compare_resp.text
    runs = {r["algorithm"]: r for r in compare_resp.json()["search_runs"]}
    assert set(runs.keys()) == {"BFS", "DFS", "UCS", "ASTAR"}
    assert all(r["goal_reached"] for r in runs.values())
    assert runs["ASTAR"]["total_nodes_expanded"] < runs["UCS"]["total_nodes_expanded"]

    original_edge_ids = runs["ASTAR"]["legs"][0]["path_edge_ids"]
    target_edge_to_block = original_edge_ids[1]

    # Admin blocks a middle edge on A*'s optimal path
    block_resp = client.patch(
        f"/api/network/edges/{target_edge_to_block}",
        json={"is_blocked": True},
        headers=headers,
    )
    assert block_resp.status_code == 200
    assert block_resp.json()["is_blocked"] is True

    reroute_resp = client.post(
        "/api/supply-requests/search",
        json={
            "retail_store_id": ret_dt.id,
            "product_id": cold_brew.id,
            "requested_quantity": 50,
            "optimization_mode": "TRAVEL_COST",
            "algorithm": "ASTAR",
            "allow_split_order": False,
            "include_return_leg": False,
        },
        headers=headers,
    )
    assert reroute_resp.status_code == 201
    rerouted_run = reroute_resp.json()["search_runs"][0]
    assert rerouted_run["goal_reached"] is True
    new_edge_ids = rerouted_run["legs"][0]["path_edge_ids"]
    assert target_edge_to_block not in new_edge_ids
    assert rerouted_run["total_travel_cost"] >= runs["ASTAR"]["total_travel_cost"]

    reset_resp = client.post("/api/network/reset-conditions", headers=headers)
    assert reset_resp.status_code == 200
    assert reset_resp.json()["reset_edges_count"] >= 1


def test_split_order_search_atomic_fulfillment_and_409_conflict(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify multi-stop split-order search, atomic fulfillment, and 409 conflict safeguards."""
    mgr_token = _login(client, "manager@downtown.retail", "RetailPass123!")
    admin_token = _login(client, "admin@supplytwin.io", "AdminPass123!")
    mgr_headers = _auth_headers(mgr_token)
    admin_headers = _auth_headers(admin_token)

    ret_dt = db_session.scalar(select(Store).where(Store.code == "RET-DT"))
    oat_milk = db_session.scalar(select(Product).where(Product.sku == "SKU-DAI-002"))
    assert ret_dt is not None and oat_milk is not None

    retail_inv_before = db_session.scalar(
        select(Inventory).where(
            Inventory.store_id == ret_dt.id,
            Inventory.product_id == oat_milk.id,
        )
    )
    assert retail_inv_before is not None
    start_retail_qty = retail_inv_before.quantity

    # Search split order of 80 units as Downtown retail manager
    search_resp = client.post(
        "/api/supply-requests/search",
        json={
            "retail_store_id": ret_dt.id,
            "product_id": oat_milk.id,
            "requested_quantity": 80,
            "optimization_mode": "TRAVEL_COST",
            "algorithm": "ASTAR",
            "allow_split_order": True,
            "include_return_leg": True,
        },
        headers=mgr_headers,
    )
    assert search_resp.status_code == 201, search_resp.text
    req_data = search_resp.json()
    assert req_data["is_split_order"] is True
    assert req_data["status"] == "ROUTED"
    legs = req_data["search_runs"][0]["legs"]
    pickup_legs = [leg for leg in legs if leg["leg_type"] == "PICKUP"]
    assert len(pickup_legs) >= 2
    assert sum(leg["allocated_quantity"] for leg in pickup_legs) == 80

    # Fulfill atomically -> retail stock increments by 80, wholesale stocks decrement
    fulfill_resp = client.post(
        f"/api/supply-requests/{req_data['id']}/fulfill",
        headers=mgr_headers,
    )
    assert fulfill_resp.status_code == 200, fulfill_resp.text
    assert fulfill_resp.json()["status"] == "FULFILLED"
    assert fulfill_resp.json()["fulfilled_at"] is not None

    db_session.expire_all()
    retail_inv_after = db_session.scalar(
        select(Inventory).where(
            Inventory.store_id == ret_dt.id,
            Inventory.product_id == oat_milk.id,
        )
    )
    assert retail_inv_after is not None
    assert retail_inv_after.quantity == start_retail_qty + 80

    # Re-fulfilling an already FULFILLED request returns 409 Conflict
    repeat_resp = client.post(
        f"/api/supply-requests/{req_data['id']}/fulfill",
        headers=mgr_headers,
    )
    assert repeat_resp.status_code == 409

    # Create a second routed request, drain a chosen wholesaler as Admin, confirm 409 Conflict
    second_search = client.post(
        "/api/supply-requests/search",
        json={
            "retail_store_id": ret_dt.id,
            "product_id": oat_milk.id,
            "requested_quantity": 40,
            "optimization_mode": "TRAVEL_COST",
            "algorithm": "ASTAR",
            "allow_split_order": True,
            "include_return_leg": False,
        },
        headers=mgr_headers,
    )
    assert second_search.status_code == 201
    second_req = second_search.json()
    chosen_wh_store_id = second_req["search_runs"][0]["legs"][0]["wholesale_store_id"]
    wh_inv_row = db_session.scalar(
        select(Inventory).where(
            Inventory.store_id == chosen_wh_store_id,
            Inventory.product_id == oat_milk.id,
        )
    )
    assert wh_inv_row is not None
    assert (
        client.patch(
            f"/api/inventory/{wh_inv_row.id}",
            json={"quantity": 0},
            headers=admin_headers,
        ).status_code
        == 200
    )

    conflict_resp = client.post(
        f"/api/supply-requests/{second_req['id']}/fulfill",
        headers=mgr_headers,
    )
    assert conflict_resp.status_code == 409


def test_catalog_alerts_history_and_retail_manager_own_inventory_update(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify stores, products, low-stock alerts, history retrieval, and manager own-store edit."""
    mgr_token = _login(client, "manager@downtown.retail", "RetailPass123!")
    headers = _auth_headers(mgr_token)

    assert client.get("/api/health").status_code == 200
    assert len(client.get("/api/stores", headers=headers).json()) == 9
    assert len(client.get("/api/stores?store_type=RETAIL", headers=headers).json()) == 3
    assert len(client.get("/api/products", headers=headers).json()) == 12
    assert len(client.get("/api/inventory", headers=headers).json()) > 50

    alerts_resp = client.get("/api/alerts/low-stock", headers=headers)
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()
    assert len(alerts) >= 2
    assert all(a["store_code"] == "RET-DT" for a in alerts)

    own_inv = db_session.scalar(
        select(Inventory).join(Inventory.store).where(Store.code == "RET-DT").limit(1)
    )
    assert own_inv is not None
    ok_patch = client.patch(
        f"/api/inventory/{own_inv.id}",
        json={"quantity": 12, "reorder_level": 30},
        headers=headers,
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["quantity"] == 12

    price_forbidden = client.patch(
        f"/api/inventory/{own_inv.id}",
        json={"wholesale_unit_price": 5.0},
        headers=headers,
    )
    assert price_forbidden.status_code == 403

    ret_dt = db_session.scalar(select(Store).where(Store.code == "RET-DT"))
    prod = db_session.scalar(select(Product).where(Product.sku == "SKU-BEV-001"))
    assert ret_dt is not None and prod is not None
    search_resp = client.post(
        "/api/supply-requests/search",
        json={
            "retail_store_id": ret_dt.id,
            "product_id": prod.id,
            "requested_quantity": 40,
            "optimization_mode": "LANDED_COST",
            "algorithm": "ASTAR",
        },
        headers=headers,
    )
    assert search_resp.status_code == 201
    req_id = search_resp.json()["id"]

    hist_resp = client.get("/api/supply-requests", headers=headers)
    assert hist_resp.status_code == 200
    assert any(item["id"] == req_id for item in hist_resp.json())

    detail_resp = client.get(f"/api/supply-requests/{req_id}", headers=headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == req_id
