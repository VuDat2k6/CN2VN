"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { PauseCircle, PlayCircle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { StatusBadge } from "@/components/status-badge";
import { PageHeader } from "@/components/page-header";
import { MetricCard } from "@/components/metric-card";
import { listSeries, SeriesTracker, updateSeriesStatus } from "@/lib/api";

export default function SeriesPage() {
  const [items, setItems] = useState<SeriesTracker[]>([]);

  useEffect(() => {
    listSeries().then(setItems);
  }, []);

  const stats = useMemo(() => {
    const active = items.filter((item) => item.status !== "paused").length;
    const pending = items.reduce((sum, item) => sum + (item.pending ?? 0), 0);
    const cn = items.reduce((sum, item) => sum + (item.total_episodes_cn ?? item.cn ?? 0), 0);
    const vn = items.reduce((sum, item) => sum + (item.total_episodes_vn ?? item.vn ?? 0), 0);
    return { active, pending, cn, vn };
  }, [items]);

  return (
    <section>
      <PageHeader
        eyebrow="Series tracker"
        title="Tracked series"
        actions={
          <Button variant="outline" size="sm" onClick={() => listSeries().then(setItems)}>
            <RefreshCw className="size-4" />
            Refresh
          </Button>
        }
      />

      <div className="mb-5 grid gap-3 md:grid-cols-4">
        <MetricCard label="Active" value={stats.active} detail="tracked channels" tone="green" />
        <MetricCard label="Pending" value={stats.pending} detail="manual confirmations" tone="amber" />
        <MetricCard label="CN episodes" value={stats.cn} detail="detected upstream" />
        <MetricCard label="VN episodes" value={stats.vn} detail="localized outputs" />
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Series</TableHead>
                <TableHead>Health</TableHead>
                <TableHead>Coverage</TableHead>
                <TableHead>Next check</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((item) => {
                const cn = item.total_episodes_cn ?? item.cn ?? 0;
                const vn = item.total_episodes_vn ?? item.vn ?? 0;
                return (
                  <TableRow key={item.id}>
                    <TableCell>
                      <Link className="font-medium hover:text-primary" href={`/dashboard/series/${item.id}`}>{item.series_name ?? item.name}</Link>
                      <div className="mt-1 text-xs text-muted-foreground">{item.id}</div>
                    </TableCell>
                    <TableCell><StatusBadge value={item.series_health ?? item.health ?? "unknown"} /></TableCell>
                    <TableCell>
                      <div className="font-medium tabular-nums">{vn}/{cn}</div>
                      <div className="text-xs text-muted-foreground">pending {item.pending ?? 0}</div>
                    </TableCell>
                    <TableCell className="text-muted-foreground">{item.next_check_at ?? "-"}</TableCell>
                    <TableCell className="text-right">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={async () => {
                          const next = item.status === "paused" ? "active" : "paused";
                          await updateSeriesStatus(item.id, next);
                          setItems((prev) => prev.map((current) => current.id === item.id ? { ...current, status: next } : current));
                        }}
                      >
                        {item.status === "paused" ? <PlayCircle className="size-4" /> : <PauseCircle className="size-4" />}
                        {item.status === "paused" ? "Resume" : "Pause"}
                      </Button>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </section>
  );
}
