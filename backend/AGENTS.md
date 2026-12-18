# Backend Rules (`backend/`)

Applies to all Python code, Alembic migrations, and pytest suites under `backend/`.

## 1. Pure AI Engine Boundary (`app/ai_engine/`)
- Only Python standard library imports (`dataclasses`, `typing`, `math`, `heapq`, `collections`, `time`, `enum`) and relative/intra-package `app.ai_engine` imports are allowed.
- Every algorithm (`bfs.py`, `dfs.py`, `ucs.py`, `astar.py`) must operate on the same `SupplyProblem` state space and emit full `LegTrace` snapshots (`visited_order`, `expanded_edges`, `frontier_snapshots`).
- Activate the `implement-ai-algorithm` skill whenever working inside `app/ai_engine/`.

## 2. PostgreSQL & Transactional Safety
- Target **PostgreSQL 16** via SQLAlchemy 2.0 (`psycopg` v3) and Alembic migrations; do not silently swap to SQLite in production or test config without explicit approval.
- Enforce `CHECK (quantity >= 0)` and `SELECT ... FOR UPDATE` row locking during inventory fulfillment.
- Activate the `postgres-alembic-seed` skill whenever modifying models, migrations, seed data, or repositories.

## 3. FastAPI, RBAC & Testing
- Enforce JWT authentication and RBAC (`RETAIL_MANAGER` vs. `SUPPLY_ADMIN`) on all mutating and store-scoped endpoints.
- Write and run `pytest` tests for every new service or endpoint (`app/ai_engine` unit tests + PostgreSQL/FastAPI integration tests).
