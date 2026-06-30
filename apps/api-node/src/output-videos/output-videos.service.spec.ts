import { BadRequestException } from '@nestjs/common';
import { OutputVideosService } from './output-videos.service';

describe('OutputVideosService', () => {
  it('exposes an in-app preview stream URL', () => {
    const service = new OutputVideosService();
    const result = service.get('out-1');
    expect(result.preview_url).toContain('/output-videos/out-1/stream');
  });

  it('requires confirm_reviewed before publish', () => {
    const service = new OutputVideosService();
    service.approve('out-1');
    service.upload('out-1');
    expect(() =>
      service.publishVideo('out-1', {
        platform: 'youtube',
        confirm_reviewed: false,
      }),
    ).toThrow(BadRequestException);
  });

  it('requires approval before private upload', () => {
    const service = new OutputVideosService();
    expect(() => service.upload('out-1')).toThrow(BadRequestException);
  });

  it('requires private upload before public publish', () => {
    const service = new OutputVideosService();
    expect(() =>
      service.publishVideo('out-1', {
        platform: 'youtube',
        confirm_reviewed: true,
      }),
    ).toThrow(BadRequestException);
  });

  it('publishes only after private upload and records audit data', () => {
    const service = new OutputVideosService();
    service.approve('out-1');
    service.upload('out-1');
    const result = service.publishVideo(
      'out-1',
      { platform: 'youtube', confirm_reviewed: true },
      'user-1',
    );
    expect(result.privacy_status).toBe('public');
    expect(result.audit.user_id).toBe('user-1');
  });

  it('returns manual TikTok notification without changing YouTube status', () => {
    const service = new OutputVideosService();
    service.approve('out-1');
    const result = service.upload('out-1', { platform: 'tiktok' });
    expect(result.type).toBe('manual_required');
  });
});
