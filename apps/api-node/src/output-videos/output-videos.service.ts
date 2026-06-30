import { BadRequestException, Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';

@Injectable()
export class OutputVideosService {
  private readonly uploadStatus = new Map<string, string>();
  private readonly metadata = new Map<string, Record<string, unknown>>();
  private readonly auditLogs: Array<Record<string, unknown>> = [];
  private readonly pythonBaseUrl: string;

  constructor(config?: ConfigService) {
    this.pythonBaseUrl =
      config?.get<string>('PYTHON_API_URL') ??
      process.env.PYTHON_API_URL ??
      'http://localhost:8000';
  }

  get(id: string) {
    return {
      id,
      upload_status: this.uploadStatus.get(id) ?? 'pending',
      preview_ready: true,
      preview_url: `${this.pythonBaseUrl}/output-videos/${id}/stream`,
      ...(this.metadata.get(id) ?? {}),
    };
  }

  updateMetadata(id: string, metadata: Record<string, unknown>) {
    const next = {
      ...(this.metadata.get(id) ?? {}),
      ...metadata,
      metadata_edited: true,
    };
    this.metadata.set(id, next);
    return { id, ...next };
  }

  approve(id: string) {
    this.uploadStatus.set(id, 'approved');
    return { id, upload_status: 'approved' };
  }

  upload(id: string, dto: { platform?: string; privacy?: string } = {}) {
    if (this.uploadStatus.get(id) !== 'approved') {
      throw new BadRequestException('output_approval_required');
    }
    if ((dto.platform ?? 'youtube') === 'tiktok') {
      return {
        id,
        type: 'manual_required',
        file_path: `storage/output/${id}/final.mp4`,
        instructions: 'Upload this file manually via TikTok Studio.',
      };
    }
    if ((dto.privacy ?? 'private') !== 'private') {
      throw new BadRequestException('youtube_upload_must_start_private');
    }
    this.uploadStatus.set(id, 'uploaded_private');
    return {
      id,
      upload_status: 'uploaded_private',
      platform_video_id: `yt_${id}`,
      platform_url: `https://studio.youtube.com/video/yt_${id}`,
      privacy_status: 'private',
    };
  }

  publishVideo(
    id: string,
    dto: { confirm_reviewed?: boolean; platform?: string },
    userId = 'system',
  ) {
    if (!dto.confirm_reviewed) {
      throw new BadRequestException('confirm_reviewed_required');
    }
    if (this.uploadStatus.get(id) !== 'uploaded_private') {
      throw new BadRequestException('upload_private_required');
    }
    this.uploadStatus.set(id, 'public');
    const record = {
      action: 'video_published',
      user_id: userId,
      platform_video_id: `yt_${id}`,
      platform: dto.platform ?? 'youtube',
      timestamp: new Date().toISOString(),
    };
    this.auditLogs.push(record);
    return {
      id,
      platform: dto.platform ?? 'youtube',
      privacy_status: 'public',
      audit: record,
    };
  }
}
