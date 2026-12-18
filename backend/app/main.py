"""FastAPI application entrypoint with CORS, lifespan DB checks, and domain error handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes import auth, catalog, network, supply_requests
from app.config import get_settings
from app.db.session import engine, get_db
from app.repositories.exceptions import (
    DuplicateEntityError,
    EntityNotFoundError,
    StateConflictError,
)
from app.services.exceptions import ForbiddenAccessError, ValidationError


logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("PostgreSQL database connection verified")
    except Exception as exc:  # pragma: no cover - logged during startup issues
        logger.warning("Startup database ping failed: %s", exc)
    yield


app = FastAPI(
    title="Retail-to-Wholesale Intelligent Route Finder API",
    description="AI Search (BFS, DFS, UCS, A*) + Split-Order Supply Digital Twin API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(EntityNotFoundError)
def handle_not_found(_: Request, exc: EntityNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.exception_handler(DuplicateEntityError)
def handle_duplicate(_: Request, exc: DuplicateEntityError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(StateConflictError)
def handle_conflict(_: Request, exc: StateConflictError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(ForbiddenAccessError)
def handle_forbidden(_: Request, exc: ForbiddenAccessError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": str(exc)})


@app.exception_handler(ValidationError)
def handle_validation(_: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})


@app.exception_handler(OperationalError)
def handle_db_operational_error(_: Request, exc: OperationalError) -> JSONResponse:
    logger.error("PostgreSQL operational error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "detail": (
                "PostgreSQL database connection failed. Ensure PostgreSQL is running, "
                "the 'supply_router' database exists, and .env credentials are valid."
            )
        },
    )


@app.exception_handler(SQLAlchemyError)
def handle_sqlalchemy_error(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "A database error occurred. Check backend logs and migrations."},
    )


@app.get("/api/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "postgresql"}


app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(network.router)
app.include_router(supply_requests.router)
