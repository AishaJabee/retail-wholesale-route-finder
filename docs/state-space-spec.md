# AI State-Space & Search Algorithm Specification

This document defines the exact mathematical and algorithmic formulation for the Retail-to-Wholesale Intelligent Route Finder. **All four algorithms (BFS, DFS, UCS, A\*) MUST execute against this shared `SupplyProblem` abstraction with no hardcoded or precomputed routes.**

---

## 1. Formal State-Space Definition

### Graph $G = (V, E)$
* **Vertices ($V$):** Urban graph nodes identified by integer `node_id`. Every node has:
  * `node_type`: `INTERSECTION` | `RETAIL` | `WHOLESALE`
  * Geographic coordinates `(latitude, longitude)` used strictly for Haversine heuristic computation
  * 3D digital-twin coordinates `(x_coord, y_coord, z_coord)` used strictly for 3D visualization
* **Directed Edges ($E$):** Road segments `e = (u, v)` with:
  * `distance_km > 0`
  * `traffic_multiplier >= 1.0`
  * `toll_cost >= 0.0` (currency units)
  * `is_blocked: bool` (blocked edges are excluded from valid transitions)
  * Bidirectional streets are represented as two opposite directed edges; one-way avenues have only one directed edge.

### Initial State ($s_0$)
* For single-supplier search or Leg 1 of a split order: $s_0 = \text{retail\_node\_id}$ (the graph node of the requesting retail store).
* For subsequent legs $k > 1$ in a split order: $s_0^{(k)} = \text{last\_reached\_wholesale\_node\_id}$.
* For an optional return leg: $s_0^{(\text{ret})} = \text{final\_wholesale\_node\_id}$ with goal $\{\text{retail\_node\_id}\}$.

### Eligible Goal Predicate $\text{IsGoal}(n)$
Let $W$ be the set of active wholesale nodes. For a target `product_id` and remaining demand $q_{\text{rem}} > 0$:
* **Single-Supplier Mode** (`mode = SINGLE`, used whenever at least one wholesaler satisfies stock $\ge q_{\text{req}}$ OR `allow_split_order = False`):
  $$G_{\text{eligible}} = \{ w \in W \mid \text{available\_stock}(w, \text{product\_id}) \ge q_{\text{rem}} \}$$
* **Split-Order Pickup Leg Mode** (`mode = SPLIT_LEG`, used when no single wholesaler satisfies $q_{\text{req}}$ and `allow_split_order = True`):
  $$G_{\text{eligible}} = \{ w \in W \mid w \notin \text{already\_depleted} \land \text{available\_stock}(w, \text{product\_id}) > 0 \}$$
* **Return Leg Mode**:
  $$G_{\text{eligible}} = \{ \text{retail\_node\_id} \}$$

An out-of-stock or under-stocked wholesale node may still be **traversed** as a transit road node, but it does **not** satisfy `IsGoal(n)`.

### Transition Model $\text{Successors}(u)$
Returns all edges $e = (u, v) \in E$ where `e.is_blocked == False`, sorted deterministically by `(e.to_node_id, e.edge_id)` so BFS and DFS behave reproducibly across runs.

---

## 2. Step Cost & Optimization Modes

Let $B = 1.50$ (base logistics cost per effective kilometer, configurable constant `BASE_COST_PER_KM` in `ai_engine/models.py`).

### Mode A: `TRAVEL_COST` (Logistics Route Cost)
* **Edge travel cost:**
  $$c_{\text{travel}}(u, v) = \text{distance\_km}(u, v) \times \text{traffic\_multiplier}(u, v)$$
* **Path cost:** Sum of $c_{\text{travel}}(u, v)$ across traversed edges.
* **Procurement cost** (calculated post-path for reporting, excluded from search objective):
  $$P(w, q) = q \cdot \text{unit\_price}(w) + \text{dispatch\_fee}(w)$$

### Mode B: `LANDED_COST` (Commercial Route + Wholesale Procurement Cost)
* **Edge monetary travel cost:**
  $$c_{\text{transit}}(u, v) = \text{distance\_km}(u, v) \times \text{traffic\_multiplier}(u, v) \times B + \text{toll\_cost}(u, v)$$
* **Terminal procurement cost at goal $g \in G_{\text{eligible}}$:**
  * Let $q_{\text{alloc}}(g) = \min(q_{\text{rem}}, \text{available\_stock}(g))$.
  * In single-supplier mode ($q_{\text{alloc}} = q_{\text{rem}}$), we model the decision mathematically as connecting each $g \in G_{\text{eligible}}$ to a **virtual `SUPER_GOAL`** node with edge cost $P(g, q_{\text{alloc}}(g)) = q_{\text{alloc}}(g) \cdot \text{unit\_price}(g) + \text{dispatch\_fee}(g)$.
  * Equivalently in UCS and A\*: when popping a goal candidate $g \in G_{\text{eligible}}$, push a virtual goal transition `(g -> SUPER_GOAL)` with total score $g(g) + P(g, q_{\text{alloc}}(g))$ into the priority queue; **terminate only when `SUPER_GOAL` itself is popped**. This preserves 100% optimality when a slightly longer drive yields a cheaper unit price or lower dispatch fee!

---

## 3. Admissible & Consistent Heuristic $h(n)$ for A\*

Let $\text{HaversineKm}(n, g)$ be the great-circle distance in kilometers between node $n$ and node $g$ (Earth radius $R = 6371.0\text{ km}$). Since road distance $\ge$ straight-line distance and $\text{traffic\_multiplier} \ge 1.0$:

1. **In `TRAVEL_COST` Mode:**
   $$h_{\text{travel}}(n) = \min_{g \in G_{\text{eligible}}} \text{HaversineKm}(n, g)$$
   * **Admissible:** $h_{\text{travel}}(n) \le c^*_{\text{travel}}(n, g)$ because $\text{distance\_km} \ge \text{HaversineKm}$ and $\text{traffic\_multiplier} \ge 1.0$.
   * **Consistent:** $\text{HaversineKm}$ obeys the triangle inequality on the sphere, so $h(u) \le c(u, v) + h(v)$.

2. **In `LANDED_COST` Mode:**
   * For any node $n \neq \text{SUPER\_GOAL}$:
     $$h_{\text{landed}}(n) = \min_{g \in G_{\text{eligible}}} \Big( \text{HaversineKm}(n, g) \cdot B + P(g, q_{\text{alloc}}(g)) \Big)$$
   * For $\text{SUPER\_GOAL}$: $h_{\text{landed}}(\text{SUPER\_GOAL}) = 0$.
   * **Admissible & Consistent:** Because $P(g, q_{\text{alloc}}(g)) \ge 0$ is fixed per goal candidate and $\text{HaversineKm} \cdot B$ satisfies the triangle inequality, A\* expands dramatically fewer nodes than UCS while guaranteeing the identical optimal `LANDED_COST` route.

3. **In `RETURN` Leg Mode:**
   * `TRAVEL_COST`: $h(n) = \text{HaversineKm}(n, \text{retail\_node\_id})$.
   * `LANDED_COST`: $h(n) = \text{HaversineKm}(n, \text{retail\_node\_id}) \cdot B$.

---

## 4. Algorithm Behavioral Requirements

| Algorithm | Data Structure | Duplicate / Cycle Handling | Goal Test Timing | Optimality Guarantee |
| :--- | :--- | :--- | :--- | :--- |
| **BFS** | `collections.deque` (FIFO) | `visited` set checked on push (enqueue) | On push or pop (consistent per spec: check on pop for clean trace recording of active expansion) | Optimal in **hop count** only (ignores distance/traffic/price) |
| **DFS** | Python `list` (iterative LIFO stack) | `visited` set checked on pop (`if node in visited: continue`), push neighbors in reverse sorted order so lowest `to_node_id` is popped first | On pop | Complete on finite graphs; **non-optimal** |
| **UCS** | `heapq` min-heap `(g_cost, counter, node_id, parent, edge)` | `best_g` dict; skip popped entries with `g_cost > best_g[node_id]` | **Strictly on pop** (`SUPER_GOAL` on pop for `LANDED_COST`) | **Provably optimal** on positive step costs |
| **A\*** | `heapq` min-heap `(f_cost, h_cost, counter, g_cost, node_id, parent, edge)` | `best_g` dict; skip popped entries with `g_cost > best_g[node_id]` | **Strictly on pop** (`SUPER_GOAL` on pop for `LANDED_COST`) | **Provably optimal** with admissible/consistent $h$; tie-breaks on lower $h$ then FIFO counter |

---

## 5. Sequential Multi-Stop Split-Order Restock

If `allow_split_order == True` and **no single active wholesaler** has `stock >= requested_qty`:
1. **Feasibility Pre-Check:** Verify $\sum_{w \in W} \text{available\_stock}(w) \ge q_{\text{req}}$. If false, return `goal_reached = False` with `failure_reason = "INSUFFICIENT_NETWORK_STOCK"`.
2. **Iterative Pickup Legs:**
   * Initialize `current_node = retail_node_id`, `remaining_qty = requested_qty`, and mutable working copy `virtual_stock` of wholesale stocks.
   * While `remaining_qty > 0`:
     * Build `SupplyProblem` with `s0 = current_node`, `mode = SPLIT_LEG`, and `virtual_stock`.
     * Run the **user-selected algorithm** (`BFS`, `DFS`, `UCS`, or `ASTAR`) to reach an eligible wholesaler $w^*$.
     * Allocate $q_{\text{leg}} = \min(\text{remaining\_qty}, \text{virtual\_stock}[w^*])$.
     * Deduct $q_{\text{leg}}$ from `virtual_stock[w^*]` and `remaining_qty`.
     * Record the `LegResult` (including full `visited_order` and `frontier_snapshots`).
     * Set `current_node = w^*`.
3. **Optional Return Leg:** If `include_return_leg == True`, run the same chosen algorithm from final `current_node` back to `retail_node_id` and record as `leg_type = RETURN`.
4. **Aggregate Metrics:** Sum `hop_count`, `route_distance_km`, `route_travel_cost`, `procurement_cost`, `total_landed_cost`, `nodes_expanded`, and `execution_time_ms`; take `max(max_frontier_size)` across legs.

---

## 6. Execution Trace Schema (Required for 3D Replay)

Every executed leg must emit a `LegTrace`:
* `visited_order: list[int]` — Ordered sequence of `node_id`s popped/expanded.
* `expanded_edges: list[int]` — Ordered `edge_id`s relaxed/inspected during search.
* `frontier_snapshots: list[dict]` — Captured at every expansion step:
  ```json
  {
    "step": 0,
    "current_node_id": 1,
    "frontier_node_ids": [2, 5, 7],
    "closed_node_ids": [1]
  }
  ```
*Note: Virtual `SUPER_GOAL` nodes are internal to UCS/A\* tie-breaking and MUST NOT leak into `path_node_ids`, `visited_order`, or `frontier_snapshots`.*
