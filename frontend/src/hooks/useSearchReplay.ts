import { useCallback, useEffect, useMemo, useState } from "react";

import type { SearchRunLegOut, SearchRunOut } from "../types/supply";

export type ReplaySpeed = 0.5 | 1 | 2 | 4;
export type LegFilter = "ALL" | number;

export interface ReplayFrame {
  globalStep: number;
  legOrder: number;
  legType: "PICKUP" | "RETURN";
  legStep: number;
  legTotalSteps: number;
  currentNodeId: number;
  frontierNodeIds: Set<number>;
  closedNodeIds: Set<number>;
  completedLegOrders: Set<number>;
}

export interface SearchReplayState {
  frames: ReplayFrame[];
  stepIndex: number;
  totalSteps: number;
  isPlaying: boolean;
  isAtEnd: boolean;
  speed: ReplaySpeed;
  legFilter: LegFilter;
  currentFrame: ReplayFrame | null;
  currentNodeId: number | null;
  frontierNodeIds: Set<number>;
  closedNodeIds: Set<number>;
  visibleRouteLegs: SearchRunLegOut[];
  setStepIndex: (step: number) => void;
  setSpeed: (speed: ReplaySpeed) => void;
  setLegFilter: (filter: LegFilter) => void;
  play: () => void;
  pause: () => void;
  togglePlay: () => void;
  stepForward: () => void;
  stepBackward: () => void;
  jumpToStart: () => void;
  jumpToEnd: () => void;
}

const EMPTY_SET = new Set<number>();

export function useSearchReplay(
  activeRun: SearchRunOut | null,
  autoPlayOnRunChange = true
): SearchReplayState {
  const [legFilter, setLegFilterState] = useState<LegFilter>("ALL");
  const [stepIndex, setStepIndexState] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [speed, setSpeed] = useState<ReplaySpeed>(1);

  const selectedLegs = useMemo(() => {
    if (!activeRun) {
      return [];
    }
    const sorted = [...activeRun.legs].sort((a, b) => a.leg_order - b.leg_order);
    if (legFilter === "ALL") {
      return sorted;
    }
    return sorted.filter((leg) => leg.leg_order === legFilter);
  }, [activeRun, legFilter]);

  const frames = useMemo<ReplayFrame[]>(() => {
    const built: ReplayFrame[] = [];
    const completedSoFar = new Set<number>();

    for (const leg of selectedLegs) {
      const snapshots = leg.frontier_snapshots;
      const totalLegSteps = snapshots.length;

      snapshots.forEach((snap, idx) => {
        const isLastStepOfLeg = idx === totalLegSteps - 1;
        if (isLastStepOfLeg && leg.path_edge_ids.length > 0) {
          completedSoFar.add(leg.leg_order);
        }
        built.push({
          globalStep: built.length,
          legOrder: leg.leg_order,
          legType: leg.leg_type,
          legStep: idx + 1,
          legTotalSteps: totalLegSteps,
          currentNodeId: snap.current_node_id,
          frontierNodeIds: new Set(snap.frontier_node_ids),
          closedNodeIds: new Set(snap.closed_node_ids),
          completedLegOrders: new Set(completedSoFar),
        });
      });

      if (totalLegSteps === 0 && leg.path_edge_ids.length > 0) {
        completedSoFar.add(leg.leg_order);
      }
    }

    return built;
  }, [selectedLegs]);

  // Reset legFilter when switching to a completely new SearchRun
  useEffect(() => {
    setLegFilterState("ALL");
  }, [activeRun?.id]);

  // Reset playback cursor whenever activeRun or legFilter changes
  useEffect(() => {
    setStepIndexState(0);
    if (activeRun && frames.length > 1 && autoPlayOnRunChange) {
      setIsPlaying(true);
    } else {
      setIsPlaying(false);
    }
  }, [activeRun?.id, legFilter, frames.length, autoPlayOnRunChange]);

  // Playback interval timer
  useEffect(() => {
    if (!isPlaying || frames.length <= 1) {
      return;
    }

    const intervalMs = Math.max(85, Math.round(480 / speed));
    const timer = window.setInterval(() => {
      setStepIndexState((prev) => {
        if (prev >= frames.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        const next = prev + 1;
        if (next >= frames.length - 1) {
          setIsPlaying(false);
        }
        return next;
      });
    }, intervalMs);

    return () => window.clearInterval(timer);
  }, [isPlaying, speed, frames.length]);

  const clampedStep = frames.length === 0 ? 0 : Math.min(Math.max(0, stepIndex), frames.length - 1);
  const currentFrame = frames.length > 0 ? frames[clampedStep] : null;
  const isAtEnd = frames.length > 0 && clampedStep >= frames.length - 1;

  const setStepIndex = useCallback(
    (nextStep: number) => {
      setIsPlaying(false);
      if (frames.length === 0) {
        setStepIndexState(0);
        return;
      }
      setStepIndexState(Math.min(Math.max(0, nextStep), frames.length - 1));
    },
    [frames.length]
  );

  const setLegFilter = useCallback((filter: LegFilter) => {
    setIsPlaying(false);
    setLegFilterState(filter);
    setStepIndexState(0);
  }, []);

  const play = useCallback(() => {
    if (frames.length === 0) {
      return;
    }
    if (clampedStep >= frames.length - 1) {
      setStepIndexState(0);
    }
    setIsPlaying(true);
  }, [frames.length, clampedStep]);

  const pause = useCallback(() => {
    setIsPlaying(false);
  }, []);

  const togglePlay = useCallback(() => {
    if (isPlaying) {
      pause();
    } else {
      play();
    }
  }, [isPlaying, pause, play]);

  const stepForward = useCallback(() => {
    setIsPlaying(false);
    if (frames.length === 0) {
      return;
    }
    setStepIndexState((prev) => Math.min(prev + 1, frames.length - 1));
  }, [frames.length]);

  const stepBackward = useCallback(() => {
    setIsPlaying(false);
    setStepIndexState((prev) => Math.max(prev - 1, 0));
  }, []);

  const jumpToStart = useCallback(() => {
    setIsPlaying(false);
    setStepIndexState(0);
  }, []);

  const jumpToEnd = useCallback(() => {
    setIsPlaying(false);
    if (frames.length > 0) {
      setStepIndexState(frames.length - 1);
    }
  }, [frames.length]);

  const visibleRouteLegs = useMemo(() => {
    if (!activeRun || !activeRun.goal_reached) {
      return [];
    }
    if (!currentFrame) {
      return selectedLegs;
    }
    return selectedLegs.filter((leg) => currentFrame.completedLegOrders.has(leg.leg_order));
  }, [activeRun, currentFrame, selectedLegs]);

  return {
    frames,
    stepIndex: clampedStep,
    totalSteps: frames.length,
    isPlaying,
    isAtEnd,
    speed,
    legFilter,
    currentFrame,
    currentNodeId: currentFrame?.currentNodeId ?? null,
    frontierNodeIds: currentFrame?.frontierNodeIds ?? EMPTY_SET,
    closedNodeIds: currentFrame?.closedNodeIds ?? EMPTY_SET,
    visibleRouteLegs,
    setStepIndex,
    setSpeed,
    setLegFilter,
    play,
    pause,
    togglePlay,
    stepForward,
    stepBackward,
    jumpToStart,
    jumpToEnd,
  };
}
