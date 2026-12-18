import {
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  SkipBack,
  SkipForward,
} from "lucide-react";

import type { LegFilter, ReplaySpeed, SearchReplayState } from "../../hooks/useSearchReplay";
import type { GraphNodeOut } from "../../types/network";
import type { SearchRunLegOut } from "../../types/supply";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Select } from "../ui/Input";

interface ReplayScrubberProps {
  replay: SearchReplayState;
  legs: SearchRunLegOut[];
  nodeMap: Map<number, GraphNodeOut>;
}

const SPEEDS: ReplaySpeed[] = [0.5, 1, 2, 4];

export function ReplayScrubber({ replay, legs, nodeMap }: ReplayScrubberProps) {
  const {
    stepIndex,
    totalSteps,
    isPlaying,
    speed,
    legFilter,
    currentFrame,
    setStepIndex,
    setSpeed,
    setLegFilter,
    togglePlay,
    stepBackward,
    stepForward,
    jumpToStart,
    jumpToEnd,
  } = replay;

  const currentNode = currentFrame ? nodeMap.get(currentFrame.currentNodeId) : null;

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/95 p-3.5 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {/* Playback Buttons */}
        <div className="flex items-center gap-1.5">
          <Button
            size="sm"
            variant="ghost"
            disabled={totalSteps === 0 || stepIndex === 0}
            onClick={jumpToStart}
            aria-label="Jump to start"
          >
            <SkipBack className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={totalSteps === 0 || stepIndex === 0}
            onClick={stepBackward}
            aria-label="Step backward"
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <Button
            size="sm"
            variant="primary"
            disabled={totalSteps <= 1}
            onClick={togglePlay}
            className="min-w-[84px]"
          >
            {isPlaying ? (
              <>
                <Pause className="h-3.5 w-3.5" />
                Pause
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" />
                Replay
              </>
            )}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={totalSteps === 0 || stepIndex >= totalSteps - 1}
            onClick={stepForward}
            aria-label="Step forward"
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={totalSteps === 0 || stepIndex >= totalSteps - 1}
            onClick={jumpToEnd}
            aria-label="Jump to end"
          >
            <SkipForward className="h-3.5 w-3.5" />
          </Button>
        </div>

        {/* Step Info Badges */}
        <div className="flex flex-wrap items-center gap-2">
          {currentFrame ? (
            <>
              <Badge tone="pink" className="tabular-mono">
                Node: {currentNode?.code ?? currentFrame.currentNodeId}
              </Badge>
              <Badge tone="amber" className="tabular-mono">
                Frontier: {currentFrame.frontierNodeIds.size}
              </Badge>
              <Badge tone="indigo" className="tabular-mono">
                Closed: {currentFrame.closedNodeIds.size}
              </Badge>
              <Badge tone="neutral" className="tabular-mono">
                Leg {currentFrame.legOrder} ({currentFrame.legType})
              </Badge>
            </>
          ) : (
            <span className="text-xs text-slate-400">
              Run a search or comparison to animate node expansion
            </span>
          )}
        </div>

        {/* Speed & Leg Filter */}
        <div className="flex items-center gap-2">
          {legs.length > 1 ? (
            <Select
              aria-label="Filter replay leg"
              value={legFilter === "ALL" ? "ALL" : String(legFilter)}
              onChange={(e) => {
                const raw = e.target.value;
                setLegFilter(raw === "ALL" ? ("ALL" as LegFilter) : Number(raw));
              }}
              className="h-8 w-36 text-xs"
            >
              <option value="ALL">All Legs ({legs.length})</option>
              {legs.map((leg) => (
                <option key={leg.leg_order} value={leg.leg_order}>
                  Leg {leg.leg_order} ({leg.leg_type})
                </option>
              ))}
            </Select>
          ) : null}

          <div className="flex items-center rounded-lg border border-slate-800 bg-slate-950 p-0.5">
            {SPEEDS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSpeed(s)}
                className={`tabular-mono rounded px-2 py-1 text-[11px] font-medium transition-colors ${
                  speed === s
                    ? "bg-cyan-500/20 text-cyan-300"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {s}x
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Progress Scrubber */}
      <div className="mt-3 flex items-center gap-3">
        <input
          type="range"
          min={0}
          max={Math.max(0, totalSteps - 1)}
          value={stepIndex}
          disabled={totalSteps <= 1}
          onChange={(e) => setStepIndex(Number(e.target.value))}
          aria-label="Search step scrubber"
          className="h-1.5 w-full cursor-pointer accent-cyan-400 disabled:cursor-not-allowed disabled:opacity-40"
        />
        <span className="tabular-mono shrink-0 text-xs text-slate-300">
          {totalSteps > 0 ? `${stepIndex + 1} / ${totalSteps}` : "0 / 0"}
        </span>
      </div>
    </div>
  );
}
