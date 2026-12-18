"""Authentication endpoints: login, retail manager registration, and profile."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, user_to_out
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import User
from app.repositories.inventory_repo import StoreInventoryRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = UserRepository(db).get_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        assigned_store_id=user.assigned_store_id,
    )
    return TokenResponse(access_token=token, user=user_to_out(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    inv_repo = StoreInventoryRepository(db)
    store_id = payload.assigned_store_id

    if store_id is None:
        retail_stores = inv_repo.list_stores(store_type="RETAIL", active_only=True)
        if not retail_stores:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active retail store available for manager assignment",
            )
        store_id = retail_stores[0].id
    else:
        store = inv_repo.get_store_by_id(store_id)
        if store is None or store.store_type != "RETAIL":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="assigned_store_id must reference a valid RETAIL store",
            )

    user = UserRepository(db).create_user(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="RETAIL_MANAGER",
        assigned_store_id=store_id,
    )
    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        assigned_store_id=user.assigned_store_id,
    )
    return TokenResponse(access_token=token, user=user_to_out(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return user_to_out(current_user)
