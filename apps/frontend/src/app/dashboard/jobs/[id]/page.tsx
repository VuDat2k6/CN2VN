"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FileVideo, Languages, Mic2, Save, Wand2 } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { connectJobProgress, getJob, getTranscript, Job, patchTranscript, TranscriptSegment } from "@/lib/api";
import { RiskReport } from "@/components/risk-report";
import { PageHeader } from "@/components/page-header";
import { WorkflowStep } from "@/components/workflow-step";
import { StatusBadge } from "@/components/status-badge";

const steps = ["download", "asr", "translate", "tts_sync", "transform", "completed"];

export default function JobDetailPage({ params }: { params: { id: string } }) {
  const [job, setJob] = useState<Job | null>(null);
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  const [progress, setProgress] = useState(0);
  const currentStep = job?.current_step ?? job?.progress?.step ?? "download";
  const currentIndex = Math.max(0, steps.indexOf(currentStep));

  useEffect(() => {
    getJob(params.id).then((next) => {
      if (!next) return;
      setJob(next);
      setProgress(Math.max(next.progress_percent ?? 0, next.progress?.percent ?? 0));
    });
    getTranscript(params.id).then(setSegments);
    const socket = connectJobProgress(params.id, (payload) => setProgress(payload.percent));
    return () => {
      socket.disconnect();
    };
  }, [params.id]);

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
                <CardTitle>Transcript editor</CardTitle>
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Languages className="size-4" />
                  {segments.length} segments
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-16">#</TableHead>
                    <TableHead>Chinese</TableHead>
                    <TableHead>Vietnamese edit</TableHead>
                    <TableHead className="w-12" />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {segments.map((segment) => (
                    <TableRow key={segment.segment_index}>
                      <TableCell className="text-muted-foreground">{segment.segment_index}</TableCell>
                      <TableCell className="max-w-[360px] whitespace-normal leading-relaxed">{segment.text_zh}</TableCell>
                      <TableCell className="min-w-[360px]">
                        <Textarea
                          className="min-h-16 resize-y"
                          defaultValue={segment.text_vi}
                          onBlur={(event) => patchTranscript(params.id, segment.id ?? String(segment.segment_index), event.target.value)}
                        />
                      </TableCell>
                      <TableCell>
                        <Save className="size-4 text-muted-foreground" />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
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
