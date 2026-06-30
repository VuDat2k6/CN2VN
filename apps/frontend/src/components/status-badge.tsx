import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export function StatusBadge({ value }: { value: string | number }) {
  const text = String(value);
  const numeric = typeof value === "number" ? value : Number.NaN;
  const normalized = text.toLowerCase();
  const danger = normalized.includes("blocked") || normalized.includes("failed") || normalized.includes("high") || numeric >= 8;
  const warn = normalized.includes("pending") || normalized.includes("review") || normalized.includes("paused") || (numeric >= 6 && numeric < 8);
  const good = normalized.includes("success") || normalized.includes("completed") || normalized.includes("strong") || normalized.includes("approved") || numeric < 4;

  return (
    <Badge
      variant="outline"
      className={cn(
        "border-transparent font-semibold",
        danger && "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
        warn && "bg-amber-50 text-amber-800 ring-1 ring-amber-200",
        good && "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
        !danger && !warn && !good && "bg-slate-100 text-slate-700 ring-1 ring-slate-200"
      )}
    >
      {text}
    </Badge>
  );
}
