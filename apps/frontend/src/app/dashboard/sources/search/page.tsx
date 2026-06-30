"use client";

import { useState } from "react";
import { CheckCircle2, PlayCircle, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { StatusBadge } from "@/components/status-badge";
import { PageHeader } from "@/components/page-header";
import { approveSource, createJobFromSource, searchSources, Source } from "@/lib/api";

export default function SourceSearchPage() {
  const [niche, setNiche] = useState("drama van phong");
  const [contentType, setContentType] = useState("story_series");
  const [maxRisk, setMaxRisk] = useState(5);
  const [sources, setSources] = useState<Source[]>([]);
  const [busy, setBusy] = useState(false);

  async function runSearch() {
    setBusy(true);
    setSources(await searchSources({ niche, content_type: contentType, max_risk: maxRisk }));
    setBusy(false);
  }

  return (
    <section>
      <PageHeader eyebrow="Source review" title="Review source candidates" actions={<StatusBadge value={`max risk ${maxRisk}`} />} />

      <Card className="mb-5">
        <CardContent className="grid gap-4 md:grid-cols-[1.4fr_1fr_1fr_auto]">
          <div className="grid gap-2">
            <Label>Niche</Label>
            <Input value={niche} onChange={(event) => setNiche(event.target.value)} placeholder="office drama" />
          </div>
          <div className="grid gap-2">
            <Label>Type</Label>
            <Select value={contentType} onValueChange={(value) => setContentType(value ?? "story_series")}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="story_series">Story series</SelectItem>
                <SelectItem value="drama">Drama</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label>Max risk: {maxRisk}</Label>
            <Slider value={[maxRisk]} max={10} onValueChange={(value) => setMaxRisk(Array.isArray(value) ? value[0] ?? 5 : value)} />
          </div>
          <Button className="self-end" disabled={busy} onClick={runSearch}>
            <Search className="size-4" />
            Search
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        {!busy && sources.length === 0 ? (
          <Card className="xl:col-span-2">
            <CardContent>
              <div className="flex min-h-32 flex-col items-center justify-center gap-2 text-center">
                <div className="text-sm font-medium">No real Bilibili candidates returned</div>
                <div className="max-w-md text-xs leading-5 text-muted-foreground">
                  No real Bilibili discovery backend is configured. Paste a real Bilibili video URL on the Jobs page to create a downloadable job.
                </div>
              </div>
            </CardContent>
          </Card>
        ) : null}
        {sources.map((source) => (
          <Card key={source.id}>
            <CardHeader className="border-b">
              <div className="flex items-start justify-between gap-3">
                <CardTitle className="text-base">{source.title}</CardTitle>
                <StatusBadge value={source.risk_score ?? source.risk ?? 0} />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-3 gap-3 text-sm">
                <div className="rounded-lg border p-3">
                  <div className="text-xs text-muted-foreground">Fit</div>
                  <div className="mt-1 text-xl font-semibold tabular-nums">{source.final_score ?? source.score}</div>
                </div>
                <div className="rounded-lg border p-3">
                  <div className="text-xs text-muted-foreground">Treatment</div>
                  <div className="mt-1 font-medium">{source.suggested_treatment ?? source.treatment}</div>
                </div>
                <div className="rounded-lg border p-3">
                  <div className="text-xs text-muted-foreground">Platform</div>
                  <div className="mt-1 font-medium">Bilibili</div>
                </div>
              </div>
              <p className="text-sm leading-6 text-muted-foreground">{source.summary ?? source.source_url}</p>
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => source.id && approveSource(source.id)}>
                  <CheckCircle2 className="size-4" />
                  Track series
                </Button>
                <Button variant="outline" onClick={() => createJobFromSource(source)}>
                  <PlayCircle className="size-4" />
                  Create job
                </Button>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </section>
  );
}
