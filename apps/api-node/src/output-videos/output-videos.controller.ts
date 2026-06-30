import {
  Body,
  Controller,
  Get,
  Param,
  Patch,
  Post,
  UseGuards,
} from '@nestjs/common';
import { IsBoolean, IsOptional, IsString } from 'class-validator';
import { JwtGuard } from '../auth/jwt.guard';
import { Roles } from '../auth/roles.decorator';
import { RolesGuard } from '../auth/roles.guard';
import { ok } from '../common/api-response';
import { OutputVideosService } from './output-videos.service';

class PublishDto {
  @IsString()
  platform!: string;

  @IsBoolean()
  confirm_reviewed!: boolean;
}

class UploadDto {
  @IsOptional()
  @IsString()
  platform?: string;

  @IsOptional()
  @IsString()
  privacy?: string;
}

class MetadataDto {
  @IsOptional()
  @IsString()
  title?: string;

  @IsOptional()
  @IsString()
  description?: string;
}

@Controller('output-videos')
@UseGuards(JwtGuard, RolesGuard)
export class OutputVideosController {
  constructor(private readonly outputVideos: OutputVideosService) {}

  @Get(':id')
  @Roles('Admin', 'Editor', 'Viewer')
  get(@Param('id') id: string) {
    return ok(this.outputVideos.get(id));
  }

  @Patch(':id/metadata')
  @Roles('Admin', 'Editor')
  metadata(@Param('id') id: string, @Body() dto: MetadataDto) {
    return ok(this.outputVideos.updateMetadata(id, { ...dto }));
  }

  @Post(':id/approve')
  @Roles('Admin', 'Editor')
  approve(@Param('id') id: string) {
    return ok(this.outputVideos.approve(id));
  }

  @Post(':id/upload')
  @Roles('Admin', 'Editor')
  upload(@Param('id') id: string, @Body() dto: UploadDto) {
    return ok(this.outputVideos.upload(id, dto));
  }

  @Post(':id/publish')
  @Roles('Admin', 'Editor')
  publish(@Param('id') id: string, @Body() dto: PublishDto) {
    return ok(this.outputVideos.publishVideo(id, dto));
  }
}
