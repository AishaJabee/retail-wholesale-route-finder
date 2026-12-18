---
name: subframe-and-3d-ui
description: >-
  Use this skill when designing screens with Subframe MCP tools or building React, TypeScript,
  Tailwind CSS, Recharts, and Three.js (@react-three/fiber) 3D Digital Twin views in frontend/.
---

# Subframe & 3D Supply Digital Twin UI Runbook

## 1. Pre-Flight Checks
1. Read `docs/design-system.md` and `backend/app/schemas/` to align exact color tokens, typography (`Inter` + `JetBrains Mono`), and API DTOs.
2. Ensure `frontend/AGENTS.md` rules are followed.

## 2. Subframe Design Workflow (For Pages & Layouts)
1. Use Subframe MCP tools (`get_onboarding_guidance` if first use, `list_projects` / `get_project_info`, `create_page` / `edit_page`) to design and preview commercial layouts for:
   - Login / Role Demo Portal
   - App Shell + Retail Dashboard
   - Inventory Matrix
   - Request History & Analytics Cards
2. Capture and inspect `screenshot_page` outputs before extracting clean React + Tailwind components into `frontend/src/`.
3. Call `open_subframe` after modifying Subframe designs so the user can review them.

## 3. 3D Digital Twin Scene Rules (`<SupplyNetwork3D />`)
1. Use `@react-three/fiber` + `@react-three/drei` with clean component isolation:
   - `CityGrid.tsx`: Zone base plates and subtle grid reference.
   - `StoreNodeMesh.tsx`: Distinct geometries for Retail Beacons (`s0`), Wholesale Warehouses (vertical 3D stock fill bars colored Emerald/Amber/Red), and Intersections.
   - `RoadEdgeMesh.tsx`: Elevated tubes reflecting `traffic_multiplier`, directional one-way flow pulses, blocked red barriers, and selectable click hitboxes.
   - `RouteReplayOverlay.tsx`: Closed-set indigo halos, frontier amber pulses, active node magenta beam, and distinct glowing leg splines (`Leg 1`, `Leg 2+`, `Return`).
2. Always provide a 1-click **Camera Preset Switcher** (`3D Isometric Orbit` vs. `2D Top-Down Graph`) so users can inspect pure graph structure effortlessly.

## 4. Verification
Run typechecking and production build after every UI slice:
```bash
cd frontend
npx tsc --noEmit
npm run build
```
