import { Body, Controller, Post } from '@nestjs/common';
import { IsEmail, IsString } from 'class-validator';
import { ok } from '../common/api-response';
import { AuthService } from './auth.service';

class LoginDto {
  @IsEmail()
  email!: string;

  @IsString()
  password!: string;
}

class RefreshDto {
  @IsString()
  refresh_token!: string;
}

@Controller('auth')
export class AuthController {
  constructor(private readonly auth: AuthService) {}

  @Post('login')
  login(@Body() dto: LoginDto) {
    return ok(this.auth.login(dto.email, dto.password));
  }

  @Post('refresh')
  refresh(@Body() dto: RefreshDto) {
    return ok(this.auth.refresh(dto.refresh_token));
  }
}
