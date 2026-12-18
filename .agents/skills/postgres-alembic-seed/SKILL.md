---
name: postgres-alembic-seed
description: >-
  Use this skill when creating or modifying PostgreSQL SQLAlchemy 2.0 ORM models, Alembic migrations,
  idempotent 3D city network seed scripts, or transactional inventory repositories in backend/.
---

# PostgreSQL, Alembic & Seeding Runbook

## 1. Pre-Flight Checks
1. Read `docs/database-schema.md` and `.env.example`.
2. Verify PostgreSQL 16 is running and healthy:
   ```bash
   docker compose up -d
   docker compose ps
   ```

## 2. Schema & Migration Rules
1. Define all 9 tables using SQLAlchemy 2.0 typed `Mapped[...]` declarative models with explicit `CheckConstraint`s (notably `quantity >= 0`, `distance_km > 0`, `traffic_multiplier >= 1.0`).
2. Use `sqlalchemy.dialects.postgresql.JSONB` for `path_node_ids_json`, `path_edge_ids_json`, `visited_order_json`, and `frontier_snapshots_json` on `search_run_legs`.
3. Generate and inspect Alembic migrations rather than relying solely on `Base.metadata.create_all()` in production paths:
   ```bash
   alembic revision --autogenerate -m "<description>"
   alembic upgrade head
   ```

## 3. Deterministic Idempotent Seeding (`app/db/seed.py`)
1. Seeding must be safe to run multiple times without creating duplicate stores, nodes, edges, products, or users (`UPSERT` / check-by-unique-code).
2. Ensure seeded graph topology includes:
   - `3` Retail branches + `6` Wholesale warehouses + `21+` Intersections (`30+` total nodes) with non-overlapping 3D `(x_coord, y_coord, z_coord)` coordinates aligned consistently with `(latitude, longitude)`.
   - `55+` directed edges including intentional one-way avenues, varied distances, traffic multipliers, and selective tolls so BFS (fewest hops), DFS (deep detour), UCS (optimal wide expansion), and A\* (goal-directed optimal) clearly diverge.
   - Stock configurations demonstrating both **single-supplier selection** and **multi-stop split-order restock**, plus retail low-stock alerts.

## 4. Transactional Fulfillment Rules
1. Lock rows with `.with_for_update()` ordered deterministically by `inventory.id` before deducting wholesale stock and crediting retail stock.
2. Verify `all(inv.quantity >= leg.allocated_quantity)` inside the transaction; raise conflict and roll back atomically if any wholesaler lacks stock.

## 5. Verification
Run repository tests against PostgreSQL:
```bash
pytest backend/tests/test_repositories.py -v
```
