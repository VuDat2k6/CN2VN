import { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function MetricCard({
  label,
  value,
  detail,
  icon,
  tone = "default",
}: {
  label: string;
  value: string | number;
  detail?: string;
  icon?: ReactNode;
  tone?: "default" | "green" | "amber" | "red";
}) {
  return (
    <div className="rounded-lg border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-xs font-medium uppercase text-muted-foreground">{label}</div>
          <div className="mt-2 text-2xl font-semibold tabular-nums">{value}</div>
          {detail ? <div className="mt-1 text-xs text-muted-foreground">{detail}</div> : null}
        </div>
        {icon ? (
          <div
            className={cn(
              "flex size-9 items-center justify-center rounded-lg border",
              tone === "green" && "border-emerald-200 bg-emerald-50 text-emerald-700",
              tone === "amber" && "border-amber-200 bg-amber-50 text-amber-700",
              tone === "red" && "border-rose-200 bg-rose-50 text-rose-700"
            )}
          >
            {icon}
          </div>
        ) : null}
      </div>
    </div>
  );
}
