import { GitCompareArrows, Loader2, Play, Split, CornerDownLeft } from "lucide-react";

import type { ProductOut } from "../../types/catalog";
import type { AlgorithmLiteral, OptimizationLiteral } from "../../types/supply";
import { Button } from "../ui/Button";
import { Card, CardContent } from "../ui/Card";
import { Input, Select } from "../ui/Input";

interface SearchCommandBarProps {
  products: ProductOut[];
  selectedProductId: number | "";
  onChangeProductId: (id: number) => void;
  requestedQty: number;
  onChangeRequestedQty: (qty: number) => void;
  optimizationMode: OptimizationLiteral;
  onChangeOptimizationMode: (mode: OptimizationLiteral) => void;
  algorithm: AlgorithmLiteral;
  onChangeAlgorithm: (algo: AlgorithmLiteral) => void;
  allowSplitOrder: boolean;
  onChangeAllowSplitOrder: (val: boolean) => void;
  includeReturnLeg: boolean;
  onChangeIncludeReturnLeg: (val: boolean) => void;
  retailOnHandQty: number | null;
  isSearching: boolean;
  onRunSearch: () => void;
  onCompareAll: () => void;
}

const ALGORITHMS: { value: AlgorithmLiteral; label: string }[] = [
  { value: "BFS", label: "BFS (Min Hops)" },
  { value: "DFS", label: "DFS (Deep Probe)" },
  { value: "UCS", label: "UCS (Uniform Cost)" },
  { value: "ASTAR", label: "A* (Haversine)" },
];

export function SearchCommandBar({
  products,
  selectedProductId,
  onChangeProductId,
  requestedQty,
  onChangeRequestedQty,
  optimizationMode,
  onChangeOptimizationMode,
  algorithm,
  onChangeAlgorithm,
  allowSplitOrder,
  onChangeAllowSplitOrder,
  includeReturnLeg,
  onChangeIncludeReturnLeg,
  retailOnHandQty,
  isSearching,
  onRunSearch,
  onCompareAll,
}: SearchCommandBarProps) {
  return (
    <Card>
      <CardContent className="space-y-4 p-4">
        <div className="grid gap-3 md:grid-cols-12">
          {/* Product Selector */}
          <div className="space-y-1 md:col-span-4">
            <div className="flex items-center justify-between">
              <label htmlFor="lab-product" className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Restock Product
              </label>
              {retailOnHandQty !== null ? (
                <span className="tabular-mono text-[11px] text-cyan-300">
                  Branch On-Hand: {retailOnHandQty}
                </span>
              ) : null}
            </div>
            <Select
              id="lab-product"
              value={selectedProductId}
              onChange={(e) => onChangeProductId(Number(e.target.value))}
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} — {p.name} ({p.unit})
                </option>
              ))}
            </Select>
          </div>

          {/* Quantity */}
          <div className="space-y-1 md:col-span-2">
            <label htmlFor="lab-qty" className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Quantity
            </label>
            <Input
              id="lab-qty"
              type="number"
              min={1}
              max={10000}
              value={requestedQty}
              onChange={(e) => {
                const parsed = Number(e.target.value);
                onChangeRequestedQty(Number.isNaN(parsed) ? 1 : Math.max(1, parsed));
              }}
              className="tabular-mono"
            />
          </div>

          {/* Optimization Mode */}
          <div className="space-y-1 md:col-span-3">
            <span className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Optimization Objective
            </span>
            <div className="grid h-9 grid-cols-2 rounded-lg border border-slate-700/80 bg-slate-950 p-0.5">
              <button
                type="button"
                onClick={() => onChangeOptimizationMode("TRAVEL_COST")}
                className={`rounded-md text-xs font-medium transition-colors ${
                  optimizationMode === "TRAVEL_COST"
                    ? "bg-cyan-500/20 text-cyan-300"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Travel Cost
              </button>
              <button
                type="button"
                onClick={() => onChangeOptimizationMode("LANDED_COST")}
                className={`rounded-md text-xs font-medium transition-colors ${
                  optimizationMode === "LANDED_COST"
                    ? "bg-emerald-500/20 text-emerald-300"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Landed Cost ($)
              </button>
            </div>
          </div>

          {/* Algorithm Selector */}
          <div className="space-y-1 md:col-span-3">
            <label htmlFor="lab-algo" className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Primary Algorithm
            </label>
            <Select
              id="lab-algo"
              value={algorithm}
              onChange={(e) => onChangeAlgorithm(e.target.value as AlgorithmLiteral)}
            >
              {ALGORITHMS.map((algo) => (
                <option key={algo.value} value={algo.value}>
                  {algo.label}
                </option>
              ))}
            </Select>
          </div>
        </div>

        {/* Bottom Toggles & Execute Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-800/80 pt-3">
          <div className="flex flex-wrap items-center gap-4">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={allowSplitOrder}
                onChange={(e) => onChangeAllowSplitOrder(e.target.checked)}
                className="h-4 w-4 rounded border-slate-700 bg-slate-950 text-cyan-500 focus:ring-cyan-500"
              />
              <Split className="h-3.5 w-3.5 text-amber-400" />
              Allow Split-Order Multi-Stop
            </label>

            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={includeReturnLeg}
                onChange={(e) => onChangeIncludeReturnLeg(e.target.checked)}
                className="h-4 w-4 rounded border-slate-700 bg-slate-950 text-cyan-500 focus:ring-cyan-500"
              />
              <CornerDownLeft className="h-3.5 w-3.5 text-teal-400" />
              Include Return Leg to s₀
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="md"
              disabled={isSearching || !selectedProductId}
              onClick={onRunSearch}
            >
              {isSearching ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4 text-cyan-400" />
              )}
              Run {algorithm}
            </Button>

            <Button
              variant="primary"
              size="md"
              disabled={isSearching || !selectedProductId}
              onClick={onCompareAll}
            >
              {isSearching ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <GitCompareArrows className="h-4 w-4" />
              )}
              Compare All 4
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
