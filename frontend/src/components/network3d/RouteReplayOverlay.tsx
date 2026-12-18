import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { Html, Line } from "@react-three/drei";
import * as THREE from "three";

import type { GraphNodeOut } from "../../types/network";
import type { SearchRunLegOut } from "../../types/supply";

interface RouteReplayOverlayProps {
  visibleLegs: SearchRunLegOut[];
  nodeMap: Map<number, GraphNodeOut>;
}

function getLegVisualStyle(leg: SearchRunLegOut, pickupIndex: number): {
  color: string;
  label: string;
  yOffset: number;
  isReturn: boolean;
} {
  if (leg.leg_type === "RETURN") {
    return {
      color: "#14b8a6",
      label: `RETURN (${leg.leg_distance_km.toFixed(1)} km)`,
      yOffset: 0.72,
      isReturn: true,
    };
  }
  const palette = ["#10b981", "#38bdf8", "#a855f7", "#f59e0b"];
  const color = palette[pickupIndex % palette.length];
  const targetLabel = leg.wholesale_store_code ?? `Stop ${leg.leg_order}`;
  return {
    color,
    label: `LEG ${leg.leg_order} • ${targetLabel} (${leg.allocated_quantity})`,
    yOffset: 0.56 + pickupIndex * 0.12,
    isReturn: false,
  };
}

function LegRouteBeam({
  leg,
  nodeMap,
  pickupIndex,
}: {
  leg: SearchRunLegOut;
  nodeMap: Map<number, GraphNodeOut>;
  pickupIndex: number;
}) {
  const runnerRef = useRef<THREE.Mesh | null>(null);
  const runnerPos = useMemo(() => new THREE.Vector3(), []);
  const style = getLegVisualStyle(leg, pickupIndex);

  const curveData = useMemo(() => {
    const pts: THREE.Vector3[] = [];
    for (const nodeId of leg.path_node_ids) {
      const n = nodeMap.get(nodeId);
      if (n) {
        pts.push(new THREE.Vector3(n.x_coord, n.y_coord + style.yOffset, n.z_coord));
      }
    }
    if (pts.length < 2) {
      return null;
    }
    const curve = new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.12);
    const tubeGeometry = style.isReturn
      ? null
      : new THREE.TubeGeometry(curve, Math.max(24, pts.length * 14), 0.11, 10, false);
    const linePoints = curve.getPoints(Math.max(24, pts.length * 12)).map(
      (p) => [p.x, p.y, p.z] as [number, number, number]
    );
    const midpoint = curve.getPointAt(0.5);

    return { curve, tubeGeometry, linePoints, midpoint };
  }, [leg.path_node_ids, nodeMap, style.yOffset, style.isReturn]);

  useEffect(() => {
    return () => {
      curveData?.tubeGeometry?.dispose();
    };
  }, [curveData]);

  useFrame(({ clock }) => {
    if (!runnerRef.current || !curveData) {
      return;
    }
    const t = (clock.getElapsedTime() * 0.35 + leg.leg_order * 0.2) % 1;
    curveData.curve.getPointAt(t, runnerPos);
    runnerRef.current.position.copy(runnerPos);
  });

  if (!curveData) {
    return null;
  }

  return (
    <group>
      {style.isReturn ? (
        <Line
          points={curveData.linePoints}
          color={style.color}
          lineWidth={4}
          dashed
          dashSize={0.55}
          gapSize={0.3}
        />
      ) : curveData.tubeGeometry ? (
        <mesh geometry={curveData.tubeGeometry}>
          <meshStandardMaterial
            color={style.color}
            emissive={style.color}
            emissiveIntensity={0.85}
            roughness={0.2}
          />
        </mesh>
      ) : null}

      {/* Animated cargo runner pulse */}
      <mesh ref={runnerRef}>
        <sphereGeometry args={[0.22, 16, 16]} />
        <meshStandardMaterial color="#f8fafc" emissive={style.color} emissiveIntensity={1.4} />
      </mesh>

      {/* Leg Tag */}
      <Html
        position={[curveData.midpoint.x, curveData.midpoint.y + 0.55, curveData.midpoint.z]}
        center
        style={{ pointerEvents: "none" }}
      >
        <div
          className="tabular-mono whitespace-nowrap rounded-full border px-2 py-0.5 text-[10px] font-bold shadow-lg"
          style={{
            borderColor: style.color,
            backgroundColor: "rgba(11, 17, 32, 0.92)",
            color: style.color,
          }}
        >
          {style.label}
        </div>
      </Html>
    </group>
  );
}

export function RouteReplayOverlay({ visibleLegs, nodeMap }: RouteReplayOverlayProps) {
  let pickupCounter = 0;
  return (
    <group>
      {visibleLegs.map((leg) => {
        const currentPickupIdx = leg.leg_type === "PICKUP" ? pickupCounter++ : 0;
        return (
          <LegRouteBeam
            key={`${leg.id}-${leg.leg_order}`}
            leg={leg}
            nodeMap={nodeMap}
            pickupIndex={currentPickupIdx}
          />
        );
      })}
    </group>
  );
}
