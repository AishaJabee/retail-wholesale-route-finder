import { useMemo, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html, Line } from "@react-three/drei";
import * as THREE from "three";

import type { GraphEdgeOut, GraphNodeOut } from "../../types/network";

interface RoadEdgeMeshProps {
  edge: GraphEdgeOut;
  fromNode: GraphNodeOut;
  toNode: GraphNodeOut;
  hasReverseEdge: boolean;
  isSelected: boolean;
  onSelectEdge: (edge: GraphEdgeOut) => void;
}

function getTrafficColor(trafficMultiplier: number): string {
  if (trafficMultiplier >= 2.2) {
    return "#ef4444";
  }
  if (trafficMultiplier >= 1.5) {
    return "#f97316";
  }
  if (trafficMultiplier > 1.15) {
    return "#f59e0b";
  }
  return "#475569";
}

export function RoadEdgeMesh({
  edge,
  fromNode,
  toNode,
  hasReverseEdge,
  isSelected,
  onSelectEdge,
}: RoadEdgeMeshProps) {
  const [hovered, setHovered] = useState(false);
  const pulseRef = useRef<THREE.Mesh | null>(null);

  const geometryData = useMemo(() => {
    const start = new THREE.Vector3(fromNode.x_coord, fromNode.y_coord + 0.14, fromNode.z_coord);
    const end = new THREE.Vector3(toNode.x_coord, toNode.y_coord + 0.14, toNode.z_coord);
    const dir = new THREE.Vector3().subVectors(end, start);
    const length = dir.length();
    const unitDir = dir.clone().normalize();

    // Offset parallel lanes slightly so bidirectional edges are both visible and clickable
    const lateralOffset = hasReverseEdge ? 0.16 : 0;
    const perp = new THREE.Vector3(-unitDir.z, 0, unitDir.x).multiplyScalar(lateralOffset);

    const p1 = start.clone().add(perp);
    const p2 = end.clone().add(perp);
    const midpoint = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5);

    const quaternion = new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0, 1, 0),
      unitDir
    );

    return {
      p1,
      p2,
      midpoint,
      length,
      quaternion,
      points: [
        [p1.x, p1.y, p1.z] as [number, number, number],
        [p2.x, p2.y, p2.z] as [number, number, number],
      ],
    };
  }, [fromNode, toNode, hasReverseEdge]);

  useFrame(({ clock }) => {
    if (!pulseRef.current || !edge.is_one_way || edge.is_blocked) {
      return;
    }
    const progress = (clock.getElapsedTime() * 0.45 + edge.id * 0.13) % 1;
    pulseRef.current.position.lerpVectors(geometryData.p1, geometryData.p2, progress);
  });

  const roadColor = isSelected
    ? "#38bdf8"
    : hovered
      ? "#94a3b8"
      : edge.is_blocked
        ? "#ef4444"
        : getTrafficColor(edge.traffic_multiplier);

  return (
    <group>
      {/* Invisible slightly wider hitbox cylinder for smooth clicking */}
      <mesh
        position={geometryData.midpoint}
        quaternion={geometryData.quaternion}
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
          onSelectEdge(edge);
        }}
      >
        <cylinderGeometry args={[0.18, 0.18, geometryData.length, 6]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>

      {edge.is_blocked ? (
        <group>
          <Line
            points={geometryData.points}
            color="#ef4444"
            lineWidth={2.5}
            dashed
            dashSize={0.45}
            gapSize={0.35}
          />
          {/* Glowing red X barrier marker at midpoint */}
          <group position={[geometryData.midpoint.x, geometryData.midpoint.y + 0.25, geometryData.midpoint.z]}>
            <mesh rotation={[0, Math.PI / 4, 0]}>
              <boxGeometry args={[0.75, 0.18, 0.14]} />
              <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={0.9} />
            </mesh>
            <mesh rotation={[0, -Math.PI / 4, 0]}>
              <boxGeometry args={[0.75, 0.18, 0.14]} />
              <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={0.9} />
            </mesh>
          </group>
        </group>
      ) : (
        <mesh position={geometryData.midpoint} quaternion={geometryData.quaternion}>
          <cylinderGeometry
            args={[isSelected || hovered ? 0.085 : 0.055, isSelected || hovered ? 0.085 : 0.055, geometryData.length, 8]}
          />
          <meshStandardMaterial
            color={roadColor}
            emissive={isSelected ? "#0ea5e9" : edge.traffic_multiplier >= 1.5 ? roadColor : "#000000"}
            emissiveIntensity={isSelected ? 0.8 : edge.traffic_multiplier >= 1.5 ? 0.35 : 0}
            roughness={0.5}
          />
        </mesh>
      )}

      {/* Animated directional cone for one-way streets */}
      {edge.is_one_way && !edge.is_blocked ? (
        <mesh
          ref={pulseRef}
          position={geometryData.midpoint}
          quaternion={geometryData.quaternion}
        >
          <coneGeometry args={[0.16, 0.38, 10]} />
          <meshStandardMaterial color="#38bdf8" emissive="#06b6d4" emissiveIntensity={0.85} />
        </mesh>
      ) : null}

      {/* Hover Tooltip */}
      {hovered ? (
        <Html
          position={[geometryData.midpoint.x, geometryData.midpoint.y + 0.8, geometryData.midpoint.z]}
          center
          style={{ pointerEvents: "none" }}
        >
          <div className="whitespace-nowrap rounded-lg border border-slate-700 bg-slate-950/95 px-2.5 py-1.5 text-[10px] shadow-xl">
            <p className="font-semibold text-slate-100">{edge.road_name}</p>
            <p className="tabular-mono text-slate-400">
              {fromNode.code} → {toNode.code} • {edge.distance_km.toFixed(2)} km •{" "}
              {edge.traffic_multiplier.toFixed(1)}x
              {edge.toll_cost > 0 ? ` • $${edge.toll_cost.toFixed(2)} toll` : ""}
              {edge.is_blocked ? " • BLOCKED" : ""}
              {edge.is_one_way ? " • 1-WAY" : ""}
            </p>
          </div>
        </Html>
      ) : null}
    </group>
  );
}
