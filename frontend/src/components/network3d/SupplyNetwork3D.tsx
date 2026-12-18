import { useMemo, useState } from "react";
import { Canvas } from "@react-three/fiber";
import { Box, Layers, RotateCcw, RefreshCw } from "lucide-react";

import type { GraphEdgeOut, GraphNodeOut, NetworkTopologyOut } from "../../types/network";
import type { SearchRunLegOut } from "../../types/supply";
import { Button } from "../ui/Button";
import { CameraRig, type CameraPreset } from "./CameraRig";
import { CityGrid } from "./CityGrid";
import { RoadEdgeMesh } from "./RoadEdgeMesh";
import { RouteReplayOverlay } from "./RouteReplayOverlay";
import { StoreNodeMesh, type NodeSearchState } from "./StoreNodeMesh";

interface SupplyNetwork3DProps {
  topology: NetworkTopologyOut;
  activeRetailNodeId: number | null;
  requestedQty: number;
  wholesaleStockByNodeId: Map<number, number>;
  wholesalePriceByNodeId: Map<number, number>;
  currentNodeId: number | null;
  frontierNodeIds: Set<number>;
  closedNodeIds: Set<number>;
  visibleRouteLegs: SearchRunLegOut[];
  goalNodeIds: Set<number>;
  selectedEdgeId: number | null;
  onSelectEdge: (edge: GraphEdgeOut) => void;
  isAdmin: boolean;
  onResetConditions?: () => void;
  isResettingConditions?: boolean;
}

export function SupplyNetwork3D({
  topology,
  activeRetailNodeId,
  requestedQty,
  wholesaleStockByNodeId,
  wholesalePriceByNodeId,
  currentNodeId,
  frontierNodeIds,
  closedNodeIds,
  visibleRouteLegs,
  goalNodeIds,
  selectedEdgeId,
  onSelectEdge,
  isAdmin,
  onResetConditions,
  isResettingConditions = false,
}: SupplyNetwork3DProps) {
  const [cameraPreset, setCameraPreset] = useState<CameraPreset>("3D_ISO");
  const [resetToken, setResetToken] = useState(0);

  const nodeMap = useMemo(() => {
    const map = new Map<number, GraphNodeOut>();
    for (const node of topology.nodes) {
      map.set(node.id, node);
    }
    return map;
  }, [topology.nodes]);

  const reverseEdgeKeys = useMemo(() => {
    const keys = new Set<string>();
    for (const e of topology.edges) {
      keys.add(`${e.from_node_id}:${e.to_node_id}`);
    }
    return keys;
  }, [topology.edges]);

  const maxWholesaleStock = useMemo(() => {
    let maxQty = Math.max(requestedQty, 50);
    for (const qty of wholesaleStockByNodeId.values()) {
      if (qty > maxQty) {
        maxQty = qty;
      }
    }
    return maxQty;
  }, [wholesaleStockByNodeId, requestedQty]);

  function resolveSearchState(nodeId: number): NodeSearchState {
    if (currentNodeId === nodeId) {
      return "CURRENT";
    }
    if (frontierNodeIds.has(nodeId)) {
      return "FRONTIER";
    }
    if (closedNodeIds.has(nodeId)) {
      return "CLOSED";
    }
    return "NONE";
  }

  return (
    <div className="relative h-[540px] w-full overflow-hidden rounded-xl border border-slate-800 bg-slate-950 shadow-2xl lg:h-[600px]">
      <Canvas
        shadows
        camera={{ position: [-2, 24, 30], fov: 45, near: 0.5, far: 200 }}
        dpr={[1, 2]}
      >
        <color attach="background" args={["#0b1120"]} />
        <fog attach="fog" args={["#0b1120", 48, 105]} />

        <ambientLight intensity={0.65} />
        <directionalLight position={[18, 32, 22]} intensity={1.15} castShadow />
        <pointLight position={[-14, 14, -10]} intensity={0.45} color="#06b6d4" />

        <CameraRig preset={cameraPreset} resetToken={resetToken} />
        <CityGrid nodes={topology.nodes} />

        {/* Road Edges */}
        <group>
          {topology.edges.map((edge) => {
            const fromNode = nodeMap.get(edge.from_node_id);
            const toNode = nodeMap.get(edge.to_node_id);
            if (!fromNode || !toNode) {
              return null;
            }
            const hasReverseEdge = reverseEdgeKeys.has(
              `${edge.to_node_id}:${edge.from_node_id}`
            );
            return (
              <RoadEdgeMesh
                key={edge.id}
                edge={edge}
                fromNode={fromNode}
                toNode={toNode}
                hasReverseEdge={hasReverseEdge}
                isSelected={selectedEdgeId === edge.id}
                onSelectEdge={onSelectEdge}
              />
            );
          })}
        </group>

        {/* Nodes: Retail, Wholesale, Intersections */}
        <group>
          {topology.nodes.map((node) => {
            const isWh = node.node_type === "WHOLESALE";
            return (
              <StoreNodeMesh
                key={node.id}
                node={node}
                isActiveRetail={node.id === activeRetailNodeId}
                wholesaleStock={isWh ? (wholesaleStockByNodeId.get(node.id) ?? 0) : null}
                wholesaleUnitPrice={isWh ? (wholesalePriceByNodeId.get(node.id) ?? 0) : null}
                requestedQty={requestedQty}
                maxWholesaleStock={maxWholesaleStock}
                searchState={resolveSearchState(node.id)}
                isGoalNode={goalNodeIds.has(node.id)}
              />
            );
          })}
        </group>

        {/* Selected & Completed Route Beams */}
        <RouteReplayOverlay visibleLegs={visibleRouteLegs} nodeMap={nodeMap} />
      </Canvas>

      {/* Top-Left Camera & Disruption Toolbar */}
      <div className="pointer-events-none absolute left-3 right-3 top-3 flex flex-wrap items-center justify-between gap-2">
        <div className="pointer-events-auto flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950/90 p-1 shadow-lg backdrop-blur">
          <button
            type="button"
            onClick={() => setCameraPreset("3D_ISO")}
            className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
              cameraPreset === "3D_ISO"
                ? "bg-cyan-500/20 text-cyan-300"
                : "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
            }`}
          >
            <Box className="h-3.5 w-3.5" />
            3D Orbit
          </button>
          <button
            type="button"
            onClick={() => setCameraPreset("2D_TOP")}
            className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
              cameraPreset === "2D_TOP"
                ? "bg-cyan-500/20 text-cyan-300"
                : "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
            }`}
          >
            <Layers className="h-3.5 w-3.5" />
            2D Top-Down
          </button>
          <button
            type="button"
            onClick={() => setResetToken((t) => t + 1)}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1.5 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-100"
            title="Reset camera view"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="pointer-events-auto flex items-center gap-2">
          {isAdmin && onResetConditions ? (
            <Button
              size="sm"
              variant="secondary"
              disabled={isResettingConditions}
              onClick={onResetConditions}
              className="h-8 bg-slate-950/90 text-xs backdrop-blur"
            >
              <RefreshCw className={`h-3 w-3 ${isResettingConditions ? "animate-spin" : ""}`} />
              Reset Traffic
            </Button>
          ) : null}
        </div>
      </div>

      {/* Top-Right Compact Legend */}
      <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-slate-800/90 bg-slate-950/85 px-3 py-1.5 text-[10px] text-slate-300 backdrop-blur">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-cyan-400" /> Retail (s₀)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-emerald-500" /> Full Stock
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-amber-500" /> Partial / Frontier
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-indigo-500" /> Visited
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-pink-500" /> Active Node
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-red-500" /> Blocked / Empty
        </span>
      </div>

      <div className="pointer-events-none absolute bottom-3 right-3 hidden rounded-md border border-slate-800 bg-slate-950/85 px-2.5 py-1 text-[10px] text-slate-400 sm:block">
        Drag to orbit • Scroll to zoom • Click any road to inspect/disrupt
      </div>
    </div>
  );
}
