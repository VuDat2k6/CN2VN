import {
  Body,
  Controller,
  Delete,
  Get,
  Param,
  Patch,
  Post,
  UseGuards,
} from '@nestjs/common';
import {
  IsArray,
  IsBoolean,
  IsInt,
  IsIn,
  IsNumber,
  IsOptional,
  IsString,
  IsUUID,
  Max,
  Min,
  MinLength,
} from 'class-validator';
import { JwtGuard } from '../auth/jwt.guard';
import { RolesGuard } from '../auth/roles.guard';
import { Roles } from '../auth/roles.decorator';
import { JobsService } from './jobs.service';

class CreateJobDto {
  @IsOptional()
  @IsUUID()
  source_id?: string;

  @IsOptional()
  @IsString()
  input_url?: string;

  @IsString()
  mode = 'dubbing';

  @IsOptional()
  @IsString()
  tts_voice?: string;

  @IsOptional()
  @IsBoolean()
  voiceover_mode?: boolean;

  @IsOptional()
  @IsIn(['asr', 'ocr', 'hybrid'])
  transcript_source?: 'asr' | 'ocr' | 'hybrid';

  @IsOptional()
  @IsNumber()
  @Min(0)
  @Max(1.5)
  original_volume?: number;

  @IsOptional()
  @IsNumber()
  @Min(0)
  @Max(2)
  dubbed_volume?: number;

  @IsOptional()
  @IsNumber()
  @Min(0)
  @Max(1)
  bgm_volume?: number;

  @IsOptional()
  @IsArray()
  @IsString({ each: true })
  platform_targets?: string[];

  @IsOptional()
  @IsInt()
  @Min(0)
  @Max(10)
  risk_score?: number;
}

class TranscriptPatchDto {
  @IsString()
  text_vi!: string;
}

class RiskAckDto extends CreateJobDto {
  @IsOptional()
  @IsBoolean()
  risk_acknowledged?: boolean;

  @IsOptional()
  @IsString()
  @MinLength(20)
  risk_reason?: string;
}

@Controller('jobs')
@UseGuards(JwtGuard, RolesGuard)
export class JobsController {
  constructor(private readonly jobs: JobsService) {}

  @Post()
  @Roles('Admin', 'Editor')
  create(@Body() dto: RiskAckDto) {
    return this.jobs.proxy('post', '/jobs', dto);
  }

  @Get()
  @Roles('Admin', 'Editor', 'Viewer')
  list() {
    return this.jobs.proxy('get', '/jobs');
  }

  @Get(':id')
  @Roles('Admin', 'Editor', 'Viewer')
  get(@Param('id') id: string) {
    return this.jobs.proxy('get', `/jobs/${id}`);
  }

  @Delete(':id')
  @Roles('Admin', 'Editor')
  cancel(@Param('id') id: string) {
    return this.jobs.proxy('delete', `/jobs/${id}`);
  }

  @Get(':id/transcript')
  @Roles('Admin', 'Editor', 'Viewer')
  transcript(@Param('id') id: string) {
    return this.jobs.proxy('get', `/jobs/${id}/transcript`);
  }

  @Patch(':id/transcript/:seg_id')
  @Roles('Admin', 'Editor')
  patchTranscript(
    @Param('id') id: string,
    @Param('seg_id') segId: string,
    @Body() dto: TranscriptPatchDto,
  ) {
    return this.jobs.proxy('patch', `/jobs/${id}/transcript/${segId}`, dto);
  }
}
