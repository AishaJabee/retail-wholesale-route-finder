import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ChevronDown,
  ChevronRight,
  Clock,
  GitBranch,
  History,
  Play,
  RefreshCw,
  Search,
  ShieldAlert,
  Split,
} from "lucide-react";

import { ApiError } from "../api/client";
import { supplyApi } from "../api/supplyApi";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useAuth } from "../context/AuthContext";
import type {
  AlgorithmLiteral,
  RequestStatusLiteral,
  SearchRunOut,
  SupplyRequestOut,
} from "../types/supply";

function getPrimaryRun(req: SupplyRequestOut): SearchRunOut | null {
  return (
    req.search_runs.find((r) => r.algorithm === req.selected_algorithm) ??
    req.search_runs[0] ??
    null
  );
}

export function RequestHistoryPage() {
  const { isAdmin, retailStores, activeRetailStoreId } = useAuth();
  const navigate = useNavigate();

  const [requests, setRequests] = useState<SupplyRequestOut[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [searchText, setSearchText] = useState("");
  const [statusFilter, setStatusFilter] = useState<"ALL" | RequestStatusLiteral>("ALL");
  const [splitFilter, setSplitFilter] = useState<"ALL" | "SINGLE" | "SPLIT">("ALL");
  const [algoFilter, setAlgoFilter] = useState<"ALL" | AlgorithmLiteral>("ALL");
  const [storeFilter, setStoreFilter] = useState<string>("ALL");
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());

  const loadHistory = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const storeParam = isAdmin
        ? storeFilter === "ALL"
          ? null
          : Number(storeFilter)
        : activeRetailStoreId;
      const rows = await supplyApi.listRequests(storeParam, 100);
      setRequests(rows);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Failed to load request history.");
    } finally {
      setIsLoading(false);
    }
  }, [isAdmin, storeFilter, activeRetailStoreId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  function toggleExpand(requestId: number) {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(requestId)) {
        next.delete(requestId);
      } else {
        next.add(requestId);
      }
      return next;
    });
  }

  function handleOpenReplay(req: SupplyRequestOut) {
    navigate("/lab", {
      state: {
        requestId: req.id,
        retailStoreId: req.retail_store_id,
      },
    });
  }

  const filteredRequests = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    return requests.filter((req) => {
      if (statusFilter !== "ALL" && req.status !== statusFilter) {
        return false;
      }
      if (splitFilter === "SINGLE" && req.is_split_order) {
        return false;
      }
      if (splitFilter === "SPLIT" && !req.is_split_order) {
        return false;
      }
      if (algoFilter !== "ALL" && req.selected_algorithm !== algoFilter) {
        return false;
      }
      if (q) {
        const matches =
          req.request_code.toLowerCase().includes(q) ||
          req.product_name.toLowerCase().includes(q) ||
          req.product_sku.toLowerCase().includes(q) ||
          req.retail_store_code.toLowerCase().includes(q) ||
          req.created_by_email.toLowerCase().includes(q);
        if (!matches) {
          return false;
        }
      }
      return true;
    });
  }, [requests, statusFilter, splitFilter, algoFilter, searchText]);

  const counts = useMemo(
    () => ({
      total: requests.length,
      fulfilled: requests.filter((r) => r.status === "FULFILLED").length,
      split: requests.filter((r) => r.is_split_order).length,
    }),
    [requests]
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2">
            <History className="h-6 w-6 text-indigo-400" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Supply Request History &amp; Audit Log
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Inspect persisted PostgreSQL search runs, multi-stop supplier allocations, fulfillment
            timestamps, and launch any saved trace back into 3D replay.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Badge tone="neutral" className="tabular-mono">
            {counts.total} Total
          </Badge>
          <Badge tone="emerald" className="tabular-mono">
            {counts.fulfilled} Fulfilled
          </Badge>
          <Badge tone="amber" className="tabular-mono">
            {counts.split} Split
          </Badge>
          <Button variant="secondary" size="sm" onClick={() => void loadHistory()} disabled={isLoading}>
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </div>

      {errorMessage ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-red-400" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {/* Filter Bar */}
      <Card>
        <CardContent className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <Input
              placeholder="Search request code, SKU, product, or email..."
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              className="pl-9"
            />
          </div>

          <div className="md:col-span-2">
            <Select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as "ALL" | RequestStatusLiteral)}
            >
              <option value="ALL">All Statuses</option>
              <option value="ROUTED">ROUTED</option>
              <option value="FULFILLED">FULFILLED</option>
              <option value="CANCELLED">CANCELLED</option>
            </Select>
          </div>

          <div className="md:col-span-2">
            <Select
              aria-label="Filter by order type"
              value={splitFilter}
              onChange={(e) => setSplitFilter(e.target.value as "ALL" | "SINGLE" | "SPLIT")}
            >
              <option value="ALL">Single &amp; Split</option>
              <option value="SINGLE">Single Hub Only</option>
              <option value="SPLIT">Split Order Only</option>
            </Select>
          </div>

          <div className="md:col-span-2">
            <Select
              aria-label="Filter by primary algorithm"
              value={algoFilter}
              onChange={(e) => setAlgoFilter(e.target.value as "ALL" | AlgorithmLiteral)}
            >
              <option value="ALL">All Algorithms</option>
              <option value="BFS">BFS</option>
              <option value="DFS">DFS</option>
              <option value="UCS">UCS</option>
              <option value="ASTAR">A*</option>
            </Select>
          </div>

          <div className="md:col-span-2">
            {isAdmin ? (
              <Select
                aria-label="Filter by retail branch"
                value={storeFilter}
                onChange={(e) => setStoreFilter(e.target.value)}
              >
                <option value="ALL">All Retail Branches</option>
                {retailStores.map((store) => (
                  <option key={store.id} value={store.id}>
                    {store.code}
                  </option>
                ))}
              </Select>
            ) : (
              <div className="flex h-9 items-center justify-center rounded-lg border border-slate-800 bg-slate-950/70 px-3 text-xs text-slate-400">
                Branch Scoped
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Request Audit List */}
      {isLoading ? (
        <Card>
          <CardContent className="p-8 text-center text-sm text-slate-400">
            Loading persisted supply request logs...
          </CardContent>
        </Card>
      ) : filteredRequests.length === 0 ? (
        <Card>
          <CardContent className="space-y-2 p-10 text-center">
            <GitBranch className="mx-auto h-8 w-8 text-slate-500" />
            <p className="text-sm font-semibold text-slate-200">No supply requests found</p>
            <p className="text-xs text-slate-400">
              Run a search or 4-algorithm comparison in the 3D AI Route Lab to record audit logs.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {filteredRequests.map((req) => {
            const primaryRun = getPrimaryRun(req);
            const pickupLegs =
              primaryRun?.legs.filter((l) => l.leg_type === "PICKUP") ?? [];
            const isExpanded = expandedIds.has(req.id);
            const hasCompareAll = req.search_runs.length > 1;

            return (
              <Card key={req.id} className="overflow-hidden">
                <div className="flex flex-col justify-between gap-4 p-4 lg:flex-row lg:items-center">
                  {/* Left Summary */}
                  <div className="flex items-start gap-3">
                    <button
                      type="button"
                      onClick={() => toggleExpand(req.id)}
                      className="mt-0.5 rounded-lg border border-slate-800 bg-slate-950 p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                      aria-label={isExpanded ? "Collapse legs" : "Expand legs"}
                    >
                      {isExpanded ? (
                        <ChevronDown className="h-4 w-4" />
                      ) : (
                        <ChevronRight className="h-4 w-4" />
                      )}
                    </button>

                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="tabular-mono text-sm font-bold text-slate-50">
                          {req.request_code}
                        </span>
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
                        <Badge tone={req.is_split_order ? "amber" : "neutral"}>
                          {req.is_split_order ? (
                            <>
                              <Split className="h-3 w-3" />
                              Split ({pickupLegs.length} stops)
                            </>
                          ) : (
                            "Single Hub"
                          )}
                        </Badge>
                        <Badge tone="indigo" className="tabular-mono">
                          {req.selected_algorithm}
                          {hasCompareAll ? " (+3)" : ""}
                        </Badge>
                        <span className="tabular-mono text-xs text-slate-400">
                          {req.optimization_mode === "LANDED_COST" ? "Landed $" : "Travel Cost"}
                        </span>
                      </div>

                      <p className="text-sm text-slate-200">
                        <span className="tabular-mono font-semibold text-cyan-300">
                          {req.retail_store_code}
                        </span>{" "}
                        requested{" "}
                        <span className="tabular-mono font-semibold text-slate-50">
                          {req.requested_quantity} {req.product_unit}
                        </span>{" "}
                        of <span className="font-medium">{req.product_name}</span>{" "}
                        <span className="tabular-mono text-xs text-slate-400">
                          ({req.product_sku})
                        </span>
                      </p>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-400">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          Created {new Date(req.created_at).toLocaleString()}
                        </span>
                        {req.fulfilled_at ? (
                          <span className="text-emerald-400">
                            Fulfilled {new Date(req.fulfilled_at).toLocaleString()}
                          </span>
                        ) : null}
                        <span>By {req.created_by_email}</span>
                      </div>
                    </div>
                  </div>

                  {/* Right Telemetry + Action */}
                  <div className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-800/80 pt-3 lg:justify-end lg:border-t-0 lg:pt-0">
                    {primaryRun && primaryRun.goal_reached ? (
                      <div className="tabular-mono flex items-center gap-5 text-xs">
                        <div>
                          <p className="text-[10px] uppercase text-slate-500">Distance</p>
                          <p className="font-semibold text-slate-100">
                            {primaryRun.total_distance_km.toFixed(2)} km
                          </p>
                        </div>
                        <div>
                          <p className="text-[10px] uppercase text-slate-500">Expanded</p>
                          <p className="font-semibold text-indigo-300">
                            {primaryRun.total_nodes_expanded} nodes
                          </p>
                        </div>
                        <div>
                          <p className="text-[10px] uppercase text-slate-500">Landed Cost</p>
                          <p className="font-bold text-emerald-300">
                            ${primaryRun.total_landed_cost.toFixed(2)}
                          </p>
                        </div>
                      </div>
                    ) : (
                      <span className="text-xs text-red-300">
                        {primaryRun?.failure_reason ?? "No valid route"}
                      </span>
                    )}

                    <Button size="sm" onClick={() => handleOpenReplay(req)}>
                      <Play className="h-3.5 w-3.5" />
                      Open 3D Replay
                    </Button>
                  </div>
                </div>

                {/* Expandable Leg-by-Leg & Multi-Algorithm Breakdown */}
                {isExpanded && primaryRun ? (
                  <div className="space-y-3 border-t border-slate-800 bg-slate-950/60 px-5 py-4">
                    <div className="grid gap-2.5 md:grid-cols-2 lg:grid-cols-3">
                      {primaryRun.legs.map((leg) => (
                        <div
                          key={leg.id}
                          className="rounded-lg border border-slate-800 bg-slate-900/90 p-3 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-100">
                              Leg {leg.leg_order} ({leg.leg_type})
                            </span>
                            {leg.leg_type === "PICKUP" ? (
                              <Badge tone="emerald" className="tabular-mono">
                                {leg.wholesale_store_code} • +{leg.allocated_quantity}
                              </Badge>
                            ) : (
                              <Badge tone="cyan" className="tabular-mono">
                                Return → {req.retail_store_code}
                              </Badge>
                            )}
                          </div>
                          <div className="tabular-mono mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-400">
                            <span>{leg.leg_distance_km.toFixed(2)} km</span>
                            <span>Travel: {leg.leg_travel_cost.toFixed(2)}</span>
                            <span>{leg.nodes_expanded} expanded</span>
                            {leg.leg_type === "PICKUP" ? (
                              <span>${leg.unit_price.toFixed(2)}/unit</span>
                            ) : null}
                          </div>
                        </div>
                      ))}
                    </div>

                    {hasCompareAll ? (
                      <div className="flex flex-wrap items-center gap-2 border-t border-slate-800/80 pt-2.5 text-xs">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                          Saved Comparison Runs:
                        </span>
                        {req.search_runs.map((run) => (
                          <span
                            key={run.id}
                            className="tabular-mono rounded-md border border-slate-800 bg-slate-900 px-2 py-1 text-[11px] text-slate-300"
                          >
                            <strong className="text-cyan-300">{run.algorithm}</strong>:{" "}
                            {run.goal_reached
                              ? `${run.total_nodes_expanded} exp • ${run.total_hop_count} hops • $${run.total_landed_cost.toFixed(2)}`
                              : run.failure_reason}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
