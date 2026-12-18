---
name: implement-ai-algorithm
description: >-
  Use this skill when implementing, debugging, or testing BFS, DFS, Uniform Cost Search (UCS), A*,
  Haversine heuristics, SupplyProblem state-space models, or the sequential multi-stop split-order
  planner inside backend/app/ai_engine/.
---

# Implement AI Search Algorithm Runbook

## 1. Pre-Flight Checks
1. Read `docs/architecture.md` and `docs/state-space-spec.md`.
2. Confirm zero imports from `fastapi`, `sqlalchemy`, `pydantic`, `psycopg`, `os`, or other backend layers inside `backend/app/ai_engine/`.

## 2. State-Space & Invariants Checklist
1. **Deterministic Ordering:** `SupplyProblem.successors(node_id)` must exclude edges with `is_blocked == True` and sort outgoing edges deterministically by `(to_node_id, edge_id)`.
2. **Goal Check Timing:**
   - **UCS & A\*:** MUST check `is_goal(node_id)` **strictly when popping** from the priority queue, never when pushing.
   - In `LANDED_COST` mode, when popping an eligible goal node `g`, push `(g -> SUPER_GOAL)` with edge cost `procurement_cost(g, allocated_qty)` onto the heap, and terminate only when `SUPER_GOAL` is popped.
   - Never expose virtual `SUPER_GOAL` IDs in `path_node_ids`, `visited_order`, or `frontier_snapshots`.
3. **Admissible & Consistent Heuristic (`heuristics.py`):**
   - `TRAVEL_COST`: `min(haversine_km(n, g) for g in eligible_goals)`. Requires `traffic_multiplier >= 1.0`.
   - `LANDED_COST`: `min(haversine_km(n, g) * BASE_COST_PER_KM + procurement_cost(g, alloc_qty) for g in eligible_goals)`.
   - `RETURN` leg: `haversine_km(n, retail_node_id)` (multiplied by `BASE_COST_PER_KM` in `LANDED_COST`).
4. **Trace Recording (`LegTrace`):**
   - Record `visited_order` in exact pop/expansion sequence.
   - Capture `frontier_snapshots` at every step with `step`, `current_node_id`, `frontier_node_ids` (unique sorted or heap order), and `closed_node_ids`.
5. **Split-Order Restock (`split_planner.py`):**
   - If >=1 active wholesaler has `stock >= requested_qty` (or `allow_split_order == False`), execute single-supplier search.
   - Otherwise, verify combined wholesale stock `>= requested_qty` and iteratively execute the **selected algorithm** leg-by-leg from `current_node` to any wholesaler with remaining `virtual_stock > 0` until `remaining_qty == 0`, followed by optional `RETURN` leg.

## 3. Verification
Run unit tests and verify every invariant:
```bash
pytest backend/tests/test_ai_engine.py -v
```
Verify:
- `UCS` and `A*` produce identical optimal costs in both `TRAVEL_COST` and `LANDED_COST` modes.
- `A*` `nodes_expanded <= UCS` `nodes_expanded` on multi-hop graphs.
- Out-of-stock wholesalers are traversed as transit nodes, never selected as goals.
- Blocked edges trigger dynamic rerouting or `NO_PATH` when disconnected.
