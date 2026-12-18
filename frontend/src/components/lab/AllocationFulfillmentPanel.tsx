import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  PackageCheck,
  Route,
  Split,
  Truck,
} from "lucide-react";

import type { GraphNodeOut } from "../../types/network";
import type {
  AlgorithmLiteral,
  SearchRunOut,
  SupplyRequestOut,
} from "../../types/supply";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card, CardContent, CardHeader } from "../ui/Card";

interface AllocationFulfillmentPanelProps {
  activeRequest: SupplyRequestOut | null;
  activeRun: SearchRunOut | null;
  onSelectRunAlgorithm: (algo: AlgorithmLiteral) => void;
  nodeMap: Map<number, GraphNodeOut>;
  isFulfilling: boolean;
  onFulfill: (requestId: number) => Promise<void>;
}

const FAILURE_MESSAGES: Record<string, string> = {
  INSUFFICIENT_NETWORK_STOCK:
    "Combined inventory across all active wholesale stores is less than the requested quantity.",
  INSUFFICIENT_SINGLE_SUPPLIER_STOCK:
    "No single wholesale store holds the requested quantity. Enable Split-Order Multi-Stop to combine suppliers.",
  NO_PATH:
    "No unblocked road path reaches an eligible wholesale supplier from the selected retail store.",
  NO_RETURN_PATH:
    "A pickup route succeeded, but road closures or one-way streets prevented returning to the retail store.",
};

export function AllocationFulfillmentPanel({
  activeRequest,
  activeRun,
  onSelectRunAlgorithm,
  nodeMap,
  isFulfilling,
  onFulfill,
}: AllocationFulfillmentPanelProps) {
  if (!activeRequest || !activeRun) {
    return (
      <Card>
        <CardContent className="space-y-3 p-6 text-center">
          <Truck className="mx-auto h-8 w-8 text-slate-500" />
          <div className="space-y-1">
            <h3 className="text-sm font-semibold text-slate-200">Ready to Route Restock</h3>
            <p className="text-xs text-slate-400">
              Select a product and quantity above, then click{" "}
              <span className="font-semibold text-cyan-300">Run A*</span> or{" "}
              <span className="font-semibold text-cyan-300">Compare All 4</span> to watch the AI
              algorithms explore the 3D city network.
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  const pickupLegs = activeRun.legs.filter((l) => l.leg_type === "PICKUP");
  const isFulfilled = activeRequest.status === "FULFILLED";
  const selectedRunForFulfill =
    activeRequest.search_runs.find((r) => r.algorithm === activeRequest.selected_algorithm) ??
    activeRun;
  const canFulfill =
    activeRequest.status === "ROUTED" && Boolean(selectedRunForFulfill?.goal_reached);

  return (
    <div className="space-y-4">
      {/* Multi-Algorithm Run Switcher (when Compare All 4 was run) */}
      {activeRequest.search_runs.length > 1 ? (
        <div className="grid grid-cols-4 gap-1.5 rounded-xl border border-slate-800 bg-slate-950 p-1">
          {activeRequest.search_runs.map((run) => {
            const isActive = run.algorithm === activeRun.algorithm;
            return (
              <button
                key={run.id}
                type="button"
                onClick={() => onSelectRunAlgorithm(run.algorithm)}
                className={`rounded-lg px-2 py-1.5 text-center transition-colors ${
                  isActive
                    ? "bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-500/40"
                    : "text-slate-400 hover:bg-slate-800/80 hover:text-slate-200"
                }`}
              >
                <div className="tabular-mono text-xs font-bold">{run.algorithm}</div>
                <div className="tabular-mono text-[10px] text-slate-400">
                  {run.goal_reached ? `${run.total_nodes_expanded} exp` : "No Path"}
                </div>
              </button>
            );
          })}
        </div>
      ) : null}

      <Card>
        <CardHeader className="py-3.5">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="tabular-mono text-xs font-bold text-slate-100">
                {activeRequest.request_code}
              </span>
              <Badge tone={activeRun.goal_reached ? "emerald" : "red"}>
                {activeRun.goal_reached ? `${activeRun.algorithm} SOLVED` : "UNSOLVABLE"}
              </Badge>
              {activeRun.is_split_result ? (
                <Badge tone="amber">
                  <Split className="h-3 w-3" />
                  SPLIT ({pickupLegs.length} Stops)
                </Badge>
              ) : null}
            </div>
            <p className="mt-1 text-xs text-slate-400">
              {activeRequest.product_name} • {activeRequest.requested_quantity}{" "}
              {activeRequest.product_unit} •{" "}
              {activeRun.optimization_mode === "LANDED_COST"
                ? "Total Landed Cost ($)"
                : "Logistics Travel Cost"}
            </p>
          </div>
          <Badge tone={isFulfilled ? "emerald" : activeRequest.status === "ROUTED" ? "cyan" : "red"}>
            {activeRequest.status}
          </Badge>
        </CardHeader>

        <CardContent className="space-y-4 p-4">
          {!activeRun.goal_reached ? (
            <div className="flex items-start gap-2.5 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <div>
                <p className="font-semibold">
                  {activeRun.failure_reason ?? "Search could not reach an eligible goal"}
                </p>
                <p className="mt-1 text-red-200/80">
                  {FAILURE_MESSAGES[activeRun.failure_reason ?? ""] ??
                    "Adjust road closures or inventory levels and re-run."}
                </p>
              </div>
            </div>
          ) : (
            <>
              {/* Cost & Search Efficiency Metrics Grid */}
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
                  <p className="text-[10px] uppercase text-slate-400">Route Distance</p>
                  <p className="tabular-mono mt-0.5 text-sm font-bold text-slate-100">
                    {activeRun.total_distance_km.toFixed(2)} km
                  </p>
                  <p className="tabular-mono text-[10px] text-slate-400">
                    {activeRun.total_hop_count} road hops
                  </p>
                </div>

                <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
                  <p className="text-[10px] uppercase text-slate-400">Travel Cost</p>
                  <p className="tabular-mono mt-0.5 text-sm font-bold text-cyan-300">
                    {activeRun.total_travel_cost.toFixed(2)} eff. km
                  </p>
                  <p className="tabular-mono text-[10px] text-slate-400">
                    Includes traffic weight
                  </p>
                </div>

                <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
                  <p className="text-[10px] uppercase text-slate-400">Procurement Cost</p>
                  <p className="tabular-mono mt-0.5 text-sm font-bold text-slate-100">
                    ${activeRun.total_procurement_cost.toFixed(2)}
                  </p>
                  <p className="tabular-mono text-[10px] text-slate-400">
                    Stock + dispatch fee(s)
                  </p>
                </div>

                <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-2.5">
                  <p className="text-[10px] uppercase text-emerald-300">Total Landed Cost</p>
                  <p className="tabular-mono mt-0.5 text-sm font-bold text-emerald-300">
                    ${activeRun.total_landed_cost.toFixed(2)}
                  </p>
                  <p className="tabular-mono text-[10px] text-emerald-200/70">
                    Transit + procurement
                  </p>
                </div>
              </div>

              {/* Algorithm Efficiency Telemetry */}
              <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs">
                <span className="text-slate-400">Search Effort</span>
                <span className="tabular-mono font-medium text-indigo-300">
                  {activeRun.total_nodes_expanded} expanded • {activeRun.max_frontier_size} max
                  frontier • {activeRun.execution_time_ms.toFixed(2)} ms
                </span>
              </div>

              {/* Leg-by-Leg Supplier Allocation Breakdown */}
              <div className="space-y-2">
                <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <Route className="h-3.5 w-3.5 text-cyan-400" />
                  Route &amp; Supplier Legs ({activeRun.legs.length})
                </h4>

                <div className="space-y-2">
                  {activeRun.legs.map((leg) => {
                    const pathCodes = leg.path_node_ids
                      .map((id) => nodeMap.get(id)?.code ?? `#${id}`)
                      .join(" → ");
                    return (
                      <div
                        key={leg.id}
                        className="rounded-lg border border-slate-800 bg-slate-950/80 p-3 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-100">
                            Leg {leg.leg_order}:{" "}
                            {leg.leg_type === "PICKUP"
                              ? `${leg.wholesale_store_code ?? "Wholesale"} (${leg.wholesale_store_name ?? ""})`
                              : `Return to ${activeRequest.retail_store_code}`}
                          </span>
                          {leg.leg_type === "PICKUP" ? (
                            <Badge tone="emerald" className="tabular-mono">
                              +{leg.allocated_quantity} {activeRequest.product_unit}
                            </Badge>
                          ) : (
                            <Badge tone="cyan">RETURN</Badge>
                          )}
                        </div>

                        <p className="tabular-mono mt-1.5 text-[11px] text-slate-400">{pathCodes}</p>

                        <div className="tabular-mono mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-400">
                          <span>{leg.leg_distance_km.toFixed(2)} km</span>
                          <span>Travel: {leg.leg_travel_cost.toFixed(2)}</span>
                          {leg.leg_type === "PICKUP" ? (
                            <span>
                              Unit: ${leg.unit_price.toFixed(2)} + Fee ${leg.dispatch_fee.toFixed(2)}
                            </span>
                          ) : null}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}

          {/* Atomic PostgreSQL Fulfillment Action */}
          {isFulfilled ? (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs font-medium text-emerald-200">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                Restock fulfilled atomically at{" "}
                {activeRequest.fulfilled_at
                  ? new Date(activeRequest.fulfilled_at).toLocaleString()
                  : "completed"}
                .
              </span>
            </div>
          ) : (
            <div className="space-y-2 border-t border-slate-800 pt-3">
              {activeRun.algorithm !== activeRequest.selected_algorithm ? (
                <p className="text-[11px] text-amber-300">
                  Previewing {activeRun.algorithm}. Fulfillment executes the primary selected route (
                  {activeRequest.selected_algorithm}).
                </p>
              ) : null}
              <Button
                variant="emerald"
                size="lg"
                disabled={!canFulfill || isFulfilling}
                onClick={() => void onFulfill(activeRequest.id)}
                className="w-full"
              >
                {isFulfilling ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Transferring Stock in PostgreSQL...
                  </>
                ) : (
                  <>
                    <PackageCheck className="h-4 w-4" />
                    Confirm &amp; Fulfill Restock ({activeRequest.selected_algorithm})
                  </>
                )}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
