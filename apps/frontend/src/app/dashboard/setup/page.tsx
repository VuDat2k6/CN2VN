"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, CircleHelp, RefreshCw, ServerCog, XCircle } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { getSetupStatus, SetupStatus, SetupStatusItem } from "@/lib/api";
import { cn } from "@/lib/utils";

const statusIcon = {
  ok: CheckCircle2,
  warning: AlertTriangle,
  error: XCircle,
};

const statusClass = {
  ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
  warning: "border-amber-200 bg-amber-50 text-amber-800",
  error: "border-rose-200 bg-rose-50 text-rose-800",
};

function itemOrder(item: SetupStatusItem) {
  if (item.status === "error") return 0;
  if (item.status === "warning") return 1;
  return 2;
}

function SetupItemCard({ item }: { item: SetupStatusItem }) {
  const Icon = statusIcon[item.status] ?? CircleHelp;

  return (
    <Card className="overflow-hidden">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <div className={cn("flex size-9 shrink-0 items-center justify-center rounded-lg border", statusClass[item.status])}>
              <Icon className="size-4" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <div className="text-sm font-semibold">{item.label}</div>
                <Badge variant={item.status === "error" ? "destructive" : item.status === "warning" ? "outline" : "secondary"}>
                  {item.status}
                </Badge>
              </div>
              <div className="mt-2 break-words text-sm leading-6 text-muted-foreground">{item.detail}</div>
            </div>
          </div>
          <Badge variant={item.required ? "default" : "outline"}>{item.required ? "required" : "optional"}</Badge>
        </div>
      </CardContent>
    </Card>
  );
}

export default function SetupPage() {
  const [status, setStatus] = useState<SetupStatus | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    setStatus(await getSetupStatus());
    setLoading(false);
  }

  useEffect(() => {
    refresh();
  }, []);

  const sortedItems = useMemo(() => {
    return [...(status?.items ?? [])].sort((a, b) => itemOrder(a) - itemOrder(b) || a.label.localeCompare(b.label));
  }, [status]);

  const counts = useMemo(() => {
    return sortedItems.reduce(
      (acc, item) => {
        acc[item.status] += 1;
        return acc;
      },
      { ok: 0, warning: 0, error: 0 }
    );
  }, [sortedItems]);

  return (
    <section>
      <PageHeader
        eyebrow="Readiness"
        title="Setup status"
        actions={
          <Button variant="outline" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCw className={cn("size-4", loading && "animate-spin")} />
            Refresh
          </Button>
        }
      />

      <div className="mb-5 rounded-lg border bg-card p-4 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-3">
            <div className={cn("flex size-10 items-center justify-center rounded-lg border", status?.ok ? statusClass.ok : statusClass.error)}>
              <ServerCog className="size-5" />
            </div>
            <div>
              <div className="text-sm font-semibold">{status?.ok ? "Pipeline ready" : "Pipeline needs attention"}</div>
              <div className="mt-1 text-sm text-muted-foreground">
                {status?.checked_at ? `Checked ${new Date(status.checked_at).toLocaleString()}` : "Waiting for Python API status."}
              </div>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center text-xs">
            <div className="rounded-lg border px-3 py-2">
              <div className="font-semibold text-emerald-700">{counts.ok}</div>
              <div className="text-muted-foreground">ok</div>
            </div>
            <div className="rounded-lg border px-3 py-2">
              <div className="font-semibold text-amber-700">{counts.warning}</div>
              <div className="text-muted-foreground">warn</div>
            </div>
            <div className="rounded-lg border px-3 py-2">
              <div className="font-semibold text-rose-700">{counts.error}</div>
              <div className="text-muted-foreground">error</div>
            </div>
          </div>
        </div>
      </div>

      {!loading && !status ? (
        <Card>
          <CardContent className="flex min-h-40 flex-col items-center justify-center gap-2 text-center">
            <XCircle className="size-8 text-rose-700" />
            <div className="text-sm font-medium">Setup status is unavailable</div>
            <div className="max-w-md text-sm leading-6 text-muted-foreground">Check that the frontend and Python API are both running.</div>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {sortedItems.map((item) => (
          <SetupItemCard key={item.key} item={item} />
        ))}
      </div>
    </section>
  );
}
