import { Module } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { HttpModule } from '@nestjs/axios';
import { AuthModule } from './auth/auth.module';
import { JobsModule } from './jobs/jobs.module';
import { OutputVideosModule } from './output-videos/output-videos.module';
import { SeriesModule } from './series/series.module';
import { SourcesModule } from './sources/sources.module';
import { HealthController } from './health.controller';
import { JobsGateway } from './ws/jobs.gateway';

@Module({
  imports: [
    ConfigModule.forRoot({ isGlobal: true }),
    HttpModule,
    AuthModule,
    JobsModule,
    SourcesModule,
    SeriesModule,
    OutputVideosModule,
  ],
  controllers: [HealthController],
  providers: [JobsGateway],
})
export class AppModule {}
