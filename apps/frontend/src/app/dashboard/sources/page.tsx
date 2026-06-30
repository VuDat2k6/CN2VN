"use client";

import { useEffect, useMemo, useState } from "react";
import { PlusCircle, Search } from "lucide-react";
import Link from "next/link";
import { listSources } from "@/lib/api";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { StatusBadge } from "@/components/status-badge";
import { PageHeader } from "@/components/page-header";
import { MetricCard } from "@/components/metric-card";

type Source = Awaited<ReturnType<typeof listSources>>[number];

export default function SourcesPage() {
  const [sources, setSources] = useState<Source[]>([]);

  useEffect(() => {
    listSources().then(setSources);
  }, []);

  const stats = useMemo(() => {
    const lowRisk = sources.filter((source) => (source.risk_score ?? source.risk ?? 0) < 6).length;
    const review = sources.filter((source) => (source.risk_score ?? source.risk ?? 0) >= 6).length;
    const avgScore = sources.length ? (sources.reduce((sum, source) => sum + Number(source.final_score ?? source.score ?? 0), 0) / sources.length).toFixed(1) : "0.0";
    return { lowRisk, review, avgScore };
  }, [sources]);

  return (
    <section>
      <PageHeader
        eyebrow="Source desk"
        title="Approved candidates"
        actions={
          <Link className={buttonVariants({ size: "sm" })} href="/dashboard/sources/search">
            <Search className="size-4" />
            Review
          </Link>
        }
      />

      <div className="mb-5 grid gap-3 md:grid-cols-3">
        <MetricCard label="Low risk" value={stats.lowRisk} detail="ready for review" tone="green" />
        <MetricCard label="Needs review" value={stats.review} detail="risk 6 or above" tone="amber" />
        <MetricCard label="Average fit" value={stats.avgScore} detail="Vietnam localization score" />
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Source</TableHead>
                <TableHead>Risk</TableHead>
                <TableHead>Fit</TableHead>
                <TableHead>Treatment</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sources.map((source) => (
                <TableRow key={source.id}>
                  <TableCell>
                    <div className="font-medium">{source.title ?? source.topic ?? source.source_url}</div>
                    <div className="mt-1 max-w-[520px] truncate text-xs text-muted-foreground">{source.summary ?? source.source_url}</div>
                  </TableCell>
                  <TableCell><StatusBadge value={source.risk_score ?? source.risk ?? 0} /></TableCell>
                  <TableCell className="tabular-nums">{source.final_score ?? source.score ?? 0}</TableCell>
                  <TableCell className="text-muted-foreground">{source.suggested_treatment ?? source.treatment ?? "dubbing"}</TableCell>
                  <TableCell className="text-right">
                    <Button size="sm" variant="outline">
                      <PlusCircle className="size-4" />
                      Create job
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </section>
  );
}
