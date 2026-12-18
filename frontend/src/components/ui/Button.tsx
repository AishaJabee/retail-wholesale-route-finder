import type { ButtonHTMLAttributes } from "react";
import { cn } from "../../lib/cn";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "emerald";
type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-cyan-500 text-slate-950 font-semibold hover:bg-cyan-400 focus-visible:ring-cyan-400 shadow-sm shadow-cyan-500/20",
  secondary:
    "bg-slate-800 text-slate-100 border border-slate-700 hover:bg-slate-700/80 focus-visible:ring-slate-500",
  ghost:
    "bg-transparent text-slate-300 hover:bg-slate-800/80 hover:text-slate-50 focus-visible:ring-slate-500",
  danger:
    "bg-red-500/15 text-red-300 border border-red-500/40 hover:bg-red-500/25 focus-visible:ring-red-400",
  emerald:
    "bg-emerald-500 text-slate-950 font-semibold hover:bg-emerald-400 focus-visible:ring-emerald-400 shadow-sm shadow-emerald-500/20",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
  md: "h-9 px-4 text-sm rounded-lg gap-2",
  lg: "h-10 px-5 text-sm rounded-xl gap-2",
};

export function Button({
  variant = "primary",
  size = "md",
  className,
  disabled,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled}
      className={cn(
        "inline-flex items-center justify-center whitespace-nowrap transition-colors focus-visible:outline-none focus-visible:ring-2 disabled:pointer-events-none disabled:opacity-50",
        VARIANT_CLASSES[variant],
        SIZE_CLASSES[size],
        className
      )}
      {...props}
    />
  );
}
