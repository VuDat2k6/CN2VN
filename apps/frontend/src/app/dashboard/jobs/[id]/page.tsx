"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Columns2, FileVideo, Languages, Mic2, RefreshCw, Save, SkipForward, Wand2 } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Textarea } from "@/components/ui/textarea";
import { connectJobProgress, getJob, getTranscript, Job, patchTranscript, TranscriptSegment } from "@/lib/api";
import { RiskReport } from "@/components/risk-report";
import { PageHeader } from "@/components/page-header";
import { WorkflowStep } from "@/components/workflow-step";
import { StatusBadge } from "@/components/status-badge";

const steps = ["download", "asr", "translate", "tts_sync", "transform", "completed"];

function toNumber(value: number | string | undefined): number | null {
  if (value === undefined || value === null) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatTime(value: number | string | undefined) {
  const seconds = toNumber(value);
  if (seconds === null) return "--:--.---";
  const minutes = Math.floor(seconds / 60);
  const wholeSeconds = Math.floor(seconds % 60);
  const millis = Math.round((seconds - Math.floor(seconds)) * 1000);
  return `${String(minutes).padStart(2, "0")}:${String(wholeSeconds).padStart(2, "0")}.${String(millis).padStart(3, "0")}`;
}

function transcriptMarkdown(segments: TranscriptSegment[], field: "text_zh" | "text_vi") {
  return segments
    .map((segment) => {
      const text = field === "text_zh" ? segment.text_zh ?? "" : segment.text_vi ?? "";
      const reviewComment =
        field === "text_vi" && segment.needs_review
          ? `<!-- REVIEW: ${(segment.review_reasons ?? ["needs_human_review"]).join(", ")} -->`
          : null;
      return [`### ${segment.segment_index} [${formatTime(segment.start_time)} - ${formatTime(segment.end_time)}]`, reviewComment, text.trim()]
        .filter(Boolean)
        .join("\n");
    })
    .join("\n\n");
}

function parseVietnameseMarkdown(markdown: string) {
  const blocks = new Map<number, string>();
  let currentIndex: number | null = null;
  let currentLines: string[] = [];

  const flush = () => {
    if (currentIndex === null) return;
    blocks.set(currentIndex, currentLines.join("\n").trim());
  };

  for (const line of markdown.split(/\r?\n/)) {
    const heading = line.match(/^###\s+(\d+)/);
    if (heading) {
      flush();
      currentIndex = Number(heading[1]);
      currentLines = [];
      continue;
    }
    if (currentIndex !== null && !line.trim().match(/^<!--.*-->$/)) currentLines.push(line);
  }
  flush();
  return blocks;
}

export default function JobDetailPage({ params }: { params: { id: string } }) {
  const [job, setJob] = useState<Job | null>(null);
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  const [vietnameseMarkdown, setVietnameseMarkdown] = useState("");
  const [progress, setProgress] = useState(0);
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const currentStep = job?.current_step ?? job?.progress?.step ?? "download";
  const currentIndex = Math.max(0, steps.indexOf(currentStep));
  const originalMarkdown = useMemo(() => transcriptMarkdown(segments, "text_zh"), [segments]);
  const reviewSegments = useMemo(() => segments.filter((segment) => segment.needs_review), [segments]);
  const reviewIndexes = useMemo(() => reviewSegments.map((segment) => segment.segment_index).join(", "), [reviewSegments]);

  useEffect(() => {
    getJob(params.id).then((next) => {
      if (!next) return;
      setJob(next);
      setProgress(Math.max(next.progress_percent ?? 0, next.progress?.percent ?? 0));
    });
    getTranscript(params.id).then((nextSegments) => {
      setSegments(nextSegments);
      setVietnameseMarkdown(transcriptMarkdown(nextSegments, "text_vi"));
    });
    const socket = connectJobProgress(params.id, (payload) => setProgress(payload.percent));
    return () => {
      socket.disconnect();
    };
  }, [params.id]);

  async function refreshTranscript() {
    const nextSegments = await getTranscript(params.id);
    setSegments(nextSegments);
    setVietnameseMarkdown(transcriptMarkdown(nextSegments, "text_vi"));
  }

  async function saveVietnameseMarkdown() {
    setSaving(true);
    setSaveMessage(null);
    const parsed = parseVietnameseMarkdown(vietnameseMarkdown);
    const updates = segments.filter((segment) => {
      if (!segment.id) return false;
      const nextText = parsed.get(segment.segment_index);
      return nextText !== undefined && nextText !== (segment.text_vi ?? "");
    });
    await Promise.all(
      updates.map((segment) => patchTranscript(params.id, segment.id as string, parsed.get(segment.segment_index) ?? ""))
    );
    await refreshTranscript();
    setSaveMessage(updates.length ? `Saved ${updates.length} edited lines.` : "No changes to save.");
    setSaving(false);
  }

  function skipManualReview() {
    setSaveMessage("No manual edits applied. The current translation can continue to the next step.");
  }

  if (!job) {
    return <div className="rounded-lg border bg-card p-6 text-sm text-muted-foreground">Job not found or API unavailable.</div>;
  }

  return (
    <section>
      <PageHeader
        eyebrow="Job detail"
        title={job.title ?? job.input_url ?? job.id}
        actions={
          <>
            <Button variant="outline" size="sm">
              <Mic2 className="size-4" />
              Re-TTS
            </Button>
            <Link className={buttonVariants({ variant: "default", size: "sm" })} href={`/dashboard/jobs/${job.id}/output`}>
              <FileVideo className="size-4" />
              Output
            </Link>
          </>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[1fr_360px]">
        <div className="space-y-5">
          <Card>
            <CardHeader className="border-b">
              <div className="flex items-center justify-between">
                <CardTitle>Pipeline</CardTitle>
                <StatusBadge value={job.status} />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center gap-3">
                <Progress value={progress} />
                <span className="w-12 text-right text-sm font-medium tabular-nums">{progress}%</span>
              </div>
              <div className="grid gap-2 md:grid-cols-3 xl:grid-cols-6">
                {steps.map((step, index) => (
                  <WorkflowStep key={step} label={step} active={step === currentStep} complete={index < currentIndex || progress >= 100} />
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Transcript review</CardTitle>
                  <div className="mt-1 flex items-center gap-2 text-xs text-muted-foreground">
                    <Columns2 className="size-4" />
                    {segments.length} markdown blocks
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button variant="outline" size="sm" onClick={refreshTranscript}>
                    <RefreshCw className="size-4" />
                    Refresh
                  </Button>
                  <Button size="sm" disabled={saving || !segments.length} onClick={saveVietnameseMarkdown}>
                    <Save className="size-4" />
                    {saving ? "Saving" : "Save edits"}
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <div
                className={`flex flex-col gap-2 rounded-lg border px-3 py-2 text-sm md:flex-row md:items-center md:justify-between ${
                  reviewSegments.length
                    ? "border-amber-300 bg-amber-50 text-amber-950"
                    : "border-emerald-200 bg-emerald-50 text-emerald-950"
                }`}
              >
                <div className="flex min-w-0 items-start gap-2">
                  {reviewSegments.length ? <AlertTriangle className="mt-0.5 size-4 shrink-0" /> : <CheckCircle2 className="mt-0.5 size-4 shrink-0" />}
                  <div className="min-w-0">
                    <div className="font-medium">
                      {reviewSegments.length ? `${reviewSegments.length} lines need human resolve` : "No translation review flags"}
                    </div>
                    {reviewSegments.length ? (
                      <div className="truncate text-xs opacity-80">Indexes: {reviewIndexes}</div>
                    ) : (
                      <div className="text-xs opacity-80">You can skip manual edits and continue with the generated transcript.</div>
                    )}
                  </div>
                </div>
                <Button variant="outline" size="sm" onClick={skipManualReview}>
                  <SkipForward className="size-4" />
                  Skip edits
                </Button>
              </div>
              <div className="grid gap-4 xl:grid-cols-2">
                <div className="min-w-0">
                  <div className="mb-2 flex items-center gap-2 text-sm font-medium">
                    <Languages className="size-4 text-muted-foreground" />
                    Original
                  </div>
                  <Textarea
                    className="min-h-[520px] resize-y whitespace-pre-wrap font-mono text-xs leading-5"
                    value={originalMarkdown}
                    readOnly
                  />
                </div>
                <div className="min-w-0">
                  <div className="mb-2 flex items-center gap-2 text-sm font-medium">
                    <Wand2 className="size-4 text-muted-foreground" />
                    Vietnamese
                  </div>
                  <Textarea
                    className="min-h-[520px] resize-y whitespace-pre-wrap font-mono text-xs leading-5"
                    value={vietnameseMarkdown}
                    onChange={(event) => setVietnameseMarkdown(event.target.value)}
                  />
                </div>
              </div>
              {saveMessage ? <div className="text-xs text-muted-foreground">{saveMessage}</div> : null}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-5">
          <RiskReport score={job.risk ?? 0} />
          <Card>
            <CardHeader className="border-b"><CardTitle>Next action</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Button className="w-full justify-start">
                <Wand2 className="size-4" />
                Prepare review
              </Button>
              <Link className={buttonVariants({ variant: "outline", className: "w-full justify-start" })} href={`/dashboard/jobs/${job.id}/output`}>
                <FileVideo className="size-4" />
                Open output
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </section>
  );
}
