# Retail-to-Wholesale Intelligent Route Finder (3D Supply Digital Twin)

A commercially oriented, full-stack Artificial Intelligence logistics platform demonstrating **Breadth-First Search (BFS)**, **Depth-First Search (DFS)**, **Uniform Cost Search (UCS)**, and **A\*** on a shared multi-hop urban supply state space—rendered in an interactive **3D Three.js Digital Twin**, persisted in **PostgreSQL 16** with row-locked inventory transfers, and secured via **JWT Role-Based Access Control**.

---

## Core Capabilities

- **True State-Space AI Engine (`backend/app/ai_engine/`):** Pure Python implementation (zero FastAPI or SQLAlchemy imports) executing BFS, DFS, UCS, and A\* on the exact same `SupplyProblem` state space.
- **Multi-Goal Inventory Selection:** Out-of-stock or under-stocked wholesalers act as transit nodes rather than valid goals.
- **Single-Supplier & Sequential Split-Order Restock:** Resolves single-hub orders when stocked, or chains multi-stop pickup legs across multiple wholesalers (`Leg 1`, `Leg 2`, `Return Leg`) when demand exceeds any individual supplier's stock.
- **Dual Optimization Modes:**
  - `TRAVEL_COST`: Minimizes effective logistics travel distance (`distance_km * traffic_multiplier`) using admissible multi-goal Haversine `h(n)`.
  - `LANDED_COST`: Minimizes total monetary transit + wholesale procurement cost (`unit_price * qty + dispatch_fee`) via an admissible virtual `SUPER_GOAL` heuristic.
- **3D Digital Twin & Step-by-Step Replay (`frontend/`):** Orbitable 3D city network (with 2D Top-Down toggle), live road traffic/blockage disruption controls, frontier/closed-set replay scrubber, Recharts algorithm analytics, and persisted request audit history.
- **Atomic PostgreSQL Fulfillment:** Multi-leg restock confirmation locks involved `inventory` rows (`SELECT ... FOR UPDATE`), deducts allocated wholesale stock, increments retail stock, and updates request status transactionally.

---

## Architecture & Documentation

- [System Architecture](docs/architecture.md)
- [AI State-Space & Algorithm Specification](docs/state-space-spec.md)
- [PostgreSQL Database Schema (9 Tables)](docs/database-schema.md)
- [UI & 3D Digital Twin Design System](docs/design-system.md)

---

## Prerequisites

- **Docker & Docker Compose** (or local **PostgreSQL 16**)
- **Python 3.11+**
- **Node.js 20+** and `npm`

---

## Quick Start Guide

### 1. Environment & PostgreSQL 16
```powershell
Copy-Item .env.example .env
docker compose up -d
docker compose ps   # Wait until supply_router_postgres shows (healthy)

# Create dedicated test database for pytest PostgreSQL integration suite
docker exec -it supply_router_postgres psql -U supply_admin -d supply_router -c "CREATE DATABASE supply_router_test;"
```

### 2. Backend Setup, Migration & Seed (`backend/`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload --port 8000
```
Interactive OpenAPI docs: `http://localhost:8000/docs`

### 3. Frontend Setup (`frontend/`)
```powershell
cd frontend
npm install
npm run dev
```
Web application: `http://localhost:5173`

---

## Demo Accounts (Seeded Automatically)

| Role | Email | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Retail Manager** | `manager@downtown.retail` | `RetailPass123!` | Scoped to `RET-DT`; view network, run AI searches, fulfill restocks, edit own retail branch stock |
| **Supply Admin** | `admin@supplytwin.io` | `AdminPass123!` | Switch between all 3 retail branches ($s_0$), edit wholesale stock/pricing, block roads, adjust traffic multipliers |

*(One-click Demo Login buttons are also built into the Login screen.)*

---

## Verification & Test Commands

### Backend Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -o pythonpath=. tests -v
```
Covers:
- `tests/test_ai_engine.py`: Pure-Python AST import boundary, BFS/DFS/UCS/A\* divergence, heuristic consistency, out-of-stock skipping, `LANDED_COST` trade-offs, split-order multi-leg tours, blocked road rerouting.
- `tests/test_repositories.py`: Idempotent 32-node/64-edge seeding, PostgreSQL `CHECK (quantity >= 0)` constraints, transactional rollback on concurrent/insufficient stock.
- `tests/test_api.py`: JWT auth, `403` RBAC isolation, 4-algorithm comparison, live edge blocking reroute, atomic split-order fulfillment, and `409 Conflict` guards.

### Frontend Typecheck & Production Build
```powershell
cd frontend
npx tsc --noEmit
npm run build
```

---

## AI Course Evaluation Walkthrough

Use these seeded scenarios to demonstrate every AI & commercial requirement live:

1. **Algorithm Divergence (`SKU-BEV-001`, Artisan Cold Brew, Qty `50` from `RET-DT`):**
   - Click **Compare All 4** in `TRAVEL_COST` mode with `Allow Split-Order` enabled.
   - Observe:
     - `WH-CENTRAL` has `0` stock so all algorithms transit through it without selecting it.
     - `WH-WEST` has only `20` stock (< 50), so it is skipped in single-supplier mode.
     - **BFS** takes the 2-hop congested `Crosstown Skyway` (`RET-DT -> INT-14 -> WH-BAY`) at high travel cost.
     - **DFS** plunges north (`RET-DT -> INT-01 -> INT-02 -> RET-NR -> INT-03 -> INT-04 -> WH-NORTH`) on a winding detour.
     - **UCS** and **A\*** find the exact same optimal 6-hop arterial path (`RET-DT -> ... -> WH-BAY`, travel cost `13.44`), while **A\*** expands far fewer nodes (`7` vs. `20`) by pruning western decoy intersections via Haversine $h(n)$.
2. **Landed Cost Optimization (`SKU-BEV-001`, Qty `50`, switch to `Landed Cost ($)`):**
   - Re-run **Compare All 4**. Because `WH-HARBOR` offers bulk pricing (`$13.50/case`, `$12` dispatch) vs. `WH-BAY` (`$19.50/case`, `$25` dispatch), **A\*** and **UCS** drive slightly farther to `WH-HARBOR` using the admissible virtual `SUPER_GOAL` heuristic.
3. **Multi-Stop Split-Order Restock (`SKU-DAI-002`, Organic Oat Milk, Qty `80` from `RET-DT`):**
   - No single wholesale hub holds `80` crates (`WH-WEST: 30`, `WH-CENTRAL: 35`, `WH-BAY: 40`, `WH-HARBOR: 25`, `WH-EAST: 30`).
   - Enable **Allow Split-Order Multi-Stop** and run **A\*** to observe sequential pickup legs (`Leg 1`, `Leg 2`, `Leg 3`, plus optional `Return Leg`) animated in distinct colors in 3D.
4. **Live Road Disruption & Atomic Fulfillment:**
   - Sign in as `SUPPLY_ADMIN`, click an active road on A\*'s optimal route in the 3D scene, toggle **Road Closure (Blocked)**, and re-run **A\*** to watch dynamic bypass routing.
   - Click **Confirm & Fulfill Restock** and verify retail & wholesale stock updates in the **Inventory Matrix** and audit log in **Request History**.
