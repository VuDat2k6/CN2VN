import { Body, Controller, Get, Param, Post, UseGuards } from '@nestjs/common';
import {
  IsBoolean,
  IsInt,
  IsOptional,
  IsString,
  Max,
  Min,
  MinLength,
} from 'class-validator';
import { JwtGuard } from '../auth/jwt.guard';
import { Roles } from '../auth/roles.decorator';
import { RolesGuard } from '../auth/roles.guard';
import { SourcesService } from './sources.service';

class SourceSearchDto {
  @IsString()
  niche!: string;

  @IsString()
  content_type = 'story_series';

  @IsString()
  platform = 'bilibili';

  @IsInt()
  @Min(0)
  @Max(10)
  max_risk = 5;

  @IsBoolean()
  exclude_music = true;
}

class SourceApproveDto {
  @IsBoolean()
  acknowledged = true;

  @IsOptional()
  @IsString()
  @MinLength(20)
  reason?: string;
}

@Controller('sources')
@UseGuards(JwtGuard, RolesGuard)
export class SourcesController {
  constructor(private readonly sources: SourcesService) {}

  @Post('search')
  @Roles('Admin', 'Editor')
  search(@Body() dto: SourceSearchDto) {
    return this.sources.proxy('post', '/sources/search', dto);
  }

  @Get()
  @Roles('Admin', 'Editor', 'Viewer')
  list() {
    return this.sources.proxy('get', '/sources');
  }

  @Get(':id')
  @Roles('Admin', 'Editor', 'Viewer')
  get(@Param('id') id: string) {
    return this.sources.proxy('get', `/sources/${id}`);
  }

  @Post(':id/approve')
  @Roles('Admin', 'Editor')
  approve(@Param('id') id: string, @Body() dto: SourceApproveDto) {
    return this.sources.proxy('post', `/sources/${id}/approve`, dto);
  }
}
