# PostgreSQL Database Schema (9 Tables)

Database Engine: **PostgreSQL 16** via SQLAlchemy 2.0 (`psycopg` v3 driver) + Alembic migrations.

---

## 1. Entity Relationship Overview

```text
graph_nodes 1──< graph_edges >──1 graph_nodes
     ▲
     │ 1:1
  stores 1──< users
     │
     ├──< inventory >──1 products
     │
     ├──< supply_requests >──1 products
               │
               └──< search_runs 1──< search_run_legs
```

---

## 2. Table Specifications

### 2.1 `users`
Stores authenticated retail managers and supply administrators.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `email` | `VARCHAR(255)` | `UNIQUE NOT NULL` | Indexed login identifier |
| `full_name` | `VARCHAR(120)` | `NOT NULL` | |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Argon2 hash via `pwdlib` |
| `role` | `VARCHAR(32)` | `NOT NULL CHECK (role IN ('RETAIL_MANAGER', 'SUPPLY_ADMIN'))` | RBAC enforcement |
| `assigned_store_id` | `INTEGER` | `FK -> stores.id ON DELETE SET NULL` | Required for `RETAIL_MANAGER` |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |

---

### 2.2 `graph_nodes`
Urban road network vertices carrying both geographic coords (for Haversine heuristic) and 3D digital-twin coords (for Three.js rendering).

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `code` | `VARCHAR(32)` | `UNIQUE NOT NULL` | e.g., `RET-DT`, `WH-HARBOR`, `INT-04` |
| `label` | `VARCHAR(120)` | `NOT NULL` | Human-readable intersection/store label |
| `node_type` | `VARCHAR(24)` | `NOT NULL CHECK (node_type IN ('INTERSECTION', 'RETAIL', 'WHOLESALE'))` | |
| `latitude` | `DOUBLE PRECISION` | `NOT NULL` | Used by `heuristics.py` |
| `longitude` | `DOUBLE PRECISION` | `NOT NULL` | Used by `heuristics.py` |
| `x_coord` | `DOUBLE PRECISION` | `NOT NULL` | 3D scene X position |
| `y_coord` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | 3D scene elevation |
| `z_coord` | `DOUBLE PRECISION` | `NOT NULL` | 3D scene Z position |
| `zone` | `VARCHAR(64)` | `NOT NULL` | e.g., `DOWNTOWN`, `HARBOR`, `NORTH_IND`, `MIDTOWN` |

---

### 2.3 `graph_edges`
Directed road links between `graph_nodes`. Bidirectional streets use two rows `(u -> v)` and `(v -> u)`.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `from_node_id` | `INTEGER` | `NOT NULL FK -> graph_nodes.id ON DELETE CASCADE` | Indexed |
| `to_node_id` | `INTEGER` | `NOT NULL FK -> graph_nodes.id ON DELETE CASCADE` | Indexed |
| `road_name` | `VARCHAR(120)` | `NOT NULL` | |
| `distance_km` | `DOUBLE PRECISION` | `NOT NULL CHECK (distance_km > 0)` | Positive physical length |
| `traffic_multiplier` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 1.0 CHECK (traffic_multiplier >= 1.0)` | Admissibility invariant requires `>= 1.0` |
| `toll_cost` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0 CHECK (toll_cost >= 0.0)` | Currency toll |
| `is_blocked` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Live simulation toggle |
| `is_one_way` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Visualized with directional flow arrows |

*Constraint:* `CHECK (from_node_id <> to_node_id)`, `UNIQUE (from_node_id, to_node_id)`.

---

### 2.4 `stores`
Retail and wholesale business entities mapped 1:1 to a `graph_nodes` vertex.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `code` | `VARCHAR(32)` | `UNIQUE NOT NULL` | e.g., `RET-01`, `WH-01` |
| `name` | `VARCHAR(140)` | `NOT NULL` | |
| `store_type` | `VARCHAR(24)` | `NOT NULL CHECK (store_type IN ('RETAIL', 'WHOLESALE'))` | |
| `address` | `VARCHAR(255)` | `NOT NULL` | |
| `node_id` | `INTEGER` | `UNIQUE NOT NULL FK -> graph_nodes.id` | Physical node on road graph |
| `base_dispatch_fee` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0 CHECK (base_dispatch_fee >= 0.0)` | Wholesale handling fee |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | |

---

### 2.5 `products`
Master SKU catalog shared across retail and wholesale stores.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `sku` | `VARCHAR(48)` | `UNIQUE NOT NULL` | |
| `name` | `VARCHAR(140)` | `NOT NULL` | |
| `category` | `VARCHAR(64)` | `NOT NULL` | Beverages, Dairy, Pantry, Household |
| `unit` | `VARCHAR(24)` | `NOT NULL` | e.g., `cases`, `crates`, `units` |
| `base_retail_price` | `DOUBLE PRECISION` | `NOT NULL CHECK (base_retail_price >= 0.0)` | |
| `default_reorder_level` | `INTEGER` | `NOT NULL DEFAULT 25 CHECK (default_reorder_level >= 0)` | |

---

### 2.6 `inventory`
Store-level product stock, reorder thresholds, and supplier wholesale pricing.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `store_id` | `INTEGER` | `NOT NULL FK -> stores.id ON DELETE CASCADE` | |
| `product_id` | `INTEGER` | `NOT NULL FK -> products.id ON DELETE CASCADE` | |
| `quantity` | `INTEGER` | `NOT NULL CHECK (quantity >= 0)` | Hard non-negative DB invariant |
| `reorder_level` | `INTEGER` | `NOT NULL DEFAULT 20 CHECK (reorder_level >= 0)` | Low-stock alert trigger for retail |
| `wholesale_unit_price` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0 CHECK (wholesale_unit_price >= 0.0)` | Used in `LANDED_COST` search |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Auto-updated on mutation |

*Constraint:* `UNIQUE (store_id, product_id)`.

---

### 2.7 `supply_requests`
Tracks every restock search request submitted by a retail manager or admin and its fulfillment status.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `request_code` | `VARCHAR(36)` | `UNIQUE NOT NULL` | e.g., `REQ-20261217-0001` |
| `created_by_user_id` | `INTEGER` | `NOT NULL FK -> users.id` | |
| `retail_store_id` | `INTEGER` | `NOT NULL FK -> stores.id` | Defines initial state $s_0$ |
| `product_id` | `INTEGER` | `NOT NULL FK -> products.id` | |
| `requested_quantity` | `INTEGER` | `NOT NULL CHECK (requested_quantity > 0)` | |
| `allow_split_order` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Permits multi-stop pickup |
| `include_return_leg` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Includes final supplier -> retail leg |
| `is_split_order` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | True if selected run uses >1 pickup leg |
| `optimization_mode` | `VARCHAR(24)` | `NOT NULL CHECK (optimization_mode IN ('TRAVEL_COST', 'LANDED_COST'))` | |
| `selected_algorithm` | `VARCHAR(16)` | `NOT NULL CHECK (selected_algorithm IN ('BFS', 'DFS', 'UCS', 'ASTAR'))` | Active/primary chosen algorithm |
| `status` | `VARCHAR(24)` | `NOT NULL CHECK (status IN ('ROUTED', 'FULFILLED', 'CANCELLED'))` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |
| `fulfilled_at` | `TIMESTAMPTZ` | `NULL` | Timestamp of atomic stock transfer |

---

### 2.8 `search_runs`
Stores the aggregate metrics for each algorithm executed for a `supply_requests` record (1 row for single search, 4 rows for `Compare All 4`).

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `request_id` | `INTEGER` | `NOT NULL FK -> supply_requests.id ON DELETE CASCADE` | Indexed |
| `algorithm` | `VARCHAR(16)` | `NOT NULL CHECK (algorithm IN ('BFS', 'DFS', 'UCS', 'ASTAR'))` | |
| `optimization_mode` | `VARCHAR(24)` | `NOT NULL` | |
| `goal_reached` | `BOOLEAN` | `NOT NULL` | |
| `failure_reason` | `VARCHAR(64)` | `NULL` | e.g., `INSUFFICIENT_NETWORK_STOCK`, `NO_PATH` |
| `is_split_result` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | |
| `total_hop_count` | `INTEGER` | `NOT NULL DEFAULT 0` | |
| `total_distance_km` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `total_travel_cost` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `total_procurement_cost` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `total_landed_cost` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `total_nodes_expanded` | `INTEGER` | `NOT NULL DEFAULT 0` | |
| `max_frontier_size` | `INTEGER` | `NOT NULL DEFAULT 0` | |
| `execution_time_ms` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | |

---

### 2.9 `search_run_legs`
Stores each individual path leg (e.g., `Leg 1: Retail -> WH-A`, `Leg 2: WH-A -> WH-B`, `Leg 3: WH-B -> Retail`) and its JSONB search trace for 3D replay.

| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | |
| `search_run_id` | `INTEGER` | `NOT NULL FK -> search_runs.id ON DELETE CASCADE` | Indexed |
| `leg_order` | `INTEGER` | `NOT NULL CHECK (leg_order >= 1)` | `1, 2, ...` |
| `leg_type` | `VARCHAR(16)` | `NOT NULL CHECK (leg_type IN ('PICKUP', 'RETURN'))` | |
| `from_node_id` | `INTEGER` | `NOT NULL FK -> graph_nodes.id` | |
| `to_node_id` | `INTEGER` | `NOT NULL FK -> graph_nodes.id` | |
| `wholesale_store_id` | `INTEGER` | `NULL FK -> stores.id` | Null on `RETURN` leg |
| `allocated_quantity` | `INTEGER` | `NOT NULL DEFAULT 0 CHECK (allocated_quantity >= 0)` | Quantity picked up on this leg |
| `unit_price` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | Snapshot price at search time |
| `dispatch_fee` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | Snapshot fee at search time |
| `leg_distance_km` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `leg_travel_cost` | `DOUBLE PRECISION` | `NOT NULL DEFAULT 0.0` | |
| `nodes_expanded` | `INTEGER` | `NOT NULL DEFAULT 0` | |
| `path_node_ids_json` | `JSONB` | `NOT NULL DEFAULT '[]'` | Ordered `list[int]` |
| `path_edge_ids_json` | `JSONB` | `NOT NULL DEFAULT '[]'` | Ordered `list[int]` |
| `visited_order_json` | `JSONB` | `NOT NULL DEFAULT '[]'` | Ordered `list[int]` |
| `frontier_snapshots_json` | `JSONB` | `NOT NULL DEFAULT '[]'` | List of step snapshot objects |

*Constraint:* `UNIQUE (search_run_id, leg_order)`.

---

## 3. Transactional Fulfillment Rules

When fulfilling a `supply_requests` row:
1. Lock the `supply_requests` row (`FOR UPDATE`) and verify `status == 'ROUTED'`.
2. Load the matching `search_runs` row (`algorithm == selected_algorithm`) and its `PICKUP` legs.
3. Sort involved `(store_id, product_id)` inventory rows deterministically by `inventory.id` and acquire `SELECT ... FOR UPDATE` locks to avoid deadlocks.
4. Verify every wholesale pickup allocation satisfies `inventory.quantity >= leg.allocated_quantity`. If any fails, rollback immediately and return HTTP `409 Conflict`.
5. Decrement each wholesale inventory row, increment (or insert) the retail store's inventory row, set `supply_requests.status = 'FULFILLED'`, set `fulfilled_at = NOW()`, and commit.
