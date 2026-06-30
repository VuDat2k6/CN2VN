import { HttpModule } from '@nestjs/axios';
import { Module } from '@nestjs/common';
import { AuthModule } from '../auth/auth.module';
import { SourcesController } from './sources.controller';
import { SourcesService } from './sources.service';

@Module({
  imports: [AuthModule, HttpModule],
  controllers: [SourcesController],
  providers: [SourcesService],
})
export class SourcesModule {}
