import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Boxes,
  Compass,
  History,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Radar,
  Store,
  X,
} from "lucide-react";

import { useAuth } from "../../context/AuthContext";
import { cn } from "../../lib/cn";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Select } from "../ui/Input";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/lab", label: "3D AI Route Lab", icon: Compass },
  { to: "/inventory", label: "Inventory Matrix", icon: Boxes },
  { to: "/history", label: "Request History", icon: History },
] as const;

export function AppShell() {
  const {
    user,
    isAdmin,
    retailStores,
    activeRetailStoreId,
    activeRetailStore,
    setActiveRetailStoreId,
    logout,
  } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-slate-900/95 p-4">
      <div className="space-y-6">
        {/* Brand Header */}
        <div className="flex items-center justify-between px-1">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-500/15 text-cyan-400 shadow-sm shadow-cyan-500/20">
              <Radar className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-slate-50">SupplyTwin AI</h1>
              <p className="tabular-mono text-[11px] text-slate-400">3D Route &amp; Supply Lab</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100 lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Active Initial State (s0) Store Switcher */}
        <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-400">
              <Store className="h-3.5 w-3.5" />
              Initial State (s₀)
            </span>
            {!isAdmin ? (
              <span className="inline-flex items-center gap-1 text-[10px] text-slate-400">
                <Lock className="h-3 w-3" />
                Scoped
              </span>
            ) : null}
          </div>

          {isAdmin ? (
            <Select
              aria-label="Active retail store"
              value={activeRetailStoreId ?? ""}
              onChange={(e) => {
                const nextId = Number(e.target.value);
                if (!Number.isNaN(nextId)) {
                  setActiveRetailStoreId(nextId);
                }
              }}
              className="h-8 text-xs"
            >
              {retailStores.map((store) => (
                <option key={store.id} value={store.id}>
                  {store.code} — {store.name}
                </option>
              ))}
            </Select>
          ) : (
            <div className="rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-2">
              <p className="tabular-mono text-xs font-semibold text-slate-100">
                {activeRetailStore?.code ?? user?.assigned_store_code ?? "RET-DT"}
              </p>
              <p className="truncate text-[11px] text-slate-400">
                {activeRetailStore?.name ?? user?.assigned_store_name ?? "Assigned Branch"}
              </p>
            </div>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="space-y-1" aria-label="Main navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "border border-cyan-500/30 bg-cyan-500/15 text-cyan-300 shadow-sm"
                    : "text-slate-400 hover:bg-slate-800/80 hover:text-slate-100"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      {/* User Footer */}
      <div className="space-y-3 border-t border-slate-800 pt-4">
        <div className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-3">
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-xs font-semibold text-slate-100">
              {user?.full_name ?? "Authenticated User"}
            </p>
            <Badge tone={isAdmin ? "cyan" : "indigo"}>
              {isAdmin ? "ADMIN" : "MANAGER"}
            </Badge>
          </div>
          <p className="mt-1 truncate text-[11px] text-slate-400">{user?.email}</p>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={logout}
          className="w-full justify-start text-slate-400 hover:text-red-300"
        >
          <LogOut className="h-4 w-4" />
          Sign Out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800/90 lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer Overlay */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-64 border-r border-slate-800">
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Compact Mobile Header */}
        <header className="flex h-14 items-center justify-between border-b border-slate-800/90 bg-slate-900/80 px-4 lg:hidden">
          <div className="flex items-center gap-2">
            <Radar className="h-5 w-5 text-cyan-400" />
            <span className="text-sm font-bold text-slate-50">SupplyTwin AI</span>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
        </header>

        <main className="flex-1 p-5 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
