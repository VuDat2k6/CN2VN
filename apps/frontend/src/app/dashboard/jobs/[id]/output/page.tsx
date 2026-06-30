"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, ExternalLink, FileCheck2, PlaySquare, Send, UploadCloud } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { WorkflowStep } from "@/components/workflow-step";
import {
  approveOutputVideo,
  getOutputVideo,
  publishOutputVideo,
  outputVideoStreamUrl,
  updateOutputMetadata,
  uploadOutputVideo,
  OutputVideo,
} from "@/lib/api";

const checklist = [
  "Preview checked in YouTube Studio",
  "Terms and copyright reviewed",
  "Editor accepts publishing responsibility",
];

export default function OutputPage({ params }: { params: { id: string } }) {
  const [checks, setChecks] = useState([false, false, false]);
  const [output, setOutput] = useState<OutputVideo | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [hashtags, setHashtags] = useState("");
  const [busy, setBusy] = useState(false);
  const [previewFailed, setPreviewFailed] = useState(false);
  const canPublish = useMemo(() => checks.every(Boolean), [checks]);
  const status = output?.upload_status ?? "pending";
  const studioUrl = output?.platform_url ?? output?.latest_publish_record?.platform_url;
  const previewUrl = outputVideoStreamUrl(output, params.id);
  const hasMetadata = Boolean(title.trim() || description.trim());

  useEffect(() => {
    setPreviewFailed(false);
    getOutputVideo(params.id).then((data) => {
      setOutput(data);
      setTitle(data?.title ?? "");
      setDescription(data?.description ?? "");
      setHashtags((data?.hashtags ?? []).join(", "));
    });
  }, [params.id]);

  async function saveMetadata() {
    setBusy(true);
    const saved = await updateOutputMetadata(params.id, {
      title,
      description,
      hashtags: hashtags.split(",").map((item) => item.trim()).filter(Boolean),
    });
    if (saved) setOutput(saved);
    setBusy(false);
  }

  return (
    <section>
      <PageHeader
        eyebrow="Publishing"
        title="Output review"
        actions={
          <>
            <Link className={buttonVariants({ variant: "outline", size: "sm" })} href={`/dashboard/jobs/${params.id}`}>
              <ArrowLeft className="size-4" />
              Job detail
            </Link>
            <StatusBadge value={status} />
          </>
        }
      />

      <div className="mb-5 rounded-lg border bg-card p-4 shadow-sm">
        <div className="grid gap-3 lg:grid-cols-[1fr_320px]">
          <div>
            <div className="text-sm font-semibold">Review path</div>
            <div className="mt-1 text-sm leading-6 text-muted-foreground">
              Watch the generated video, adjust the Vietnamese title and description, approve the package, then upload it privately before publishing.
            </div>
          </div>
          <div className="rounded-lg border bg-background p-3">
            <div className="text-xs font-medium uppercase text-muted-foreground">Current next action</div>
            <div className="mt-1 text-sm font-medium">
              {status === "published"
                ? "Published"
                : status === "uploaded_private"
                  ? "Complete publish checklist"
                  : status === "approved"
                    ? "Upload private"
                    : hasMetadata
                      ? "Approve output"
                      : "Check preview and metadata"}
            </div>
          </div>
        </div>
      </div>

      <div className="mb-5 grid gap-2 md:grid-cols-4">
        <WorkflowStep label="Metadata" complete={hasMetadata} active={status === "pending"} />
        <WorkflowStep label="Approved" complete={["approved", "uploaded_private", "published"].includes(status)} active={status === "pending"} />
        <WorkflowStep label="Private upload" complete={["uploaded_private", "published"].includes(status)} active={status === "approved"} />
        <WorkflowStep label="Public" complete={status === "published"} active={status === "uploaded_private"} />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_420px]">
        <div className="space-y-5">
          <Card>
            <CardHeader className="border-b">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Video preview</CardTitle>
                  <div className="mt-1 text-xs text-muted-foreground">This is the generated output file served from Python API.</div>
                </div>
                {previewUrl ? <CheckCircle2 className="size-4 text-emerald-600" /> : <PlaySquare className="size-4 text-muted-foreground" />}
              </div>
            </CardHeader>
            <CardContent>
              {previewUrl && !previewFailed ? (
                <video
                  className="aspect-video w-full rounded-lg border bg-black"
                  src={previewUrl}
                  controls
                  preload="metadata"
                  onError={() => setPreviewFailed(true)}
                />
              ) : (
                <div className="flex aspect-video w-full items-center justify-center rounded-lg border border-dashed bg-muted/40">
                  <div className="max-w-sm text-center">
                    <div className="text-sm font-medium">Preview not ready</div>
                    <div className="mt-1 text-xs leading-5 text-muted-foreground">
                      The video player appears here after the transform step creates the final output file.
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b">
              <CardTitle>Metadata</CardTitle>
              <div className="text-xs text-muted-foreground">These fields are the publishing package for the Vietnamese version.</div>
            </CardHeader>
            <CardContent className="grid gap-4">
              <div className="grid gap-2">
                <Label htmlFor="title">Title</Label>
                <Input id="title" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Office Workers EP.15" />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="description">Description</Label>
                <Textarea id="description" className="min-h-36" value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Vietnamese dubbed short drama" />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="hashtags">Hashtags</Label>
                <Input id="hashtags" value={hashtags} onChange={(event) => setHashtags(event.target.value)} placeholder="cn2vn, drama, shortvideo" />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" disabled={busy} onClick={saveMetadata}>
                  <FileCheck2 className="size-4" />
                  Save metadata
                </Button>
                <Button
                  disabled={busy || ["approved", "uploaded_private", "published"].includes(status)}
                  onClick={async () => {
                    setBusy(true);
                    const approved = await approveOutputVideo(params.id);
                    if (approved) setOutput((current) => ({ ...(current ?? { id: params.id }), ...approved }));
                    setBusy(false);
                  }}
                >
                  <FileCheck2 className="size-4" />
                  Approve
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b">
              <CardTitle>Output file</CardTitle>
              <div className="text-xs text-muted-foreground">Use this file path if you need to inspect or upload the MP4 outside the app.</div>
            </CardHeader>
            <CardContent>
              <div className="rounded-lg border bg-muted/40 p-3 font-mono text-xs text-muted-foreground">
                {output?.output_path ?? `storage/output/${params.id}/final.mp4`}
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader className="border-b"><CardTitle>What to do on this page</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {[
                { done: Boolean(previewUrl && !previewFailed), label: "Play the preview video" },
                { done: hasMetadata, label: "Confirm title and description" },
                { done: ["approved", "uploaded_private", "published"].includes(status), label: "Approve the final package" },
                { done: ["uploaded_private", "published"].includes(status), label: "Upload privately for final check" },
              ].map((item) => (
                <div className="flex items-center gap-3 rounded-lg border p-3" key={item.label}>
                  <CheckCircle2 className={item.done ? "size-4 text-emerald-600" : "size-4 text-muted-foreground"} />
                  <span className="text-sm">{item.label}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b"><CardTitle>YouTube</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <Button
                className="w-full justify-start"
                disabled={busy || status !== "approved"}
                onClick={async () => {
                  setBusy(true);
                  const uploaded = await uploadOutputVideo(params.id);
                  if (uploaded) setOutput((current) => ({ ...(current ?? { id: params.id }), ...uploaded, upload_status: "uploaded_private" }));
                  setBusy(false);
                }}
              >
                <UploadCloud className="size-4" />
                Upload private
              </Button>
              {studioUrl ? (
                <a className="flex h-9 items-center gap-2 rounded-lg border px-3 text-sm font-medium hover:bg-muted" href={studioUrl} target="_blank">
                  <ExternalLink className="size-4" />
                  Open YouTube Studio
                </a>
              ) : null}

              <div className="space-y-2">
                {checklist.map((label, index) => (
                  <div className="flex items-center gap-3 rounded-lg border p-3" key={label}>
                    <Checkbox id={`publish-${index}`} checked={checks[index]} onCheckedChange={(value) => setChecks((prev) => prev.map((item, i) => i === index ? Boolean(value) : item))} />
                    <Label htmlFor={`publish-${index}`} className="text-sm">{label}</Label>
                  </div>
                ))}
              </div>

              <Button
                className="w-full justify-start"
                disabled={busy || !canPublish || status !== "uploaded_private"}
                onClick={async () => {
                  setBusy(true);
                  const published = await publishOutputVideo(params.id);
                  if (published) setOutput((current) => ({ ...(current ?? { id: params.id }), ...published, upload_status: "published" }));
                  setBusy(false);
                }}
              >
                <Send className="size-4" />
                Publish
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </section>
  );
}
