import { useMemo } from "react";
import { Html } from "@react-three/drei";
import type { GraphNodeOut } from "../../types/network";

interface CityGridProps {
  nodes: GraphNodeOut[];
}

interface ZonePlate {
  zone: string;
  centerX: number;
  centerZ: number;
  width: number;
  depth: number;
  accentColor: string;
}

const ZONE_COLORS: Record<string, string> = {
  DOWNTOWN: "#0891b2",
  MIDTOWN: "#4f46e5",
  HARBOR: "#059669",
  NORTH_IND: "#d97706",
};

export function CityGrid({ nodes }: CityGridProps) {
  const zonePlates = useMemo<ZonePlate[]>(() => {
    const bounds = new Map<
      string,
      { minX: number; maxX: number; minZ: number; maxZ: number }
    >();

    for (const node of nodes) {
      const existing = bounds.get(node.zone);
      if (!existing) {
        bounds.set(node.zone, {
          minX: node.x_coord,
          maxX: node.x_coord,
          minZ: node.z_coord,
          maxZ: node.z_coord,
        });
      } else {
        existing.minX = Math.min(existing.minX, node.x_coord);
        existing.maxX = Math.max(existing.maxX, node.x_coord);
        existing.minZ = Math.min(existing.minZ, node.z_coord);
        existing.maxZ = Math.max(existing.maxZ, node.z_coord);
      }
    }

    const plates: ZonePlate[] = [];
    for (const [zone, box] of bounds.entries()) {
      const pad = 2.1;
      plates.push({
        zone,
        centerX: (box.minX + box.maxX) / 2,
        centerZ: (box.minZ + box.maxZ) / 2,
        width: Math.max(4, box.maxX - box.minX + pad * 2),
        depth: Math.max(4, box.maxZ - box.minZ + pad * 2),
        accentColor: ZONE_COLORS[zone] ?? "#334155",
      });
    }
    return plates;
  }, [nodes]);

  return (
    <group>
      {/* Main stylized city ground slab */}
      <mesh position={[-2, -0.35, 0]} receiveShadow>
        <boxGeometry args={[62, 0.3, 44]} />
        <meshStandardMaterial color="#070c18" roughness={0.92} metalness={0.15} />
      </mesh>

      {/* Subtle architectural coordinate grid */}
      <gridHelper args={[62, 62, "#1e293b", "#0f172a"]} position={[-2, -0.19, 0]} />

      {/* District Zone Plates */}
      {zonePlates.map((plate, index) => (
        <group
          key={plate.zone}
          position={[plate.centerX, -0.17 + index * 0.005, plate.centerZ]}
        >
          <mesh receiveShadow>
            <boxGeometry args={[plate.width, 0.06, plate.depth]} />
            <meshStandardMaterial
              color="#0f172a"
              roughness={0.85}
              metalness={0.2}
              transparent
              opacity={0.75}
            />
          </mesh>
          <mesh position={[0, 0.035, -plate.depth / 2 + 0.06]}>
            <boxGeometry args={[plate.width, 0.02, 0.08]} />
            <meshBasicMaterial color={plate.accentColor} transparent opacity={0.55} />
          </mesh>
          <Html
            position={[-plate.width / 2 + 1.4, 0.12, -plate.depth / 2 + 0.9]}
            center
            style={{ pointerEvents: "none" }}
          >
            <span className="tabular-mono select-none whitespace-nowrap rounded bg-slate-950/75 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-widest text-slate-500">
              {plate.zone.replace("_", " ")}
            </span>
          </Html>
        </group>
      ))}
    </group>
  );
}
