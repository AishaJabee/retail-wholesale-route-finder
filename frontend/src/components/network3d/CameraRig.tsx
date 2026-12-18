import { useEffect, useMemo, useRef, type ComponentRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";

export type CameraPreset = "3D_ISO" | "2D_TOP";

interface CameraRigProps {
  preset: CameraPreset;
  resetToken: number;
}

const PRESET_POSITIONS: Record<CameraPreset, [number, number, number]> = {
  "3D_ISO": [-2, 24, 30],
  "2D_TOP": [-2, 44, 0.01],
};

const TARGET_CENTER: [number, number, number] = [-2, 0, 0];

export function CameraRig({ preset, resetToken }: CameraRigProps) {
  const controlsRef = useRef<ComponentRef<typeof OrbitControls> | null>(null);
  const { camera } = useThree();
  const isAnimatingRef = useRef(true);

  const desiredPos = useMemo(() => new THREE.Vector3(...PRESET_POSITIONS[preset]), [preset]);
  const desiredTarget = useMemo(() => new THREE.Vector3(...TARGET_CENTER), []);

  useEffect(() => {
    isAnimatingRef.current = true;
  }, [preset, resetToken]);

  useFrame((_, delta) => {
    if (!isAnimatingRef.current) {
      return;
    }
    const alpha = Math.min(1, delta * 5.5);
    camera.position.lerp(desiredPos, alpha);
    if (controlsRef.current) {
      controlsRef.current.target.lerp(desiredTarget, alpha);
      controlsRef.current.update();
    }
    if (camera.position.distanceTo(desiredPos) < 0.08) {
      camera.position.copy(desiredPos);
      if (controlsRef.current) {
        controlsRef.current.target.copy(desiredTarget);
        controlsRef.current.update();
      }
      isAnimatingRef.current = false;
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      minDistance={10}
      maxDistance={72}
      maxPolarAngle={Math.PI / 2 - 0.05}
      onStart={() => {
        isAnimatingRef.current = false;
      }}
    />
  );
}
