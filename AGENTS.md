# Retail-to-Wholesale Intelligent Route Finder — Workspace Rules

All agents working in this repository must follow these governance rules.

## 1. Mandatory Context Reading
- Before modifying or creating any module, read the relevant spec in `docs/`:
  - [System Architecture](docs/architecture.md)
  - [AI State-Space Specification](docs/state-space-spec.md)
  - [PostgreSQL Database Schema](docs/database-schema.md)
  - [Design System](docs/design-system.md)
- Read existing files in the target directory before writing new code so conventions and interfaces remain consistent.

## 2. Architectural Integrity
- **Respect strict layer boundaries:**
  - `backend/app/ai_engine/` MUST remain 100% pure Python (zero FastAPI, SQLAlchemy, Pydantic, HTTP, or database imports).
  - Never hardcode routes, skip search execution, or replace BFS/DFS/UCS/A\* with SQL shortcuts.
  - Repositories own SQL and row locking; services orchestrate; routers validate and map HTTP status codes.
- **No unauthorized architecture or dependency changes:** Do not introduce extra frameworks, ORMs, state managers, or external map/auth SaaS services without explicit user approval.
- **Preserve working code:** Never overwrite or delete functioning, verified code outside your current phase scope without explicit justification.

## 3. Clarification & Honesty
- If requirements, edge cases, or schema expectations are ambiguous, ask the user before assuming.
- Never claim tests pass or features work unless you ran the commands after your final edit and observed passing output.

## 4. Verification & Documentation Gates
- Every phase must pass its relevant test suite (`pytest` for backend, `tsc --noEmit` and `npm run build` for frontend) before declaring completion.
- Update relevant documentation in `docs/` or `README.md` whenever public APIs, environment variables, or schema details change.
