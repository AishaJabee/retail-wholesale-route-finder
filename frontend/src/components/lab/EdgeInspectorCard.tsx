import { useEffect, useState } from "react";
import { AlertOctagon, Lock, RefreshCw, Route, X } from "lucide-react";

import type { GraphEdgeOut, GraphNodeOut } from "../../types/network";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card, CardContent, CardHeader } from "../ui/Card";

interface EdgeInspectorCardProps {
  edge: GraphEdgeOut | null;
  nodeMap: Map<number, GraphNodeOut>;
  isAdmin: boolean;
  isUpdating: boolean;
  onUpdateEdge: (
    edgeId: number,
    payload: { is_blocked?: boolean; traffic_multiplier?: number }
  ) => Promise<void>;
  onResetAll: () => Promise<void>;
  onClose?: () => void;
}

export function EdgeInspectorCard({
  edge,
  nodeMap,
  isAdmin,
  isUpdating,
  onUpdateEdge,
  onResetAll,
  onClose,
}: EdgeInspectorCardProps) {
  const [trafficDraft, setTrafficDraft] = useState<number>(1.0);
  const [blockedDraft, setBlockedDraft] = useState<boolean>(false);

  useEffect(() => {
    if (edge) {
      setTrafficDraft(edge.traffic_multiplier);
      setBlockedDraft(edge.is_blocked);
    }
  }, [edge]);

  if (!edge) {
    return (
      <Card>
        <CardContent className="space-y-3 p-5 text-center">
          <Route className="mx-auto h-7 w-7 text-slate-500" />
          <div className="space-y-1">
            <p className="text-sm font-medium text-slate-200">No Road Segment Selected</p>
            <p className="text-xs text-slate-400">
              Click any road tube in the 3D Digital Twin to inspect distance, tolls, or simulate
              traffic jams and road closures.
            </p>
          </div>
          {isAdmin ? (
            <Button
              size="sm"
              variant="secondary"
              disabled={isUpdating}
              onClick={() => void onResetAll()}
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isUpdating ? "animate-spin" : ""}`} />
              Reset All Road Conditions
            </Button>
          ) : null}
        </CardContent>
      </Card>
    );
  }

  const fromNode = nodeMap.get(edge.from_node_id);
  const toNode = nodeMap.get(edge.to_node_id);
  const hasChanges =
    blockedDraft !== edge.is_blocked ||
    Math.abs(trafficDraft - edge.traffic_multiplier) > 0.01;

  return (
    <Card className="border-slate-700/80">
      <CardHeader className="py-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h3 className="truncate text-sm font-semibold text-slate-100">{edge.road_name}</h3>
            {edge.is_one_way ? <Badge tone="cyan">1-Way</Badge> : null}
          </div>
          <p className="tabular-mono mt-0.5 text-xs text-slate-400">
            {fromNode?.code ?? edge.from_node_id} → {toNode?.code ?? edge.to_node_id}
          </p>
        </div>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
            aria-label="Close road inspector"
          >
            <X className="h-4 w-4" />
          </button>
        ) : null}
      </CardHeader>

      <CardContent className="space-y-4 p-4">
        <div className="grid grid-cols-3 gap-2">
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
            <p className="text-[10px] uppercase text-slate-400">Distance</p>
            <p className="tabular-mono mt-0.5 text-xs font-semibold text-slate-100">
              {edge.distance_km.toFixed(2)} km
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
            <p className="text-[10px] uppercase text-slate-400">Traffic</p>
            <p className="tabular-mono mt-0.5 text-xs font-semibold text-amber-300">
              {edge.traffic_multiplier.toFixed(1)}x
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
            <p className="text-[10px] uppercase text-slate-400">Toll</p>
            <p className="tabular-mono mt-0.5 text-xs font-semibold text-slate-100">
              ${edge.toll_cost.toFixed(2)}
            </p>
          </div>
        </div>

        {isAdmin ? (
          <div className="space-y-3 border-t border-slate-800 pt-3">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-xs font-medium text-slate-200">
                <AlertOctagon className="h-3.5 w-3.5 text-red-400" />
                Road Closure (Blocked)
              </span>
              <button
                type="button"
                role="switch"
                aria-checked={blockedDraft}
                onClick={() => setBlockedDraft((b) => !b)}
                className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                  blockedDraft ? "bg-red-500" : "bg-slate-700"
                }`}
              >
                <span
                  className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                    blockedDraft ? "translate-x-6" : "translate-x-1"
                  }`}
                />
              </button>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-300">Traffic Multiplier</span>
                <span className="tabular-mono font-semibold text-amber-300">
                  {trafficDraft.toFixed(1)}x
                </span>
              </div>
              <input
                type="range"
                min={1.0}
                max={4.0}
                step={0.1}
                value={trafficDraft}
                onChange={(e) => setTrafficDraft(Number(e.target.value))}
                className="w-full cursor-pointer accent-amber-400"
              />
            </div>

            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant={blockedDraft ? "danger" : "primary"}
                disabled={isUpdating || !hasChanges}
                onClick={() =>
                  void onUpdateEdge(edge.id, {
                    is_blocked: blockedDraft,
                    traffic_multiplier: trafficDraft,
                  })
                }
                className="flex-1"
              >
                Apply Road Update
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={isUpdating}
                onClick={() => void onResetAll()}
              >
                Reset All
              </Button>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs text-slate-400">
            <Lock className="h-3.5 w-3.5 shrink-0 text-slate-500" />
            <span>Sign in as Supply Admin to block roads or inject live traffic congestion.</span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
