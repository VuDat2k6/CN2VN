import { Module } from '@nestjs/common';
import { JwtModule } from '@nestjs/jwt';
import type { JwtSignOptions } from '@nestjs/jwt';
import { ConfigService } from '@nestjs/config';
import { AuthController } from './auth.controller';
import { AuthService } from './auth.service';
import { JwtGuard } from './jwt.guard';
import { RolesGuard } from './roles.guard';

@Module({
  imports: [
    JwtModule.registerAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService) => {
        const secret = config.get<string>('JWT_SECRET');
        if (process.env.NODE_ENV === 'production' && !secret) {
          throw new Error('JWT_SECRET is required in production');
        }
        const expiresIn =
          config.get<JwtSignOptions['expiresIn']>('JWT_EXPIRES_IN') ?? '7d';
        return {
          secret: secret ?? 'dev-secret',
          signOptions: { expiresIn },
        };
      },
    }),
  ],
  controllers: [AuthController],
  providers: [AuthService, JwtGuard, RolesGuard],
  exports: [AuthService, JwtModule, JwtGuard, RolesGuard],
})
export class AuthModule {}
