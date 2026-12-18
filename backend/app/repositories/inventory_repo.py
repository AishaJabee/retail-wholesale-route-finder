"""Stores, catalog, inventory, and atomic multi-leg fulfillment repository."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Inventory, Product, SearchRun, Store, SupplyRequest
from app.repositories.exceptions import EntityNotFoundError, StateConflictError


class StoreInventoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_stores(
        self,
        *,
        store_type: str | None = None,
        active_only: bool = False,
    ) -> list[Store]:
        stmt = select(Store).options(joinedload(Store.node)).order_by(Store.id)
        if store_type is not None:
            stmt = stmt.where(Store.store_type == store_type)
        if active_only:
            stmt = stmt.where(Store.is_active.is_(True))
        return list(self.db.scalars(stmt).all())

    def get_store_by_id(self, store_id: int) -> Store | None:
        stmt = select(Store).options(joinedload(Store.node)).where(Store.id == store_id)
        return self.db.scalar(stmt)

    def list_products(self) -> list[Product]:
        return list(self.db.scalars(select(Product).order_by(Product.id)).all())

    def get_product_by_id(self, product_id: int) -> Product | None:
        return self.db.get(Product, product_id)

    def list_inventory(
        self,
        *,
        store_id: int | None = None,
        product_id: int | None = None,
        store_type: str | None = None,
    ) -> list[Inventory]:
        stmt = (
            select(Inventory)
            .join(Inventory.store)
            .join(Inventory.product)
            .options(joinedload(Inventory.store), joinedload(Inventory.product))
            .order_by(Inventory.store_id, Inventory.product_id)
        )
        if store_id is not None:
            stmt = stmt.where(Inventory.store_id == store_id)
        if product_id is not None:
            stmt = stmt.where(Inventory.product_id == product_id)
        if store_type is not None:
            stmt = stmt.where(Store.store_type == store_type)
        return list(self.db.scalars(stmt).all())

    def get_inventory_by_id(self, inventory_id: int) -> Inventory | None:
        stmt = (
            select(Inventory)
            .options(joinedload(Inventory.store), joinedload(Inventory.product))
            .where(Inventory.id == inventory_id)
        )
        return self.db.scalar(stmt)

    def update_inventory(
        self,
        inventory_id: int,
        *,
        quantity: int | None = None,
        reorder_level: int | None = None,
        wholesale_unit_price: float | None = None,
    ) -> Inventory:
        inv = self.get_inventory_by_id(inventory_id)
        if inv is None:
            raise EntityNotFoundError(f"Inventory {inventory_id} not found")

        if quantity is not None:
            inv.quantity = quantity
        if reorder_level is not None:
            inv.reorder_level = reorder_level
        if wholesale_unit_price is not None:
            inv.wholesale_unit_price = wholesale_unit_price

        self.db.commit()
        self.db.refresh(inv)
        return self.get_inventory_by_id(inventory_id) or inv

    def list_low_stock_alerts(self, *, retail_store_id: int | None = None) -> list[Inventory]:
        stmt = (
            select(Inventory)
            .join(Inventory.store)
            .join(Inventory.product)
            .options(joinedload(Inventory.store), joinedload(Inventory.product))
            .where(
                Store.store_type == "RETAIL",
                Store.is_active.is_(True),
                Inventory.quantity <= Inventory.reorder_level,
            )
            .order_by((Inventory.reorder_level - Inventory.quantity).desc(), Inventory.id)
        )
        if retail_store_id is not None:
            stmt = stmt.where(Inventory.store_id == retail_store_id)
        return list(self.db.scalars(stmt).all())

    def fulfill_supply_request_atomic(self, request_id: int) -> SupplyRequest:
        """Atomically deduct wholesale allocations and credit retail stock with FOR UPDATE locks."""
        try:
            req = self.db.scalar(
                select(SupplyRequest)
                .where(SupplyRequest.id == request_id)
                .with_for_update()
            )
            if req is None:
                raise EntityNotFoundError(f"SupplyRequest {request_id} not found")
            if req.status != "ROUTED":
                raise StateConflictError(
                    f"SupplyRequest {req.request_code} cannot be fulfilled from status {req.status}"
                )

            selected_run = self.db.scalars(
                select(SearchRun)
                .options(joinedload(SearchRun.legs))
                .where(
                    SearchRun.request_id == req.id,
                    SearchRun.algorithm == req.selected_algorithm,
                )
            ).unique().one_or_none()
            if selected_run is None or not selected_run.goal_reached:
                raise StateConflictError(
                    f"SupplyRequest {req.request_code} does not have a solvable {req.selected_algorithm} route"
                )

            allocations_by_store: dict[int, int] = defaultdict(int)
            for leg in selected_run.legs:
                if leg.leg_type == "PICKUP" and leg.allocated_quantity > 0:
                    if leg.wholesale_store_id is None:
                        raise StateConflictError("Pickup leg missing wholesale_store_id")
                    allocations_by_store[leg.wholesale_store_id] += leg.allocated_quantity

            if not allocations_by_store:
                raise StateConflictError("No wholesale allocations found on selected route")

            involved_store_ids = sorted(set(allocations_by_store.keys()) | {req.retail_store_id})
            locked_rows = list(
                self.db.scalars(
                    select(Inventory)
                    .where(
                        Inventory.product_id == req.product_id,
                        Inventory.store_id.in_(involved_store_ids),
                    )
                    .order_by(Inventory.id)
                    .with_for_update()
                ).all()
            )
            inv_by_store = {row.store_id: row for row in locked_rows}

            for wholesale_store_id, needed_qty in allocations_by_store.items():
                wh_inv = inv_by_store.get(wholesale_store_id)
                avail = wh_inv.quantity if wh_inv is not None else 0
                if avail < needed_qty:
                    raise StateConflictError(
                        f"Insufficient wholesale stock at store {wholesale_store_id}: "
                        f"needed {needed_qty}, available {avail}"
                    )

            total_picked = 0
            for wholesale_store_id, needed_qty in allocations_by_store.items():
                inv_by_store[wholesale_store_id].quantity -= needed_qty
                total_picked += needed_qty

            retail_inv = inv_by_store.get(req.retail_store_id)
            if retail_inv is not None:
                retail_inv.quantity += total_picked
            else:
                product = self.db.get(Product, req.product_id)
                default_reorder = product.default_reorder_level if product is not None else 20
                self.db.add(
                    Inventory(
                        store_id=req.retail_store_id,
                        product_id=req.product_id,
                        quantity=total_picked,
                        reorder_level=default_reorder,
                        wholesale_unit_price=0.0,
                    )
                )

            req.status = "FULFILLED"
            req.fulfilled_at = datetime.now(timezone.utc)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        refreshed = self.db.scalars(
            select(SupplyRequest)
            .options(
                joinedload(SupplyRequest.retail_store),
                joinedload(SupplyRequest.product),
                joinedload(SupplyRequest.created_by),
                joinedload(SupplyRequest.search_runs).joinedload(SearchRun.legs),
            )
            .where(SupplyRequest.id == request_id)
        ).unique().one_or_none()
        return refreshed or req
