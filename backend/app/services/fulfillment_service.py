"""Fulfillment orchestration enforcing RBAC and atomic multi-leg stock transfers."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import User
from app.repositories.exceptions import EntityNotFoundError
from app.repositories.inventory_repo import StoreInventoryRepository
from app.repositories.request_repo import SupplyRequestRepository
from app.schemas.supply import SupplyRequestOut
from app.services.supply_search_service import (
    assert_retail_store_access,
    serialize_supply_request,
)


def fulfill_supply_request(
    db: Session,
    user: User,
    request_id: int,
) -> SupplyRequestOut:
    """Validate store permission and execute row-locked multi-supplier stock fulfillment."""
    req_repo = SupplyRequestRepository(db)
    req = req_repo.get_by_id(request_id)
    if req is None:
        raise EntityNotFoundError(f"SupplyRequest {request_id} not found")

    assert_retail_store_access(user, req.retail_store_id)
    fulfilled_req = StoreInventoryRepository(db).fulfill_supply_request_atomic(request_id)
    return serialize_supply_request(fulfilled_req)
