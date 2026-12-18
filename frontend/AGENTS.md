# Frontend Rules (`frontend/`)

Applies to all React, TypeScript, Tailwind CSS, Subframe, and Three.js code under `frontend/`.

## 1. Design System & Subframe Workflow
- Treat `docs/design-system.md` as the visual source of truth (Precision Logistics Command dark slate theme, semantic node/edge colors, `Inter` + `JetBrains Mono`).
- Use Subframe MCP tools for designing and exporting structured dashboard, table, and layout components before coding UI views.
- Activate the `subframe-and-3d-ui` skill whenever building pages, Subframe layouts, or Three.js 3D components.

## 2. Type Safety & API Isolation
- Mirror `backend/app/schemas/` strictly in `src/types/`. Avoid `any`.
- Never call `fetch()` directly inside React components or 3D meshes; route all network calls through `src/api/` with centralized JWT Bearer injection and `401` handling.

## 3. 3D Scene Separation
- Keep `<SupplyNetwork3D />` (`@react-three/fiber` + `@react-three/drei`) modular and driven purely by props and `useSearchReplay` state.
- Support both **3D Isometric Orbit** and **2D Top-Down Graph** camera presets.

## 4. Verification Gate
- Run `npx tsc --noEmit` and `npm run build` after frontend edits and verify zero errors.
