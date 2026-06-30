import {
  Body,
  Controller,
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
  IsOptional,
  IsString,
  Max,
  Min,
} from 'class-validator';
import { JwtGuard } from '../auth/jwt.guard';
import { Roles } from '../auth/roles.decorator';
import { RolesGuard } from '../auth/roles.guard';
import { SeriesService } from './series.service';

class CreateSeriesDto {
  @IsString()
  series_name!: string;

  @IsString()
  series_type = 'numbered';

  @IsOptional()
  @IsString()
  cn_channel_url?: string;

  @IsOptional()
  @IsArray()
  @IsString({ each: true })
  track_keywords?: string[];

  @IsInt()
  @Min(1)
  @Max(168)
  check_interval_hours = 12;

  @IsBoolean()
  auto_create_job = true;
}

class SeriesStatusDto {
  @IsString()
  status!: 'active' | 'paused';
}

@Controller('series')
@UseGuards(JwtGuard, RolesGuard)
export class SeriesController {
  constructor(private readonly series: SeriesService) {}

  @Post()
  @Roles('Admin', 'Editor')
  create(@Body() dto: CreateSeriesDto) {
    return this.series.proxy('post', '/series', dto);
  }

  @Get()
  @Roles('Admin', 'Editor', 'Viewer')
  list() {
    return this.series.proxy('get', '/series');
  }

  @Get(':id')
  @Roles('Admin', 'Editor', 'Viewer')
  get(@Param('id') id: string) {
    return this.series.proxy('get', `/series/${id}`);
  }

  @Patch(':id/status')
  @Roles('Admin', 'Editor')
  status(@Param('id') id: string, @Body() dto: SeriesStatusDto) {
    return this.series.proxy('patch', `/series/${id}/status`, dto);
  }

  @Post(':id/check-now')
  @Roles('Admin', 'Editor')
  checkNow(@Param('id') id: string) {
    return this.series.proxy('post', `/series/${id}/check-now`);
  }

  @Get(':id/episodes')
  @Roles('Admin', 'Editor', 'Viewer')
  episodes(@Param('id') id: string) {
    return this.series.proxy('get', `/series/${id}/episodes`);
  }

  @Post(':id/episodes/:episodeId/confirm')
  @Roles('Admin', 'Editor')
  confirmEpisode(
    @Param('id') id: string,
    @Param('episodeId') episodeId: string,
  ) {
    return this.series.proxy(
      'post',
      `/series/${id}/episodes/${episodeId}/confirm`,
    );
  }

  @Get(':id/insights/latest')
  @Roles('Admin', 'Editor', 'Viewer')
  latestInsight(@Param('id') id: string) {
    return this.series.proxy('get', `/series/${id}/insights/latest`);
  }
}
