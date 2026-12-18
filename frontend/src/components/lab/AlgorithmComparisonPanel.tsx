import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Play, Sparkles, TrendingDown } from "lucide-react";

import type { AlgorithmLiteral, SearchRunOut } from "../../types/supply";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card, CardContent, CardHeader } from "../ui/Card";

interface AlgorithmComparisonPanelProps {
  runs: SearchRunOut[];
  viewedAlgorithm: AlgorithmLiteral;
  selectedAlgorithm: AlgorithmLiteral;
  onReplayAlgorithm: (algorithm: AlgorithmLiteral) => void;
}

const ALGO_ORDER: Record<AlgorithmLiteral, number> = {
  BFS: 0,
  DFS: 1,
  UCS: 2,
  ASTAR: 3,
};

interface ChartRow {
  algorithm: string;
  nodesExpanded: number;
  maxFrontier: number;
  totalHops: number;
  travelCost: number;
  landedCost: number;
}

function buildInsights(runsByAlgo: Map<AlgorithmLiteral, SearchRunOut>): string[] {
  const insights: string[] = [];
  const bfs = runsByAlgo.get("BFS");
  const dfs = runsByAlgo.get("DFS");
  const ucs = runsByAlgo.get("UCS");
  const astar = runsByAlgo.get("ASTAR");

  if (ucs?.goal_reached && astar?.goal_reached) {
    const savedNodes = ucs.total_nodes_expanded - astar.total_nodes_expanded;
    if (savedNodes > 0 && ucs.total_nodes_expanded > 0) {
      const pct = Math.round((savedNodes / ucs.total_nodes_expanded) * 100);
      insights.push(
        `A* matched UCS's optimal cost while expanding ${savedNodes} fewer nodes (${pct}% search reduction) by steering toward stocked wholesalers with the admissible Haversine heuristic.`
      );
    } else {
      insights.push(
        `A* and UCS achieved identical optimal solution cost (${astar.total_travel_cost.toFixed(2)} eff. km, $${astar.total_landed_cost.toFixed(2)} landed).`
      );
    }
  }

  if (bfs?.goal_reached && ucs?.goal_reached) {
    if (bfs.total_hop_count < ucs.total_hop_count && bfs.total_travel_cost > ucs.total_travel_cost) {
      const extraCost = (bfs.total_travel_cost - ucs.total_travel_cost).toFixed(2);
      insights.push(
        `BFS minimized road hops (${bfs.total_hop_count} vs ${ucs.total_hop_count} hops), but ignored congestion/distance—resulting in +${extraCost} higher effective travel cost than UCS/A*.`
      );
    } else if (bfs.total_travel_cost > ucs.total_travel_cost) {
      insights.push(
        `BFS expanded unweighted layers and selected a higher-cost route (${bfs.total_travel_cost.toFixed(2)} vs optimal ${ucs.total_travel_cost.toFixed(2)}).`
      );
    }
  }

  if (dfs?.goal_reached && ucs?.goal_reached) {
    if (dfs.total_travel_cost > ucs.total_travel_cost + 0.01) {
      insights.push(
        `DFS plunged deeply down its first corridor and produced a suboptimal detour (${dfs.total_distance_km.toFixed(2)} km, ${dfs.total_hop_count} hops), illustrating why DFS lacks cost optimality.`
      );
    }
  }

  const splitRun = Array.from(runsByAlgo.values()).find((r) => r.goal_reached && r.is_split_result);
  if (splitRun) {
    const pickupCount = splitRun.legs.filter((l) => l.leg_type === "PICKUP").length;
    insights.push(
      `Split-order mode coordinated ${pickupCount} wholesale stops sequentially because no single supplier held the full requested stock.`
    );
  }

  if (insights.length === 0) {
    insights.push(
      "Run Compare All 4 to evaluate BFS hop-optimality, DFS deep probing, UCS uniform-cost optimality, and A* heuristic pruning side-by-side."
    );
  }

  return insights;
}

export function AlgorithmComparisonPanel({
  runs,
  viewedAlgorithm,
  selectedAlgorithm,
  onReplayAlgorithm,
}: AlgorithmComparisonPanelProps) {
  const sortedRuns = useMemo(
    () => [...runs].sort((a, b) => ALGO_ORDER[a.algorithm] - ALGO_ORDER[b.algorithm]),
    [runs]
  );

  const runsByAlgo = useMemo(() => {
    const map = new Map<AlgorithmLiteral, SearchRunOut>();
    for (const r of sortedRuns) {
      map.set(r.algorithm, r);
    }
    return map;
  }, [sortedRuns]);

  const chartData = useMemo<ChartRow[]>(
    () =>
      sortedRuns.map((run) => ({
        algorithm: run.algorithm,
        nodesExpanded: run.total_nodes_expanded,
        maxFrontier: run.max_frontier_size,
        totalHops: run.total_hop_count,
        travelCost: Number(run.total_travel_cost.toFixed(2)),
        landedCost: Number(run.total_landed_cost.toFixed(2)),
      })),
    [sortedRuns]
  );

  const insights = useMemo(() => buildInsights(runsByAlgo), [runsByAlgo]);

  if (sortedRuns.length === 0) {
    return null;
  }

  return (
    <div className="space-y-4">
      {/* Automated AI Trade-Off Insight Banner */}
      <Card className="border-indigo-500/30 bg-indigo-950/20">
        <CardContent className="flex items-start gap-3 p-4">
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-indigo-500/40 bg-indigo-500/15 text-indigo-300">
            <Sparkles className="h-4 w-4" />
          </div>
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-indigo-200">
                AI Algorithm Performance Analysis
              </h2>
              <Badge tone="indigo">{sortedRuns.length} Run{sortedRuns.length === 1 ? "" : "s"}</Badge>
            </div>
            <ul className="space-y-1 text-xs leading-relaxed text-slate-300">
              {insights.map((line, index) => (
                <li key={index} className="flex items-start gap-2">
                  <TrendingDown className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
        </CardContent>
      </Card>

      {/* Metrics Comparison Table */}
      <Card>
        <CardHeader className="py-3.5">
          <div>
            <h3 className="text-base font-semibold text-slate-100">
              Search Algorithm Comparison Matrix
            </h3>
            <p className="text-xs text-slate-400">
              Identical state-space snapshot • Click &ldquo;Replay in 3D&rdquo; to inspect any
              algorithm&apos;s frontier trace.
            </p>
          </div>
        </CardHeader>

        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/70 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="px-5 py-3 font-semibold">Algorithm</th>
                  <th className="px-4 py-3 font-semibold">Supplier Allocation</th>
                  <th className="px-4 py-3 font-semibold">Nodes Expanded</th>
                  <th className="px-4 py-3 font-semibold">Max Frontier</th>
                  <th className="px-4 py-3 font-semibold">Hops</th>
                  <th className="px-4 py-3 font-semibold">Route Cost</th>
                  <th className="px-4 py-3 font-semibold">Landed Cost</th>
                  <th className="px-4 py-3 font-semibold">Runtime</th>
                  <th className="px-5 py-3 text-right font-semibold">3D Replay</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {sortedRuns.map((run) => {
                  const pickupLegs = run.legs.filter((l) => l.leg_type === "PICKUP");
                  const supplierCodes = pickupLegs
                    .map((l) => l.wholesale_store_code)
                    .filter(Boolean)
                    .join(" + ");
                  const isViewed = run.algorithm === viewedAlgorithm;
                  const isPrimary = run.algorithm === selectedAlgorithm;

                  return (
                    <tr
                      key={run.id}
                      className={
                        isViewed
                          ? "bg-cyan-500/10 transition-colors"
                          : "transition-colors hover:bg-slate-800/35"
                      }
                    >
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-2">
                          <span className="tabular-mono font-bold text-slate-100">
                            {run.algorithm}
                          </span>
                          {isPrimary ? <Badge tone="cyan">Primary</Badge> : null}
                          {!run.goal_reached ? <Badge tone="red">Failed</Badge> : null}
                        </div>
                      </td>

                      <td className="px-4 py-3">
                        {run.goal_reached ? (
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge tone={run.is_split_result ? "amber" : "emerald"}>
                              {run.is_split_result
                                ? `Split (${pickupLegs.length} hubs)`
                                : "Single Hub"}
                            </Badge>
                            <span className="tabular-mono text-xs text-slate-300">
                              {supplierCodes || "—"}
                            </span>
                          </div>
                        ) : (
                          <span className="text-xs text-red-300">
                            {run.failure_reason ?? "Unreachable"}
                          </span>
                        )}
                      </td>

                      <td className="tabular-mono px-4 py-3 text-xs font-semibold text-indigo-300">
                        {run.total_nodes_expanded}
                      </td>

                      <td className="tabular-mono px-4 py-3 text-xs text-amber-300">
                        {run.max_frontier_size}
                      </td>

                      <td className="tabular-mono px-4 py-3 text-xs text-slate-200">
                        {run.total_hop_count}
                      </td>

                      <td className="tabular-mono px-4 py-3 text-xs text-cyan-300">
                        {run.total_travel_cost.toFixed(2)}{" "}
                        <span className="text-slate-500">
                          ({run.total_distance_km.toFixed(1)} km)
                        </span>
                      </td>

                      <td className="tabular-mono px-4 py-3 text-xs font-semibold text-emerald-300">
                        ${run.total_landed_cost.toFixed(2)}
                      </td>

                      <td className="tabular-mono px-4 py-3 text-xs text-slate-300">
                        {run.execution_time_ms.toFixed(3)} ms
                      </td>

                      <td className="px-5 py-3 text-right">
                        <Button
                          size="sm"
                          variant={isViewed ? "primary" : "secondary"}
                          onClick={() => onReplayAlgorithm(run.algorithm)}
                        >
                          <Play className="h-3 w-3" />
                          {isViewed ? "Active in 3D" : "Replay in 3D"}
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Recharts Grouped Bar Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Search Effort Chart */}
        <Card>
          <CardHeader className="py-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Search Exploration Efficiency
              </h3>
              <p className="text-[11px] text-slate-400">
                Lower Nodes Expanded and Max Frontier indicate stronger heuristic pruning
              </p>
            </div>
          </CardHeader>
          <CardContent className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="algorithm"
                  stroke="#94a3b8"
                  tick={{ fill: "#cbd5e1", fontSize: 12 }}
                />
                <YAxis stroke="#94a3b8" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "0.75rem",
                    color: "#f8fafc",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar
                  dataKey="nodesExpanded"
                  name="Nodes Expanded"
                  fill="#6366f1"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="maxFrontier"
                  name="Max Frontier"
                  fill="#f59e0b"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="totalHops"
                  name="Total Hops"
                  fill="#06b6d4"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        {/* Cost Comparison Chart (Dual Axis for Travel Cost vs Landed $) */}
        <Card>
          <CardHeader className="py-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Route Travel Cost vs. Total Landed Cost
              </h3>
              <p className="text-[11px] text-slate-400">
                Effective logistics distance (left) alongside procurement + transit cost (right)
              </p>
            </div>
          </CardHeader>
          <CardContent className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: -8, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="algorithm"
                  stroke="#94a3b8"
                  tick={{ fill: "#cbd5e1", fontSize: 12 }}
                />
                <YAxis
                  yAxisId="left"
                  stroke="#06b6d4"
                  tick={{ fill: "#67e8f9", fontSize: 11 }}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke="#10b981"
                  tick={{ fill: "#6ee7b7", fontSize: 11 }}
                  tickFormatter={(val: number) => `$${val}`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "0.75rem",
                    color: "#f8fafc",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar
                  yAxisId="left"
                  dataKey="travelCost"
                  name="Travel Cost (eff. km)"
                  fill="#06b6d4"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  yAxisId="right"
                  dataKey="landedCost"
                  name="Total Landed Cost ($)"
                  fill="#10b981"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
