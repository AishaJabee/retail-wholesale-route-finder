import type { ReactNode } from "react";
import { Card, CardContent } from "./Card";
import { cn } from "../../lib/cn";

interface StatCardProps {
  label: string;
  value: string | number;
  hint?: string;
  icon: ReactNode;
  accentClass?: string;
}

export function StatCard({
  label,
  value,
  hint,
  icon,
  accentClass = "text-cyan-400 bg-cyan-500/10 border-cyan-500/25",
}: StatCardProps) {
  return (
    <Card>
      <CardContent className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
          <p className="tabular-mono text-2xl font-bold tracking-tight text-slate-50">{value}</p>
          {hint ? <p className="text-xs text-slate-400">{hint}</p> : null}
        </div>
        <div
          className={cn(
            "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border",
            accentClass
          )}
        >
          {icon}
        </div>
      </CardContent>
    </Card>
  );
}
