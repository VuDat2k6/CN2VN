import { CheckCircle2, Circle, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export function WorkflowStep({
  label,
  active,
  complete,
}: {
  label: string;
  active?: boolean;
  complete?: boolean;
}) {
  return (
    <div className={cn("flex min-w-0 items-center gap-2 rounded-lg border px-3 py-2 text-sm", active && "border-primary bg-primary/5")}>
      {complete ? (
        <CheckCircle2 className="size-4 text-emerald-600" />
      ) : active ? (
        <Loader2 className="size-4 animate-spin text-primary" />
      ) : (
        <Circle className="size-4 text-muted-foreground" />
      )}
      <span className="truncate">{label}</span>
    </div>
  );
}
