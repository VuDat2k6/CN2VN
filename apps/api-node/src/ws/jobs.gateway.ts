import { Logger } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import {
  SubscribeMessage,
  WebSocketGateway,
  WebSocketServer,
} from '@nestjs/websockets';
import { createClient, RedisClientType } from 'redis';
import type { Server, Socket } from 'socket.io';

@WebSocketGateway({ namespace: '/ws/jobs', cors: true })
export class JobsGateway {
  private readonly logger = new Logger(JobsGateway.name);
  private readonly subscribers = new Map<string, RedisClientType>();

  constructor(private readonly config: ConfigService) {}

  @WebSocketServer()
  server!: Server;

  @SubscribeMessage('join')
  async join(client: Socket, jobId: string) {
    await client.join(jobId);
    await this.ensureRedisSubscription(jobId);
    return { event: 'joined', jobId };
  }

  emitProgress(jobId: string, step: string, percent: number) {
    this.server
      .to(jobId)
      .emit('progress', { event: 'progress', step, percent });
  }

  private async ensureRedisSubscription(jobId: string) {
    if (this.subscribers.has(jobId)) {
      return;
    }
    try {
      const client = createClient({
        url: this.config.get<string>('REDIS_URL') ?? 'redis://localhost:6379/0',
      });
      client.on('error', (error) =>
        this.logger.warn(
          `Redis progress subscription failed: ${error instanceof Error ? error.message : String(error)}`,
        ),
      );
      await client.connect();
      await client.subscribe(`job_progress:${jobId}`, (message) => {
        const payload = JSON.parse(message) as {
          step: string;
          percent: number;
        };
        this.emitProgress(jobId, payload.step, payload.percent);
      });
      this.subscribers.set(jobId, client);
    } catch (error) {
      this.logger.warn(
        `Unable to subscribe to Redis progress for ${jobId}: ${error instanceof Error ? error.message : String(error)}`,
      );
    }
  }
}
