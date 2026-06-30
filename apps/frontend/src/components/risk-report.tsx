"use client";

import { AlertTriangle, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "./status-badge";

export function RiskReport({ score, flags = ["no_permission_signal"] }: { score: number; flags?: string[] }) {
  const [acknowledged, setAcknowledged] = useState(false);
  const [reason, setReason] = useState("");
  const canProceed = useMemo(() => score < 6 || (acknowledged && reason.trim().length >= 20), [acknowledged, reason, score]);
  const tone = score >= 8 ? "text-rose-700 bg-rose-50 ring-rose-200" : score >= 6 ? "text-amber-800 bg-amber-50 ring-amber-200" : "text-emerald-700 bg-emerald-50 ring-emerald-200";
  return (
    <section className="space-y-4 rounded-lg border bg-card p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold">
          {score >= 6 ? <AlertTriangle className="size-4 text-amber-700" /> : <ShieldCheck className="size-4 text-emerald-700" />}
          Risk report
        </div>
        <StatusBadge value={score} />
      </div>
      <div className={`rounded-lg p-3 ring-1 ${tone}`}>
        <div className="flex items-end justify-between">
          <span className="text-xs font-medium uppercase">Risk score</span>
          <span className="text-2xl font-semibold tabular-nums">{score}/10</span>
        </div>
        <Progress className="mt-3" value={score * 10} />
      </div>
      <div className="flex flex-wrap gap-2">
        {flags.map((flag) => <StatusBadge key={flag} value={flag} />)}
      </div>
      <div className="flex items-center gap-2 rounded-lg border p-3">
        <Checkbox id="ack-risk" checked={acknowledged} onCheckedChange={(value) => setAcknowledged(Boolean(value))} />
        <Label htmlFor="ack-risk" className="text-sm">Reviewed and acknowledged</Label>
      </div>
      {score >= 6 ? <Textarea value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Reason, minimum 20 characters" /> : null}
      <div className="text-xs font-medium text-muted-foreground">Create job: {canProceed ? "enabled" : "requires acknowledgement"}</div>
    </section>
  );
}
