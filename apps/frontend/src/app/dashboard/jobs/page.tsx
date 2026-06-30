"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Ban,
  Captions,
  CheckCircle2,
  Clock3,
  Eye,
  FileVideo,
  Gauge,
  GitBranch,
  Layers3,
  Link2,
  Mic2,
  Music2,
  PlayCircle,
  RefreshCw,
  ScanText,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Volume2,
  XCircle,
} from "lucide-react";
import type { ComponentType, SVGProps } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Slider } from "@/components/ui/slider";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cancelJob, createJobFromUrl, Job, listJobs, TranscriptSource } from "@/lib/api";
import { StatusBadge } from "@/components/status-badge";
import { PageHeader } from "@/components/page-header";
import { MetricCard } from "@/components/metric-card";
import { cn } from "@/lib/utils";

type IconComponent = ComponentType<SVGProps<SVGSVGElement>>;

const transcriptSources: Array<{
  value: TranscriptSource;
  label: string;
  detail: string;
  badge: string;
  icon: IconComponent;
}> = [
  { value: "hybrid", label: "Hybrid", detail: "Pick the strongest transcript", badge: "Recommended", icon: GitBranch },
  { value: "asr", label: "ASR", detail: "Listen to the speech track", badge: "Fast", icon: Captions },
  { value: "ocr", label: "OCR", detail: "Read visible subtitles", badge: "Precise", icon: ScanText },
];

const workflowSteps = [
  { icon: Search, label: "Source", detail: "URL accepted" },
  { icon: PlayCircle, label: "Transcript", detail: "route selected" },
  { icon: FileVideo, label: "Review", detail: "output check" },
  { icon: ShieldCheck, label: "Publish", detail: "private first" },
];

function progressOf(job: Job) {
  return Math.max(job.progress_percent ?? 0, job.progress?.percent ?? 0);
}

function isDone(job: Job) {
  return ["completed", "success"].includes(job.status);
}

function volumeLabel(value: number) {
  return `${Math.round(value * 100)}%`;
}

function sliderValue(value: number | readonly number[], fallback: number) {
  return Array.isArray(value) ? value[0] ?? fallback : value;
}

function AudioControl({
  id,
  icon: Icon,
  label,
  value,
  min,
  max,
  step,
  onChange,
}: {
  id: string;
  icon: IconComponent;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="rounded-lg border bg-card p-3 shadow-sm">
      <div className="mb-3 flex items-center justify-between gap-3">
        <Label className="flex items-center gap-2 text-sm font-medium" htmlFor={id}>
          <span className="flex size-7 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Icon className="size-4" />
          </span>
          {label}
        </Label>
        <span className="hidden rounded-md border bg-background px-2 py-1 text-xs font-medium tabular-nums text-foreground sm:inline-flex">{volumeLabel(value)}</span>
      </div>
      <Slider
        id={id}
        min={min}
        max={max}
        step={step}
        value={[value]}
        aria-label={`${label} volume`}
        onValueChange={(next) => onChange(sliderValue(next, value))}
      />
    </div>
  );
}

export default function JobsPage() {
  const [items, setItems] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [inputUrl, setInputUrl] = useState("");
  const [creating, setCreating] = useState(false);
  const [createMessage, setCreateMessage] = useState<string | null>(null);
  const [transcriptSource, setTranscriptSource] = useState<TranscriptSource>("hybrid");
  const [aiVoiceVolume, setAiVoiceVolume] = useState(1);
  const [sourceAudioVolume, setSourceAudioVolume] = useState(0.08);
  const [bgmVolume, setBgmVolume] = useState(0.08);

  async function refreshJobs() {
    setLoading(true);
    const next = await listJobs();
    setItems(next);
    setLoading(false);
  }

  useEffect(() => {
    refreshJobs();
  }, []);

  async function submitUrl() {
    const value = inputUrl.trim();
    if (!value) {
      setCreateMessage("Paste a Bilibili video URL first.");
      return;
    }
    setCreating(true);
    setCreateMessage(null);
    const job = await createJobFromUrl(value, {
      original_volume: sourceAudioVolume,
      dubbed_volume: aiVoiceVolume,
      bgm_volume: bgmVolume,
      transcript_source: transcriptSource,
    });
    if (job) {
      setInputUrl("");
      setCreateMessage(`Created job ${job.id}. The worker will start at download.`);
      await refreshJobs();
    } else {
      setCreateMessage("Could not create the job. Check gateway/Python API logs.");
    }
    setCreating(false);
  }

  const stats = useMemo(() => {
    const running = items.filter((job) => ["queued", "started", "processing", "dubbing"].includes(job.status)).length;
    const completed = items.filter(isDone).length;
    const blocked = items.filter((job) => ["failed", "cancelled", "blocked"].includes(job.status)).length;
    const avg = items.length ? Math.round(items.reduce((sum, job) => sum + progressOf(job), 0) / items.length) : 0;
    return { running, completed, blocked, avg };
  }, [items]);

  return (
    <section className="min-w-0 overflow-hidden">
      <PageHeader
        eyebrow="Operations"
        title="Job queue"
        actions={
          <Button variant="outline" size="sm" onClick={refreshJobs}>
            <RefreshCw className="size-4" />
            Refresh
          </Button>
        }
      />

      <div className="mb-5 max-w-full overflow-hidden rounded-lg border bg-card shadow-sm">
        <div className="min-w-0 border-b bg-primary px-4 py-4 text-primary-foreground">
          <div className="flex min-w-0 flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="min-w-0">
              <div className="mb-2 inline-flex items-center gap-2 rounded-md bg-white/12 px-2.5 py-1 text-xs font-medium">
                <Sparkles className="size-3.5" />
                Dubbing operator console
              </div>
              <h2 className="text-xl font-semibold leading-tight">Create a clean CN2VN job</h2>
              <p className="mt-1 max-w-2xl break-words text-sm leading-6 text-primary-foreground/80">
                Choose transcript, tune audio, then send the source into review.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="rounded-lg border border-white/20 bg-white/10 px-3 py-2 text-xs">
                <div className="text-primary-foreground/70">Mode</div>
                <div className="font-semibold">{transcriptSource.toUpperCase()}</div>
              </div>
              {items[0] ? (
                <Link
                  className={cn(buttonVariants({ size: "sm" }), "border-white/20 bg-white/10 text-primary-foreground hover:bg-white/20")}
                  href={isDone(items[0]) ? `/dashboard/jobs/${items[0].id}/output` : `/dashboard/jobs/${items[0].id}`}
                >
                  {isDone(items[0]) ? <FileVideo className="size-4" /> : <Eye className="size-4" />}
                  {isDone(items[0]) ? "Review latest" : "Open active"}
                </Link>
              ) : null}
            </div>
          </div>
        </div>

        <div className="grid gap-0 xl:grid-cols-[minmax(0,1fr)_420px]">
          <div className="min-w-0 space-y-5 p-4 lg:p-5">
            <div className="rounded-lg border bg-background p-3 shadow-sm">
              <div className="mb-2 flex items-center justify-between gap-3">
                <Label htmlFor="job-source-url" className="flex items-center gap-2 text-sm font-semibold">
                  <Link2 className="size-4 text-primary" />
                  Source URL
                </Label>
                <span className="hidden rounded-md bg-muted px-2 py-1 text-xs text-muted-foreground sm:inline-flex">Bilibili video link</span>
              </div>
              <div className="grid gap-2 md:grid-cols-[1fr_150px]">
                <Input
                  id="job-source-url"
                  value={inputUrl}
                  onChange={(event) => setInputUrl(event.target.value)}
                  placeholder="https://www.bilibili.com/video/BV..."
                  aria-describedby="job-source-help"
                  className="h-10 bg-card px-3"
                  onKeyDown={(event) => {
                    if (event.key === "Enter") submitUrl();
                  }}
                />
                <Button disabled={creating} onClick={submitUrl} className="h-10">
                  <PlayCircle className="size-4" />
                  {creating ? "Creating" : "Start job"}
                </Button>
              </div>
              <p id="job-source-help" className="mt-2 text-xs leading-5 text-muted-foreground">
                Hybrid is best for hard-subbed videos.
              </p>
            </div>

            <fieldset>
              <div className="mb-3 flex items-center justify-between gap-3">
                <legend className="flex items-center gap-2 text-sm font-semibold">
                  <Layers3 className="size-4 text-primary" />
                  Transcript source
                </legend>
                <span className="hidden rounded-md border bg-background px-2 py-1 text-xs text-muted-foreground sm:inline-flex">ASR / OCR / confidence pick</span>
              </div>
              <div className="grid gap-3 md:grid-cols-3" role="radiogroup" aria-label="Transcript source">
                {transcriptSources.map((source) => {
                  const Icon = source.icon;
                  const selected = transcriptSource === source.value;
                  return (
                    <Label
                      key={source.value}
                      className={cn(
                        "relative flex min-h-28 cursor-pointer flex-col justify-between gap-3 rounded-lg border bg-background p-3 shadow-sm transition-all hover:-translate-y-0.5 hover:border-primary/50 hover:shadow-md",
                        "focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50",
                        selected && "border-primary bg-primary/5 shadow-md ring-1 ring-primary/20"
                      )}
                    >
                      <input
                        type="radio"
                        name="transcript-source"
                        value={source.value}
                        checked={selected}
                        onChange={() => setTranscriptSource(source.value)}
                        className="sr-only"
                      />
                      <span className="flex items-start justify-between gap-3">
                        <span className={cn("flex size-9 items-center justify-center rounded-lg bg-muted text-muted-foreground", selected && "bg-primary text-primary-foreground")}>
                          <Icon className="size-4" aria-hidden="true" />
                        </span>
                        <span className={cn("rounded-md border px-2 py-1 text-[0.7rem] font-medium text-muted-foreground", selected && "border-primary/30 bg-primary/10 text-primary")}>
                          {source.badge}
                        </span>
                      </span>
                      <span>
                        <span className="block text-base font-semibold">{source.label}</span>
                        <span className="mt-1 block text-xs leading-5 text-muted-foreground">{source.detail}</span>
                      </span>
                    </Label>
                  );
                })}
              </div>
            </fieldset>

            {createMessage ? (
              <div className="flex items-start gap-3 rounded-lg border bg-background px-3 py-3 text-sm text-muted-foreground" role="status" aria-live="polite">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" />
                <span>{createMessage}</span>
              </div>
            ) : null}
          </div>

          <aside className="border-t bg-muted/25 p-4 lg:p-5 xl:border-l xl:border-t-0">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <SlidersHorizontal className="size-4 text-primary" />
                  Audio mixer
                </div>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">Saved per job before Celery starts.</p>
              </div>
              <div className="hidden rounded-lg border bg-card px-3 py-2 text-right text-xs shadow-sm sm:block">
                <div className="text-muted-foreground">AI</div>
                <div className="font-semibold tabular-nums">{volumeLabel(aiVoiceVolume)}</div>
              </div>
            </div>
            <div className="space-y-3">
              <AudioControl id="ai-voice-volume" icon={Mic2} label="AI voice" value={aiVoiceVolume} min={0} max={2} step={0.05} onChange={setAiVoiceVolume} />
              <AudioControl
                id="source-audio-volume"
                icon={Volume2}
                label="Source audio"
                value={sourceAudioVolume}
                min={0}
                max={1.5}
                step={0.05}
                onChange={setSourceAudioVolume}
              />
              <AudioControl id="bgm-volume" icon={Music2} label="BGM" value={bgmVolume} min={0} max={1} step={0.01} onChange={setBgmVolume} />
            </div>
            <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-900">
              Vocal separation keeps the background bed when available; fallback ducking lowers the whole source track.
            </div>
          </aside>
        </div>

        <div className="grid border-t bg-background text-xs text-muted-foreground md:grid-cols-4">
          {workflowSteps.map((item, index) => {
            const Icon = item.icon;
            const detail = item.label === "Transcript" ? `${transcriptSource.toUpperCase()} ${item.detail}` : item.detail;
            return (
              <div className="flex min-h-16 items-center gap-3 border-t px-4 py-3 first:border-t-0 md:border-l md:border-t-0 md:first:border-l-0" key={item.label}>
                <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                  <Icon className="size-4" />
                </span>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 font-medium text-foreground">
                    <span className="text-muted-foreground">{index + 1}</span>
                    {item.label}
                  </div>
                  <div className="truncate">{detail}</div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="mb-5 grid gap-3 md:grid-cols-4">
        <MetricCard label="Running" value={stats.running} detail="queued or processing" icon={<PlayCircle className="size-4" />} tone="green" />
        <MetricCard label="Complete" value={stats.completed} detail="ready for review" icon={<CheckCircle2 className="size-4" />} tone="green" />
        <MetricCard label="Blocked" value={stats.blocked} detail="failed or cancelled" icon={<XCircle className="size-4" />} tone="red" />
        <MetricCard label="Average progress" value={`${stats.avg}%`} detail={`${items.length} total jobs`} icon={<Clock3 className="size-4" />} tone="amber" />
      </div>

      <Card>
        <CardContent className="min-w-0 overflow-x-auto p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Job</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Step</TableHead>
                <TableHead className="w-[320px]">Progress</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {!loading && items.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5}>
                    <div className="flex min-h-32 flex-col items-center justify-center gap-2 text-center">
                      <div className="text-sm font-medium">No jobs returned from the API</div>
                      <div className="max-w-md text-xs leading-5 text-muted-foreground">
                        The frontend is connected, but the gateway did not return any jobs. Refresh after seeding or creating a video job.
                      </div>
                    </div>
                  </TableCell>
                </TableRow>
              ) : null}
              {items.map((job) => (
                <TableRow key={job.id}>
                  <TableCell>
                    <Link className="font-medium text-foreground hover:text-primary" href={`/dashboard/jobs/${job.id}`}>
                      {job.title ?? job.input_url ?? job.id}
                    </Link>
                    <div className="mt-1 text-xs text-muted-foreground">{job.id}</div>
                  </TableCell>
                  <TableCell><StatusBadge value={job.status} /></TableCell>
                  <TableCell className="text-muted-foreground">
                    <div>{job.current_step ?? job.progress?.step ?? "queued"}</div>
                    {job.error_message ? <div className="mt-1 max-w-[320px] truncate text-xs text-rose-700">{job.error_message}</div> : null}
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-3">
                      <Progress value={progressOf(job)} />
                      <span className="w-10 text-right text-xs tabular-nums text-muted-foreground">{progressOf(job)}%</span>
                    </div>
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-2">
                      <Link
                        className={cn(buttonVariants({ variant: isDone(job) ? "default" : "outline", size: "sm" }))}
                        href={isDone(job) ? `/dashboard/jobs/${job.id}/output` : `/dashboard/jobs/${job.id}`}
                      >
                        {isDone(job) ? <FileVideo className="size-4" /> : <Eye className="size-4" />}
                        {isDone(job) ? "Review output" : "Open"}
                      </Link>
                      {!isDone(job) ? (
                        <Button variant="outline" size="sm" onClick={() => cancelJob(job.id).then(refreshJobs)}>
                          <Ban className="size-4" />
                          Cancel
                        </Button>
                      ) : null}
                    </div>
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
