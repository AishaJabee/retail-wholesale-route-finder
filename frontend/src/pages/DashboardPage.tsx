import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitBranch,
  Network,
  Package,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

import { catalogApi } from "../api/catalogApi";
import { ApiError } from "../api/client";
import { networkApi } from "../api/networkApi";
import { supplyApi } from "../api/supplyApi";
import { useAuth } from "../context/AuthContext";
import type { LowStockAlertOut, ProductOut, StoreOut } from "../types/catalog";
import type { NetworkTopologyOut } from "../types/network";
import type { SupplyRequestOut } from "../types/supply";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardHeader } from "../components/ui/Card";
import { StatCard } from "../components/ui/StatCard";

export function DashboardPage() {
  const { activeRetailStoreId, activeRetailStore } = useAuth();
  const navigate = useNavigate();

  const [products, setProducts] = useState<ProductOut[]>([]);
  const [stores, setStores] = useState<StoreOut[]>([]);
  const [alerts, setAlerts] = useState<LowStockAlertOut[]>([]);
  const [requests, setRequests] = useState<SupplyRequestOut[]>([]);
  const [topology, setTopology] = useState<NetworkTopologyOut | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [productsRes, storesRes, alertsRes, requestsRes, topologyRes] = await Promise.all([
        catalogApi.getProducts(),
        catalogApi.getStores(),
        catalogApi.getLowStockAlerts(activeRetailStoreId),
        supplyApi.listRequests(activeRetailStoreId, 50),
        networkApi.getTopology(),
      ]);
      setProducts(productsRes);
      setStores(storesRes);
      setAlerts(alertsRes);
      setRequests(requestsRes);
      setTopology(topologyRes);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.detail : "Failed to load dashboard telemetry from API."
      );
    } finally {
      setIsLoading(false);
    }
  }, [activeRetailStoreId]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const metrics = useMemo(() => {
    const routedRequests = requests.filter((r) => r.status === "ROUTED");
    const splitRouted = routedRequests.filter((r) => r.is_split_order).length;
    const singleRouted = routedRequests.length - splitRouted;
    const fulfilledCount = requests.filter((r) => r.status === "FULFILLED").length;

    const wholesaleStores = stores.filter((s) => s.store_type === "WHOLESALE");
    const blockedEdges = topology?.edges.filter((e) => e.is_blocked).length ?? 0;
    const congestedEdges =
      topology?.edges.filter((e) => !e.is_blocked && e.traffic_multiplier > 1.25).length ?? 0;

    return {
      activeSkus: products.length,
      lowStockCount: alerts.length,
      routedCount: routedRequests.length,
      splitRouted,
      singleRouted,
      fulfilledCount,
      wholesaleCount: wholesaleStores.length,
      activeWholesaleCount: wholesaleStores.filter((s) => s.is_active).length,
      nodeCount: topology?.nodes.length ?? 0,
      edgeCount: topology?.edges.length ?? 0,
      blockedEdges,
      congestedEdges,
    };
  }, [products, alerts, requests, stores, topology]);

  function handleRestockWithAi(alert: LowStockAlertOut) {
    navigate("/lab", {
      state: {
        retailStoreId: alert.store_id,
        productId: alert.product_id,
        requestedQuantity: alert.suggested_restock_qty,
        sourceAlertSku: alert.product_sku,
      },
    });
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Retail Operations Dashboard
            </h1>
            {activeRetailStore ? (
              <Badge tone="cyan" className="tabular-mono">
                {activeRetailStore.code}
              </Badge>
            ) : null}
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Monitoring{" "}
            <span className="font-medium text-slate-200">
              {activeRetailStore?.name ?? "Active Retail Store"}
            </span>{" "}
            stock thresholds, active split/single routes, and urban network health.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button variant="secondary" size="sm" onClick={() => void loadDashboard()} disabled={isLoading}>
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button size="sm" onClick={() => navigate("/lab")}>
            <Sparkles className="h-3.5 w-3.5" />
            Open 3D AI Lab
          </Button>
        </div>
      </div>

      {errorMessage ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-red-400" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Active Catalog SKUs"
          value={metrics.activeSkus}
          hint="Tracked across 3 retail & 6 wholesale nodes"
          icon={<Package className="h-5 w-5" />}
          accentClass="text-cyan-400 bg-cyan-500/10 border-cyan-500/25"
        />
        <StatCard
          label="Low-Stock Alerts"
          value={metrics.lowStockCount}
          hint={
            metrics.lowStockCount > 0
              ? "Below branch reorder threshold"
              : "All SKUs comfortably stocked"
          }
          icon={<AlertTriangle className="h-5 w-5" />}
          accentClass="text-amber-400 bg-amber-500/10 border-amber-500/25"
        />
        <StatCard
          label="Routed Requests"
          value={metrics.routedCount}
          hint={`${metrics.singleRouted} single-hub • ${metrics.splitRouted} split-order`}
          icon={<GitBranch className="h-5 w-5" />}
          accentClass="text-indigo-400 bg-indigo-500/10 border-indigo-500/25"
        />
        <StatCard
          label="Fulfilled Restocks"
          value={metrics.fulfilledCount}
          hint="Atomically transferred in PostgreSQL"
          icon={<CheckCircle2 className="h-5 w-5" />}
          accentClass="text-emerald-400 bg-emerald-500/10 border-emerald-500/25"
        />
      </div>

      {/* Main Two-Column Grid */}
      <div className="grid gap-6 xl:grid-cols-12">
        {/* Low-Stock Alert Table */}
        <Card className="xl:col-span-8">
          <CardHeader>
            <div>
              <h2 className="text-base font-semibold text-slate-100">
                Low-Stock Restock Triggers
              </h2>
              <p className="text-xs text-slate-400">
                Launch the 3D AI Route Lab pre-filled with optimal restock quantities.
              </p>
            </div>
            <Badge tone={metrics.lowStockCount > 0 ? "amber" : "emerald"}>
              {metrics.lowStockCount} Alert{metrics.lowStockCount === 1 ? "" : "s"}
            </Badge>
          </CardHeader>

          <CardContent className="p-0">
            {isLoading ? (
              <div className="p-6 text-sm text-slate-400">Loading branch inventory alerts...</div>
            ) : alerts.length === 0 ? (
              <div className="flex flex-col items-center justify-center gap-2 p-10 text-center">
                <CheckCircle2 className="h-8 w-8 text-emerald-400" />
                <p className="text-sm font-medium text-slate-200">
                  No low-stock alerts for {activeRetailStore?.code ?? "this store"}
                </p>
                <p className="text-xs text-slate-400">
                  You can lower branch inventory in the Inventory Matrix to simulate restock triggers.
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-950/60 text-xs uppercase tracking-wider text-slate-400">
                      <th className="px-5 py-3 font-semibold">Product</th>
                      <th className="px-4 py-3 font-semibold">On Hand</th>
                      <th className="px-4 py-3 font-semibold">Reorder</th>
                      <th className="px-4 py-3 font-semibold">Suggested Qty</th>
                      <th className="px-5 py-3 text-right font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {alerts.map((alert) => {
                      const isCritical = alert.quantity <= Math.floor(alert.reorder_level / 2);
                      return (
                        <tr
                          key={alert.inventory_id}
                          className="transition-colors hover:bg-slate-800/35"
                        >
                          <td className="px-5 py-3.5">
                            <p className="font-medium text-slate-100">{alert.product_name}</p>
                            <p className="tabular-mono text-xs text-slate-400">{alert.product_sku}</p>
                          </td>
                          <td className="px-4 py-3.5">
                            <Badge tone={isCritical ? "red" : "amber"} className="tabular-mono">
                              {alert.quantity} {alert.product_unit}
                            </Badge>
                          </td>
                          <td className="tabular-mono px-4 py-3.5 text-xs text-slate-300">
                            {alert.reorder_level} {alert.product_unit}
                          </td>
                          <td className="tabular-mono px-4 py-3.5 text-xs font-semibold text-cyan-300">
                            +{alert.suggested_restock_qty} {alert.product_unit}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <Button
                              size="sm"
                              onClick={() => handleRestockWithAi(alert)}
                            >
                              Restock with AI
                              <ArrowRight className="h-3.5 w-3.5" />
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Network Summary & Recent Activity */}
        <div className="space-y-6 xl:col-span-4">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Network className="h-4 w-4 text-cyan-400" />
                <h2 className="text-base font-semibold text-slate-100">3D Network Telemetry</h2>
              </div>
              <Badge tone={metrics.blockedEdges > 0 ? "red" : "emerald"}>
                {metrics.blockedEdges > 0 ? `${metrics.blockedEdges} Blocked` : "Nominal"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <p className="text-[11px] text-slate-400">Graph Vertices</p>
                  <p className="tabular-mono mt-1 text-lg font-bold text-slate-100">
                    {metrics.nodeCount}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <p className="text-[11px] text-slate-400">Directed Roads</p>
                  <p className="tabular-mono mt-1 text-lg font-bold text-slate-100">
                    {metrics.edgeCount}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <p className="text-[11px] text-slate-400">Wholesale Depots</p>
                  <p className="tabular-mono mt-1 text-lg font-bold text-emerald-400">
                    {metrics.activeWholesaleCount}/{metrics.wholesaleCount}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <p className="text-[11px] text-slate-400">Heavy Traffic</p>
                  <p className="tabular-mono mt-1 text-lg font-bold text-amber-400">
                    {metrics.congestedEdges} links
                  </p>
                </div>
              </div>

              <Button
                variant="secondary"
                size="sm"
                className="w-full"
                onClick={() => navigate("/inventory")}
              >
                Inspect Wholesale Stock Matrix
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-base font-semibold text-slate-100">Recent Requests</h2>
              <button
                type="button"
                onClick={() => navigate("/history")}
                className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
              >
                View all
              </button>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {requests.slice(0, 4).map((req) => (
                <div
                  key={req.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-slate-100">
                      {req.product_name}
                    </p>
                    <p className="tabular-mono text-[11px] text-slate-400">
                      {req.request_code} • {req.requested_quantity} {req.product_unit} •{" "}
                      {req.selected_algorithm}
                    </p>
                  </div>
                  <Badge
                    tone={
                      req.status === "FULFILLED"
                        ? "emerald"
                        : req.status === "ROUTED"
                          ? "cyan"
                          : "red"
                    }
                  >
                    {req.status}
                  </Badge>
                </div>
              ))}
              {requests.length === 0 ? (
                <p className="py-4 text-center text-xs text-slate-400">
                  No supply routes run yet for this retail branch.
                </p>
              ) : null}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
