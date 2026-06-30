"use client";

import { useEffect, useState } from "react";
import { Line, LineChart, ResponsiveContainer, XAxis, YAxis, Tooltip } from "recharts";
import { CheckCircle2, RefreshCw } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import {
  checkSeriesNow,
  confirmSeriesEpisode,
  getLatestSeriesInsight,
  getSeries,
  listSeriesEpisodes,
  SeriesEpisode,
  SeriesInsight,
  SeriesTracker,
} from "@/lib/api";

const chartData = [
  { ep: "1", cn: 12000, vn: 2000 },
  { ep: "2", cn: 15000, vn: 4200 },
  { ep: "3", cn: 18000, vn: 6500 },
];

export default function SeriesDetailPage({ params }: { params: { id: string } }) {
  const [tracker, setTracker] = useState<SeriesTracker | null>(null);
  const [episodes, setEpisodes] = useState<SeriesEpisode[]>([]);
  const [insight, setInsight] = useState<SeriesInsight | null>(null);

  useEffect(() => {
    getSeries(params.id).then(setTracker);
    listSeriesEpisodes(params.id).then(setEpisodes);
    getLatestSeriesInsight(params.id).then(setInsight);
  }, [params.id]);

  const pending = episodes.filter((episode) => episode.needs_confirmation);

  return (
    <section>
      <PageHeader
        eyebrow="Series detail"
        title={tracker?.series_name ?? tracker?.name ?? "Series"}
        actions={
          <>
            <StatusBadge value={insight?.series_health ?? tracker?.series_health ?? tracker?.health ?? "unknown"} />
            <Button size="sm" variant="outline" onClick={async () => setInsight(await checkSeriesNow(params.id))}>
              <RefreshCw className="size-4" />
              Check now
            </Button>
          </>
        }
      />

      <Tabs defaultValue="episodes" className="space-y-5">
        <TabsList>
          <TabsTrigger value="episodes">Episodes</TabsTrigger>
          <TabsTrigger value="insights">Insights</TabsTrigger>
          <TabsTrigger value="settings">Settings</TabsTrigger>
        </TabsList>

        <TabsContent value="episodes">
          <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
            <Card>
              <CardHeader className="border-b"><CardTitle>CN / VN timeline</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {episodes.length === 0 ? (
                  <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">No episodes detected yet</div>
                ) : (
                  episodes.map((episode) => (
                    <div key={episode.id} className="grid gap-3 rounded-lg border p-3 md:grid-cols-[80px_1fr_120px] md:items-center">
                      <div className="font-medium tabular-nums">EP {episode.episode_number ?? "-"}</div>
                      <div>
                        <div className="font-medium">{episode.cn_title ?? episode.cn_url}</div>
                        <div className="mt-1 text-xs text-muted-foreground">{episode.cn_views ?? 0} CN views / {episode.vn_views ?? 0} VN views</div>
                      </div>
                      <StatusBadge value={episode.status ?? "detected"} />
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b"><CardTitle>Confirmations</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {pending.length === 0 ? <div className="text-sm text-muted-foreground">No pending episodes</div> : null}
                {pending.map((episode) => (
                  <div key={episode.id} className="rounded-lg border p-3">
                    <div className="font-medium">{episode.cn_title ?? `EP ${episode.episode_number ?? episode.id}`}</div>
                    <Button
                      className="mt-3"
                      size="sm"
                      onClick={async () => {
                        const confirmed = await confirmSeriesEpisode(params.id, episode.id);
                        if (confirmed) setEpisodes((current) => current.map((item) => item.id === episode.id ? confirmed : item));
                      }}
                    >
                      <CheckCircle2 className="size-4" />
                      Confirm
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="insights">
          <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
            <Card>
              <CardHeader className="border-b"><CardTitle>Views trend</CardTitle></CardHeader>
              <CardContent className="h-80">
                <ResponsiveContainer>
                  <LineChart data={chartData}>
                    <XAxis dataKey="ep" />
                    <YAxis />
                    <Tooltip />
                    <Line dataKey="cn" stroke="var(--chart-1)" strokeWidth={2} dot={false} />
                    <Line dataKey="vn" stroke="var(--chart-3)" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="border-b"><CardTitle>Recommendation</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <StatusBadge value={insight?.recommendation ?? "continue"} />
                <div className="text-sm leading-6 text-muted-foreground">{String(insight?.insights?.summary_vi ?? "Series has enough signal to keep tracking.")}</div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="settings">
          <Card>
            <CardHeader className="border-b"><CardTitle>Defaults</CardTitle></CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-3">
              <Input placeholder="check_interval_hours" />
              <Input placeholder="tts_voice" />
              <Input placeholder="platform_targets" />
              <Button className="md:w-fit">Save</Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </section>
  );
}
