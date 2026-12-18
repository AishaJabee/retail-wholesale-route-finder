"""Stores, product catalog, inventory matrix, and low-stock alert endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Inventory, User
from app.repositories.inventory_repo import StoreInventoryRepository
from app.schemas.catalog import (
    InventoryOut,
    InventoryUpdateRequest,
    LowStockAlertOut,
    ProductOut,
    StoreOut,
)


router = APIRouter(prefix="/api", tags=["Catalog & Inventory"])


def _inventory_to_out(inv: Inventory) -> InventoryOut:
    return InventoryOut(
        id=inv.id,
        store_id=inv.store_id,
        store_code=inv.store.code,
        store_name=inv.store.name,
        store_type=inv.store.store_type,
        node_id=inv.store.node_id,
        product_id=inv.product_id,
        product_sku=inv.product.sku,
        product_name=inv.product.name,
        product_category=inv.product.category,
        product_unit=inv.product.unit,
        quantity=inv.quantity,
        reorder_level=inv.reorder_level,
        wholesale_unit_price=inv.wholesale_unit_price,
        is_low_stock=(inv.store.store_type == "RETAIL" and inv.quantity <= inv.reorder_level),
        updated_at=inv.updated_at,
    )


@router.get("/stores", response_model=list[StoreOut])
def list_stores(
    store_type: str | None = Query(default=None, pattern="^(RETAIL|WHOLESALE)$"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StoreOut]:
    stores = StoreInventoryRepository(db).list_stores(store_type=store_type)
    return [
        StoreOut(
            id=s.id,
            code=s.code,
            name=s.name,
            store_type=s.store_type,
            address=s.address,
            node_id=s.node_id,
            base_dispatch_fee=s.base_dispatch_fee,
            is_active=s.is_active,
            zone=s.node.zone if s.node else None,
        )
        for s in stores
    ]


@router.get("/products", response_model=list[ProductOut])
def list_products(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProductOut]:
    return [ProductOut.model_validate(p) for p in StoreInventoryRepository(db).list_products()]


@router.get("/inventory", response_model=list[InventoryOut])
def list_inventory(
    store_id: int | None = None,
    product_id: int | None = None,
    store_type: str | None = Query(default=None, pattern="^(RETAIL|WHOLESALE)$"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InventoryOut]:
    rows = StoreInventoryRepository(db).list_inventory(
        store_id=store_id,
        product_id=product_id,
        store_type=store_type,
    )
    return [_inventory_to_out(row) for row in rows]


@router.patch("/inventory/{inventory_id}", response_model=InventoryOut)
def update_inventory(
    inventory_id: int,
    payload: InventoryUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InventoryOut:
    repo = StoreInventoryRepository(db)
    existing = repo.get_inventory_by_id(inventory_id)
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    if current_user.role != "SUPPLY_ADMIN":
        if existing.store.store_type != "RETAIL" or existing.store_id != current_user.assigned_store_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Retail managers can only modify stock for their assigned retail store",
            )
        if payload.wholesale_unit_price is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only supply administrators can update wholesale pricing",
            )

    updated = repo.update_inventory(
        inventory_id,
        quantity=payload.quantity,
        reorder_level=payload.reorder_level,
        wholesale_unit_price=payload.wholesale_unit_price,
    )
    return _inventory_to_out(updated)


@router.get("/alerts/low-stock", response_model=list[LowStockAlertOut])
def list_low_stock_alerts(
    retail_store_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LowStockAlertOut]:
    effective_store_id = retail_store_id
    if current_user.role != "SUPPLY_ADMIN":
        if retail_store_id is not None and retail_store_id != current_user.assigned_store_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot inspect low-stock alerts for another retail branch",
            )
        effective_store_id = current_user.assigned_store_id

    rows = StoreInventoryRepository(db).list_low_stock_alerts(retail_store_id=effective_store_id)
    alerts: list[LowStockAlertOut] = []
    for inv in rows:
        deficit = max(0, inv.reorder_level - inv.quantity)
        suggested = max(inv.reorder_level * 2 - inv.quantity, 25)
        alerts.append(
            LowStockAlertOut(
                inventory_id=inv.id,
                store_id=inv.store_id,
                store_code=inv.store.code,
                store_name=inv.store.name,
                product_id=inv.product_id,
                product_sku=inv.product.sku,
                product_name=inv.product.name,
                product_unit=inv.product.unit,
                quantity=inv.quantity,
                reorder_level=inv.reorder_level,
                deficit=deficit,
                suggested_restock_qty=suggested,
            )
        )
    return alerts
