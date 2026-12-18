# UI & 3D Digital Twin Design System

Visual source of truth for **Subframe UI layouts**, Tailwind CSS styling, Recharts analytics, and the **Three.js / React Three Fiber 3D Supply Network**.

---

## 1. Aesthetic Direction: "Precision Logistics Command"

* **Theme Tone:** High-contrast dark command cockpit (`#0B1120` canvas) paired with crisp elevated slate surfaces (`#111827` / `#1E293B`), subtle 1px borders (`rgba(148, 163, 184, 0.16)`), and vibrant semantic telemetry colors reserved strictly for status, AI search states, and route legs.
* **Typography:**
  * **UI & Headings:** `Inter` (`font-sans`), crisp weights `500`–`700`, tight tracking on KPI numerals.
  * **Telemetry, SKUs, Costs, Node Codes, Metrics:** `JetBrains Mono` (`font-mono`), `tabular-nums` on all prices, distances, node counts, and timestamps so columns align cleanly during comparisons.

---

## 2. Color Palette & Semantic Tokens

| Role | Hex | Tailwind Token Equivalent | Usage |
| :--- | :--- | :--- | :--- |
| **App Canvas** | `#0B1120` | `bg-slate-950` | Primary viewport & 3D scene backdrop |
| **Surface / Card** | `#111827` | `bg-slate-900` | Panels, sidebars, KPI cards, drawers |
| **Elevated Surface** | `#1E293B` | `bg-slate-800` | Table headers, hover states, popovers |
| **Border Subtle** | `#334155` | `border-slate-700/60` | Card dividers & input outlines |
| **Text Primary** | `#F8FAFC` | `text-slate-50` | Headings, active values |
| **Text Secondary** | `#94A3B8` | `text-slate-400` | Labels, metadata, axis ticks |
| **Brand Accent (Retail / Primary CTA)** | `#06B6D4` | `cyan-500` | Primary actions, active retail beacon ($s_0$) |
| **Eligible / Optimal / Success** | `#10B981` | `emerald-500` | Sufficient wholesale stock, goal reached, fulfilled |
| **Partial / Frontier / Split Warning** | `#F59E0B` | `amber-500` | Partial wholesale stock (split-eligible), frontier nodes |
| **Visited / Closed Set** | `#6366F1` | `indigo-500` | Explored nodes during AI replay |
| **Current Expanding Node** | `#EC4899` | `pink-500` | Active popped node at current replay step |
| **Blocked / Stockout / Error** | `#EF4444` | `red-500` | Blocked roads, out-of-stock warehouses, failed runs |

---

## 3. 3D Digital Twin Visual Encoding

The `<SupplyNetwork3D />` canvas must clearly communicate graph state at a glance—both in **3D Isometric Orbit** mode and **2D Top-Down Graph** mode:

### 3.1 Nodes & Buildings
| Entity | 3D Geometry | Color & Dynamic Indicator |
| :--- | :--- | :--- |
| **Active Retail Store ($s_0$)** | Stepped command tower + rotating ring halo | **Cyan (`#06B6D4`)** glowing beacon + floating `s0` badge |
| **Other Retail Branches** | Low-profile prism building | **Slate Blue (`#38BDF8` muted)** |
| **Eligible Wholesale ($stock \ge q$)** | Warehouse block + tall vertical 3D fill bar | **Emerald (`#10B981`)** fill bar scaled to stock ratio |
| **Partial Wholesale ($0 < stock < q$)** | Warehouse block + partial vertical 3D fill bar | **Amber (`#F59E0B`)** bar; shows split-order eligibility |
| **Empty Wholesale ($stock = 0$)** | Darkened warehouse silhouette + low red ring | **Red/Slate (`#EF4444` outline)**; clearly shows non-goal transit node |
| **Road Intersection** | Sleek beveled cylinder junction pad | Neutral **Slate (`#475569`)** when unvisited |

### 3.2 AI Search Replay States (Layered on Nodes)
* **Closed / Visited Set:** Node ring & halo illuminate in **Indigo (`#6366F1`)**.
* **Frontier / Open Set:** Node emits a gentle vertical pulsing **Amber (`#F59E0B`)** beacon.
* **Active Current Node (step $t$):** Bright **Magenta/Pink (`#EC4899`)** vertical beam + floating step pill.

### 3.3 Road Edges & Multi-Leg Split Routes
* **Normal Road:** Subtle slate/steel tube (`#475569`) weighted slightly by capacity; traffic congestion tints toward **Orange/Amber** as `traffic_multiplier` increases (`1.0` = cool slate, `1.5` = amber, `2.0+` = orange-red).
* **One-Way Avenue:** Animated directional chevron/pulse traveling along `from_node -> to_node`.
* **Blocked Road (`is_blocked = True`):** Translucent dashed **Red (`#EF4444`)** line with a glowing X barrier marker at midpoint.
* **Selected Route Legs:** Elevated glowing spline/tube above the road network:
  * **Pickup Leg 1:** **Emerald (`#10B981`)** animated flow beam.
  * **Pickup Leg 2+ (Split Order):** **Sky/Cyan (`#38BDF8`)** or **Violet (`#A855F7`)** distinct leg beams with `LEG 1`, `LEG 2` midpoint tags.
  * **Return Leg:** Dashed **Teal (`#14B8A6`)** beam returning to $s_0$.

---

## 4. Layout & Navigation Architecture

* **Persistent Left Sidebar (240px collapsible):** Brand logo, Active Retail Store badge/switcher, 4 navigation routes (`Dashboard`, `3D AI Route Lab`, `Inventory Matrix`, `Request History`), User role pill (`RETAIL_MANAGER` / `SUPPLY_ADMIN`), Sign Out button.
* **3D AI Route Lab Split Layout:**
  * **Top Command Bar:** Product selector, Quantity input, Optimization Mode (`Travel Cost` vs. `Landed Cost`), `Allow Split-Order` switch, `Return Leg` switch, Algorithm selector (`BFS`, `DFS`, `UCS`, `ASTAR`), `Run Search`, and `Compare All 4`.
  * **Center Viewport (~65% width):** `<SupplyNetwork3D />` canvas with top-right overlay toolbar (`3D Orbit` / `2D Top-Down` toggle, `Reset Camera`, `Reset Traffic`, compact Color Legend) and bottom floating **Replay Scrubber** (`Play/Pause`, `Step Back/Fwd`, `Speed`, `Leg Filter`).
  * **Right Telemetry Drawer (~35% width):** Tabbed inspector (`Route & Fulfillment` | `4-Algorithm Comparison` | `Edge Disruption Controls`).
