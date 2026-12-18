import { useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html } from "@react-three/drei";
import type { Mesh } from "three";

import type { GraphNodeOut } from "../../types/network";

export type NodeSearchState = "NONE" | "CLOSED" | "FRONTIER" | "CURRENT";

interface StoreNodeMeshProps {
  node: GraphNodeOut;
  isActiveRetail: boolean;
  wholesaleStock: number | null;
  wholesaleUnitPrice: number | null;
  requestedQty: number;
  maxWholesaleStock: number;
  searchState: NodeSearchState;
  isGoalNode: boolean;
  onSelectNode?: (node: GraphNodeOut) => void;
}

export function StoreNodeMesh({
  node,
  isActiveRetail,
  wholesaleStock,
  wholesaleUnitPrice,
  requestedQty,
  maxWholesaleStock,
  searchState,
  isGoalNode,
  onSelectNode,
}: StoreNodeMeshProps) {
  const [hovered, setHovered] = useState(false);
  const retailRingRef = useRef<Mesh | null>(null);
  const frontierRingRef = useRef<Mesh | null>(null);
  const currentBeamRef = useRef<Mesh | null>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (retailRingRef.current) {
      retailRingRef.current.rotation.z = t * 0.85;
    }
    if (frontierRingRef.current) {
      const pulse = 1 + Math.sin(t * 5.0) * 0.16;
      frontierRingRef.current.scale.set(pulse, pulse, 1);
    }
    if (currentBeamRef.current) {
      const beamScale = 1 + Math.sin(t * 7.0) * 0.22;
      currentBeamRef.current.scale.set(beamScale, 1, beamScale);
    }
  });

  const isWholesale = node.node_type === "WHOLESALE";
  const isRetail = node.node_type === "RETAIL";

  // Determine wholesale eligibility color from docs/design-system.md
  let wholesaleColor = "#ef4444";
  let wholesaleStatusLabel = "Out of Stock";
  if (isWholesale && wholesaleStock !== null) {
    if (wholesaleStock >= requestedQty) {
      wholesaleColor = "#10b981";
      wholesaleStatusLabel = "Sufficient";
    } else if (wholesaleStock > 0) {
      wholesaleColor = "#f59e0b";
      wholesaleStatusLabel = "Partial (Split)";
    }
  }

  const stockRatio =
    isWholesale && wholesaleStock !== null && maxWholesaleStock > 0
      ? Math.min(1, wholesaleStock / maxWholesaleStock)
      : 0;
  const barHeight = Math.max(0.22, stockRatio * 2.4);

  const searchRingColor =
    searchState === "CURRENT"
      ? "#ec4899"
      : searchState === "FRONTIER"
        ? "#f59e0b"
        : searchState === "CLOSED"
          ? "#6366f1"
          : null;

  return (
    <group
      position={[node.x_coord, node.y_coord, node.z_coord]}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
      }}
      onPointerOut={(e) => {
        e.stopPropagation();
        setHovered(false);
      }}
      onClick={(e) => {
        e.stopPropagation();
        onSelectNode?.(node);
      }}
    >
      {/* RETAIL NODE MESH */}
      {isRetail ? (
        <group>
          <mesh position={[0, 0.35, 0]} castShadow>
            <boxGeometry args={[1.2, 0.7, 1.2]} />
            <meshStandardMaterial
              color={isActiveRetail ? "#0891b2" : "#1e3a5f"}
              emissive={isActiveRetail ? "#06b6d4" : "#0ea5e9"}
              emissiveIntensity={isActiveRetail ? 0.45 : 0.12}
              roughness={0.35}
              metalness={0.45}
            />
          </mesh>
          {isActiveRetail ? (
            <>
              <mesh position={[0, 0.95, 0]} castShadow>
                <cylinderGeometry args={[0.32, 0.45, 0.6, 8]} />
                <meshStandardMaterial
                  color="#22d3ee"
                  emissive="#06b6d4"
                  emissiveIntensity={0.8}
                />
              </mesh>
              <mesh
                ref={retailRingRef}
                position={[0, 0.06, 0]}
                rotation={[-Math.PI / 2, 0, 0]}
              >
                <ringGeometry args={[0.92, 1.15, 32]} />
                <meshBasicMaterial color="#06b6d4" transparent opacity={0.85} />
              </mesh>
            </>
          ) : null}
          <Html position={[0, isActiveRetail ? 1.85 : 1.2, 0]} center style={{ pointerEvents: "none" }}>
            <div
              className={`tabular-mono whitespace-nowrap rounded-md border px-1.5 py-0.5 text-[10px] font-bold shadow ${
                isActiveRetail
                  ? "border-cyan-400/70 bg-cyan-950/90 text-cyan-200"
                  : "border-slate-700 bg-slate-900/85 text-slate-300"
              }`}
            >
              {isActiveRetail ? `s₀ ${node.code}` : node.code}
            </div>
          </Html>
        </group>
      ) : null}

      {/* WHOLESALE NODE MESH + VERTICAL STOCK BAR */}
      {isWholesale ? (
        <group>
          {/* Base warehouse structure */}
          <mesh position={[0, 0.35, 0]} castShadow>
            <boxGeometry args={[1.45, 0.7, 1.15]} />
            <meshStandardMaterial
              color={wholesaleStock === 0 ? "#1e293b" : "#0f172a"}
              emissive={isGoalNode ? "#10b981" : wholesaleColor}
              emissiveIntensity={wholesaleStock === 0 ? 0.06 : isGoalNode ? 0.6 : 0.2}
              roughness={0.45}
              metalness={0.4}
            />
          </mesh>

          {/* 3D Vertical Stock Level Bar */}
          <mesh position={[0.48, 0.7 + barHeight / 2, 0]} castShadow>
            <boxGeometry args={[0.32, barHeight, 0.32]} />
            <meshStandardMaterial
              color={wholesaleColor}
              emissive={wholesaleColor}
              emissiveIntensity={wholesaleStock === 0 ? 0.15 : 0.65}
              roughness={0.25}
            />
          </mesh>

          {/* Empty Stockout Warning Ring */}
          {wholesaleStock === 0 ? (
            <mesh position={[0, 0.05, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[0.95, 1.12, 24]} />
              <meshBasicMaterial color="#ef4444" transparent opacity={0.7} />
            </mesh>
          ) : null}

          <Html position={[0, 1.35 + barHeight * 0.45, 0]} center style={{ pointerEvents: "none" }}>
            <div
              className={`tabular-mono whitespace-nowrap rounded-md border px-1.5 py-0.5 text-[10px] font-semibold shadow ${
                isGoalNode
                  ? "border-emerald-400 bg-emerald-950/95 text-emerald-200"
                  : wholesaleStock === 0
                    ? "border-red-500/50 bg-slate-950/90 text-red-300"
                    : wholesaleStock !== null && wholesaleStock >= requestedQty
                      ? "border-emerald-500/60 bg-slate-950/90 text-emerald-300"
                      : "border-amber-500/60 bg-slate-950/90 text-amber-300"
              }`}
            >
              {node.code}
              {wholesaleStock !== null ? ` (${wholesaleStock})` : ""}
            </div>
          </Html>
        </group>
      ) : null}

      {/* INTERSECTION NODE MESH */}
      {!isRetail && !isWholesale ? (
        <group>
          <mesh position={[0, 0.1, 0]}>
            <cylinderGeometry args={[0.3, 0.36, 0.2, 16]} />
            <meshStandardMaterial
              color={
                searchRingColor ?? (hovered ? "#94a3b8" : "#475569")
              }
              emissive={searchRingColor ?? "#000000"}
              emissiveIntensity={searchRingColor ? 0.55 : 0}
              roughness={0.5}
            />
          </mesh>
        </group>
      ) : null}

      {/* AI SEARCH REPLAY HALOS */}
      {searchState === "CLOSED" ? (
        <mesh position={[0, 0.04, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.55, 0.78, 24]} />
          <meshBasicMaterial color="#6366f1" transparent opacity={0.85} />
        </mesh>
      ) : null}

      {searchState === "FRONTIER" ? (
        <mesh ref={frontierRingRef} position={[0, 0.06, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.62, 0.9, 24]} />
          <meshBasicMaterial color="#f59e0b" transparent opacity={0.95} />
        </mesh>
      ) : null}

      {searchState === "CURRENT" ? (
        <group>
          <mesh ref={currentBeamRef} position={[0, 1.8, 0]}>
            <cylinderGeometry args={[0.14, 0.28, 3.6, 16]} />
            <meshBasicMaterial color="#ec4899" transparent opacity={0.45} />
          </mesh>
          <mesh position={[0, 0.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.7, 1.05, 24]} />
            <meshBasicMaterial color="#ec4899" transparent opacity={0.95} />
          </mesh>
        </group>
      ) : null}

      {/* HOVER TOOLTIP */}
      {hovered ? (
        <Html position={[0, 2.7, 0]} center style={{ pointerEvents: "none" }}>
          <div className="min-w-[175px] rounded-lg border border-slate-700 bg-slate-950/95 p-2.5 text-left shadow-xl">
            <div className="flex items-center justify-between gap-2">
              <span className="tabular-mono text-xs font-bold text-slate-50">{node.code}</span>
              <span className="text-[10px] uppercase text-slate-400">{node.zone}</span>
            </div>
            <p className="mt-0.5 text-[11px] font-medium text-slate-300">{node.label}</p>
            {isWholesale ? (
              <div className="tabular-mono mt-1.5 space-y-0.5 border-t border-slate-800 pt-1.5 text-[10px]">
                <p className="text-slate-300">
                  Stock: <span className="font-semibold text-slate-50">{wholesaleStock ?? 0}</span> (
                  {wholesaleStatusLabel})
                </p>
                <p className="text-slate-300">
                  Unit Price:{" "}
                  <span className="text-emerald-300">
                    ${(wholesaleUnitPrice ?? 0).toFixed(2)}
                  </span>
                </p>
                <p className="text-slate-400">
                  Dispatch Fee: ${(node.base_dispatch_fee ?? 0).toFixed(2)}
                </p>
              </div>
            ) : null}
          </div>
        </Html>
      ) : null}
    </group>
  );
}
