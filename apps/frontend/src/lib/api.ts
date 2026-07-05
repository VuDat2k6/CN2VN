import { io, Socket } from "socket.io-client";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:3000/api/v1";
const WS_BASE = process.env.NEXT_PUBLIC_WS_BASE_URL ?? "http://localhost:3000/ws/jobs";
const PYTHON_API_BASE = process.env.NEXT_PUBLIC_PYTHON_API_BASE_URL ?? "http://localhost:8000";
const DEV_LOGIN = { email: "admin@example.com", password: "password" };

export type Job = {
  id: string;
  title?: string;
  input_url?: string;
  transcript_source?: TranscriptSource;
  status: string;
  current_step?: string;
  progress_percent?: number;
  progress?: { step: string; percent: number };
  original_volume?: number;
  dubbed_volume?: number;
  bgm_volume?: number;
  risk?: number;
  error_code?: string | null;
  error_message?: string | null;
};

export type TranscriptSource = "asr" | "ocr" | "hybrid";

export type TranscriptSegment = {
  id?: string;
  segment_index: number;
  start_time?: number | string;
  end_time?: number | string;
  text_zh: string;
  text_vi?: string | null;
  is_edited?: boolean;
  needs_review?: boolean;
  review_reasons?: string[];
};

export type Source = {
  id?: string;
  title?: string;
  topic?: string;
  source_url?: string;
  risk?: number;
  risk_score?: number;
  score?: number;
  final_score?: number;
  suggested_treatment?: string;
  treatment?: string;
  summary?: string;
  status?: string;
};

export type SeriesTracker = {
  id: string;
  series_name?: string;
  name?: string;
  series_health?: string;
  health?: string;
  total_episodes_cn?: number;
  total_episodes_vn?: number;
  cn?: number;
  vn?: number;
  next_check_at?: string;
  pending?: number;
  status?: string;
};

export type SeriesEpisode = {
  id: string;
  episode_number?: number;
  cn_title?: string;
  cn_url?: string;
  status?: string;
  needs_confirmation?: boolean;
  cn_views?: number;
  vn_views?: number;
};

export type SeriesInsight = {
  series_score?: number;
  series_health?: string;
  vn_trend?: string;
  recommendation?: string;
  insights?: Record<string, unknown>;
};

export type OutputVideo = {
  id: string;
  upload_status?: string;
  title?: string;
  description?: string;
  hashtags?: string[];
  output_path?: string;
  platform_url?: string;
  platform_video_id?: string;
  preview_ready?: boolean;
  preview_url?: string | null;
  latest_publish_record?: {
    platform_url?: string;
    platform_video_id?: string;
    privacy_status?: string;
  };
};

export type SetupStatusItem = {
  key: string;
  label: string;
  status: "ok" | "warning" | "error";
  detail: string;
  required: boolean;
};

export type SetupStatus = {
  ok: boolean;
  checked_at: string;
  items: SetupStatusItem[];
  required_missing: string[];
};

function canUseLocalStorage() {
  return typeof window !== "undefined";
}

function canUseLocalDevLogin() {
  if (!canUseLocalStorage()) return false;
  if (process.env.NEXT_PUBLIC_DISABLE_DEV_LOGIN === "true") return false;
  const hostname = window.location.hostname;
  return hostname === "localhost" || hostname === "127.0.0.1" || hostname === "::1";
}

async function signInForLocalDev(): Promise<string | null> {
  if (!canUseLocalDevLogin()) return null;
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(DEV_LOGIN),
  });
  if (!response.ok) return null;
  const envelope = await response.json();
  const token = envelope?.data?.access_token;
  if (typeof token !== "string") return null;
  window.localStorage.setItem("cn2vn_token", token);
  return token;
}

async function request<T>(path: string, init?: RequestInit, retried = false): Promise<T> {
  const token = typeof window !== "undefined" ? window.localStorage.getItem("cn2vn_token") : null;
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  });
  if (response.status === 401 && !retried) {
    const devToken = await signInForLocalDev();
    if (devToken) return request<T>(path, init, true);
  }
  if (!response.ok) {
    throw new Error(`API ${response.status}`);
  }
  const envelope = await response.json();
  return envelope.data as T;
}

export async function listJobs(): Promise<Job[]> {
  return request<Job[]>("/jobs").catch(() => []);
}

export async function getJob(id: string): Promise<Job | null> {
  return request<Job>(`/jobs/${id}`).catch(() => null);
}

export async function cancelJob(id: string): Promise<void> {
  try {
    await request(`/jobs/${id}`, { method: "DELETE" });
  } catch {
    return;
  }
}

export type AudioMixSettings = {
  original_volume: number;
  dubbed_volume: number;
  bgm_volume: number;
  transcript_source?: TranscriptSource;
};

export async function createJobFromUrl(inputUrl: string, audioMix?: AudioMixSettings): Promise<Job | null> {
  return request<Job>("/jobs", {
    method: "POST",
    body: JSON.stringify({
      input_url: inputUrl,
      mode: "dubbing",
      ...(audioMix ?? {}),
      risk_score: 0,
      platform_targets: ["youtube", "tiktok"],
    }),
  }).catch(() => null);
}

export async function getTranscript(id: string): Promise<TranscriptSegment[]> {
  return request<TranscriptSegment[]>(`/jobs/${id}/transcript`).catch(() => []);
}

export async function patchTranscript(jobId: string, segmentId: string, textVi: string): Promise<void> {
  try {
    await request(`/jobs/${jobId}/transcript/${segmentId}`, {
      method: "PATCH",
      body: JSON.stringify({ text_vi: textVi }),
    });
  } catch {
    return;
  }
}

export async function listSources(): Promise<Source[]> {
  return request<Source[]>("/sources").catch(() => []);
}

export async function searchSources(payload: { niche: string; content_type: string; max_risk: number }) {
  return request<Source[]>("/sources/search", {
    method: "POST",
    body: JSON.stringify({ ...payload, platform: "bilibili", exclude_music: true }),
  }).catch(() => []);
}

export async function approveSource(id: string) {
  try {
    return await request(`/sources/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ acknowledged: true, reason: "Reviewed source and confirmed it is acceptable for localization." }),
    });
  } catch {
    return null;
  }
}

export async function createJobFromSource(source: Source, riskAcknowledged = false, riskReason = "") {
  return request("/jobs", {
    method: "POST",
    body: JSON.stringify({
      source_id: source.id,
      input_url: source.source_url,
      mode: "dubbing",
      tts_voice: "vi-VN-HoaiMyNeural",
      transcript_source: "hybrid",
      original_volume: 0.08,
      dubbed_volume: 1.0,
      bgm_volume: 0.08,
      risk_score: source.risk_score ?? source.risk ?? 0,
      risk_acknowledged: riskAcknowledged,
      risk_reason: riskReason,
    }),
  }).catch(() => null);
}

export async function listSeries(): Promise<SeriesTracker[]> {
  return request<SeriesTracker[]>("/series").catch(() => []);
}

export async function getSeries(id: string): Promise<SeriesTracker | null> {
  return request<SeriesTracker>(`/series/${id}`).catch(() => null);
}

export async function updateSeriesStatus(id: string, status: "active" | "paused") {
  return request(`/series/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }).catch(() => null);
}

export async function checkSeriesNow(id: string): Promise<SeriesInsight | null> {
  return request<SeriesInsight>(`/series/${id}/check-now`, { method: "POST" }).catch(() => null);
}

export async function listSeriesEpisodes(id: string): Promise<SeriesEpisode[]> {
  return request<SeriesEpisode[]>(`/series/${id}/episodes`).catch(() => []);
}

export async function confirmSeriesEpisode(seriesId: string, episodeId: string): Promise<SeriesEpisode | null> {
  return request<SeriesEpisode>(`/series/${seriesId}/episodes/${episodeId}/confirm`, { method: "POST" }).catch(() => null);
}

export async function getLatestSeriesInsight(id: string): Promise<SeriesInsight | null> {
  return request<SeriesInsight>(`/series/${id}/insights/latest`).catch(() => null);
}

export async function getOutputVideo(id: string): Promise<OutputVideo | null> {
  return request<OutputVideo>(`/output-videos/${id}`).catch(() => null);
}

export function outputVideoStreamUrl(output: OutputVideo | null, id: string): string | null {
  if (!output?.preview_ready || !output.preview_url) return null;
  return output.preview_url.startsWith("http") ? output.preview_url : `${PYTHON_API_BASE}${output.preview_url}`;
}

export async function updateOutputMetadata(id: string, metadata: { title?: string; description?: string; hashtags?: string[] }) {
  return request<OutputVideo>(`/output-videos/${id}/metadata`, {
    method: "PATCH",
    body: JSON.stringify(metadata),
  }).catch(() => null);
}

export async function approveOutputVideo(id: string) {
  return request<OutputVideo>(`/output-videos/${id}/approve`, { method: "POST" }).catch(() => null);
}

export async function uploadOutputVideo(id: string) {
  return request<OutputVideo>(`/output-videos/${id}/upload`, {
    method: "POST",
    body: JSON.stringify({ platform: "youtube", privacy: "private" }),
  }).catch(() => null);
}

export async function publishOutputVideo(id: string) {
  return request<OutputVideo>(`/output-videos/${id}/publish`, {
    method: "POST",
    body: JSON.stringify({ platform: "youtube", confirm_reviewed: true }),
  }).catch(() => null);
}

export async function getSetupStatus(): Promise<SetupStatus | null> {
  try {
    const response = await fetch("/api/setup/status", { cache: "no-store" });
    if (!response.ok) return null;
    const envelope = await response.json();
    return envelope.data as SetupStatus;
  } catch {
    return null;
  }
}

export function connectJobProgress(jobId: string, onProgress: (payload: { step: string; percent: number }) => void): Socket {
  const socket = io(WS_BASE, { transports: ["websocket"] });
  socket.on("connect", () => socket.emit("join", jobId));
  socket.on("progress", onProgress);
  return socket;
}
