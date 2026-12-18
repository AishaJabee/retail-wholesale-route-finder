"""FastAPI JWT authentication and RBAC dependencies."""

from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import UserOut


bearer_scheme = HTTPBearer(auto_error=False)


def user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        assigned_store_id=user.assigned_store_id,
        assigned_store_code=user.assigned_store.code if user.assigned_store else None,
        assigned_store_name=user.assigned_store.name if user.assigned_store else None,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer authentication token",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        sub = payload.get("sub")
        user_id = int(sub)
    except (jwt.PyJWTError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        ) from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive",
        )
    return user


def require_supply_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "SUPPLY_ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supply administrator privileges required",
        )
    return current_user
