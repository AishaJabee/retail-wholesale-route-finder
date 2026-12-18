"""AI supply search, 4-algorithm comparison, history, and atomic fulfillment routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.repositories.exceptions import EntityNotFoundError
from app.repositories.request_repo import SupplyRequestRepository
from app.schemas.supply import (
    SupplyCompareRequest,
    SupplyRequestOut,
    SupplySearchRequest,
)
from app.services.fulfillment_service import fulfill_supply_request
from app.services.supply_search_service import (
    assert_retail_store_access,
    execute_compare_search,
    execute_single_search,
    serialize_supply_request,
)


router = APIRouter(prefix="/api/supply-requests", tags=["Supply Search & Fulfillment"])


@router.post("/search", response_model=SupplyRequestOut, status_code=status.HTTP_201_CREATED)
def search_supply_route(
    payload: SupplySearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupplyRequestOut:
    return execute_single_search(db, current_user, payload)


@router.post("/compare", response_model=SupplyRequestOut, status_code=status.HTTP_201_CREATED)
def compare_supply_algorithms(
    payload: SupplyCompareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupplyRequestOut:
    return execute_compare_search(db, current_user, payload)


@router.get("", response_model=list[SupplyRequestOut])
def list_supply_requests(
    retail_store_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SupplyRequestOut]:
    effective_store_id = retail_store_id
    if current_user.role != "SUPPLY_ADMIN":
        if retail_store_id is not None:
            assert_retail_store_access(current_user, retail_store_id)
        effective_store_id = current_user.assigned_store_id

    rows = SupplyRequestRepository(db).list_requests(
        retail_store_id=effective_store_id,
        limit=limit,
    )
    return [serialize_supply_request(row) for row in rows]


@router.get("/{request_id}", response_model=SupplyRequestOut)
def get_supply_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupplyRequestOut:
    req = SupplyRequestRepository(db).get_by_id(request_id)
    if req is None:
        raise EntityNotFoundError(f"SupplyRequest {request_id} not found")
    assert_retail_store_access(current_user, req.retail_store_id)
    return serialize_supply_request(req)


@router.post("/{request_id}/fulfill", response_model=SupplyRequestOut)
def fulfill_request_endpoint(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupplyRequestOut:
    return fulfill_supply_request(db, current_user, request_id)
