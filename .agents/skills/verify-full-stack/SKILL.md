---
name: verify-full-stack
description: >-
  Use this skill at the end of a development phase or before final project delivery to verify
  PostgreSQL migrations, backend pytest suites, frontend TypeScript/Vite builds, and live E2E flows.
---

# Full-Stack Verification Runbook

## 1. Infrastructure & Database Check
```bash
docker compose up -d
docker compose ps
```
Confirm `supply_router_postgres` reports `(healthy)`.

## 2. Backend Verification (`backend/`)
```bash
cd backend
alembic upgrade head
python -m app.db.seed
pytest -v
```
Verify:
- Zero AI engine isolation violations (no forbidden imports in `app/ai_engine/`).
- All unit tests (`test_ai_engine.py`), repository transaction tests (`test_repositories.py`), and FastAPI RBAC/API tests (`test_api.py`) pass with zero skipped or relaxed assertions.

## 3. Frontend Verification (`frontend/`)
```bash
cd frontend
npx tsc --noEmit
npm run build
```
Confirm zero TypeScript compiler errors and clean Vite bundle output.

## 4. End-to-End Live Flow Verification
With FastAPI (`:8000`) and Vite (`:5173`) running against PostgreSQL:
1. **Authentication:** Sign in as `RETAIL_MANAGER` (verify Admin-only road block controls are restricted).
2. **Low-Stock -> Compare All 4:** Trigger a restock search from a low-stock alert and execute `Compare All 4` (`BFS`, `DFS`, `UCS`, `ASTAR`). Verify all 4 return distinct traces and `A*` expands `<= UCS` nodes for optimal cost.
3. **Split-Order Restock:** Request a quantity exceeding every individual wholesaler's stock with `allow_split_order = true`. Verify multi-leg pickup route (`Leg 1`, `Leg 2`, optional `Return`) and replay animation in 3D.
4. **Live Disruption Rerouting:** Sign in as `SUPPLY_ADMIN`, block an edge on the optimal route, re-run `A*`, and confirm dynamic detour routing.
5. **Atomic Fulfillment:** Click `Confirm & Fulfill Restock`, confirm status updates to `FULFILLED`, and verify retail stock incremented while allocated wholesale stocks decremented accurately in PostgreSQL.
