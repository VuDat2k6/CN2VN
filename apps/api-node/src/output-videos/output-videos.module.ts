import { Module } from '@nestjs/common';
import { AuthModule } from '../auth/auth.module';
import { OutputVideosController } from './output-videos.controller';
import { OutputVideosService } from './output-videos.service';

@Module({
  imports: [AuthModule],
  controllers: [OutputVideosController],
  providers: [OutputVideosService],
})
export class OutputVideosModule {}
