# System Architecture

This document defines the approved architecture for the **Retail-to-Wholesale Intelligent Route Finder (3D Supply Digital Twin)**. All implementation phases and AI coding agents must strictly follow these layer boundaries and dependency rules.

---

## 1. High-Level Layered Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                    Presentation Layer (frontend/)                        │
│  React 18 + TypeScript + Tailwind CSS + Subframe UI + Recharts           │
│  React Three Fiber (Three.js 3D Digital Twin) + Typed API Client         │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS / REST JSON + JWT Bearer Token
┌───────────────────────────────▼─────────────────────────────────────────┐
│                   API & Auth Layer (backend/app/api/)                    │
│  FastAPI Routers + Pydantic v2 Schemas + JWT RBAC Dependencies           │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────────┐
│                   Service Layer (backend/app/services/)                  │
│  supply_search_service.py (DB -> SupplyNetwork Adapter & Trace Persist)  │
│  fulfillment_service.py (Atomic Split-Order Fulfillment Orchestrator)    │
└──────────────┬────────────────────────────────────────┬─────────────────┘
               │                                        │
┌──────────────▼────────────────────┐    ┌──────────────▼─────────────────┐
│ Persistence (backend/app/         │    │ Pure AI Engine (backend/app/    │
│ models/ & repositories/)          │    │ ai_engine/)                    │
│ SQLAlchemy 2.0 + Alembic          │    │ ZERO FastAPI / SQLAlchemy /    │
│ PostgreSQL 16 (JSONB + Row Locks) │    │ Network / OS-IO imports        │
└───────────────────────────────────┘    └────────────────────────────────┘
```

---

## 2. Strict Boundary Rules

### A. Pure AI Engine Isolation (`backend/app/ai_engine/`)
* **Allowed imports:** Python standard library (`dataclasses`, `typing`, `math`, `heapq`, `collections`, `time`, `enum`) and intra-package imports within `app.ai_engine`.
* **Forbidden imports:** `fastapi`, `pydantic`, `sqlalchemy`, `psycopg`, `httpx`, `os`, or any module from `app.models`, `app.repositories`, `app.services`, or `app.api`.
* **Rationale:** Keeps BFS, DFS, UCS, A\*, and Split-Order logic 100% pure, deterministic, unit-testable in milliseconds, and cleanly demonstrable for AI course grading.

### B. Persistence Isolation (`backend/app/models/` & `backend/app/repositories/`)
* Repositories encapsulate all SQL queries and PostgreSQL row locking (`SELECT ... FOR UPDATE`).
* API routers must **never** issue raw SQL or direct `Session.query()` calls; they must delegate through services and repositories.
* Business transactions (such as multi-leg fulfillment across wholesale stores) execute atomically inside a single database transaction.

### C. Service Layer Adapter (`backend/app/services/`)
* Services translate ORM rows (`graph_nodes`, `graph_edges`, `stores`, `inventory`) into immutable `ai_engine.models.SupplyNetwork` snapshots.
* Services pass snapshots into `ai_engine.runner`, convert resulting `SearchResult` traces into Pydantic DTOs, and persist `supply_requests`, `search_runs`, and `search_run_legs`.

### D. API & RBAC Layer (`backend/app/api/` & `backend/app/core/`)
* FastAPI routers validate inputs with Pydantic v2, enforce JWT authentication and RBAC permissions (`RETAIL_MANAGER` vs. `SUPPLY_ADMIN`), invoke services, and map domain errors to explicit HTTP statuses (`400`, `401`, `403`, `404`, `409`).

### E. Frontend Layer (`frontend/src/`)
* Components must never call `fetch` directly inside UI primitives; all HTTP traffic goes through `src/api/` with centralized JWT header injection and typed DTOs mirroring `backend/app/schemas/`.
* 3D scene rendering (`src/components/network3d/`) is isolated from business state and controlled by props/replay state from `useSearchReplay`.

---

## 3. Target Directory Layout

```text
.
├── AGENTS.md
├── .env.example
├── docker-compose.yml
├── README.md
├── .agents/skills/
│   ├── implement-ai-algorithm/SKILL.md
│   ├── postgres-alembic-seed/SKILL.md
│   ├── subframe-and-3d-ui/SKILL.md
│   └── verify-full-stack/SKILL.md
├── docs/
│   ├── architecture.md
│   ├── state-space-spec.md
│   ├── database-schema.md
│   └── design-system.md
├── backend/
│   ├── AGENTS.md
│   ├── alembic/
│   ├── app/
│   │   ├── ai_engine/
│   │   │   ├── models.py
│   │   │   ├── heuristics.py
│   │   │   ├── state_space.py
│   │   │   ├── split_planner.py
│   │   │   ├── runner.py
│   │   │   └── algorithms/
│   │   │       ├── bfs.py
│   │   │       ├── dfs.py
│   │   │       ├── ucs.py
│   │   │       └── astar.py
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── api/
│   │   └── main.py
│   └── tests/
└── frontend/
    ├── AGENTS.md
    └── src/
        ├── api/
        ├── components/
        ├── context/
        ├── hooks/
        ├── pages/
        └── types/
```

---

## 4. Role-Based Access Control (RBAC) Matrix

| Capability | `RETAIL_MANAGER` | `SUPPLY_ADMIN` |
| :--- | :--- | :--- |
| View network topology & live inventory | Yes | Yes |
| Run AI Search / Compare All 4 for assigned retail store | Yes | Yes (any retail store) |
| Confirm & fulfill restock for assigned retail store | Yes | Yes (any retail store) |
| Edit retail reorder levels / local retail stock | Assigned store only | All stores |
| Edit wholesale inventory, pricing, or dispatch fees | No (`403`) | Yes |
| Toggle road `is_blocked` or `traffic_multiplier` | No (`403`) | Yes |
| Reset simulated road conditions | No (`403`) | Yes |
