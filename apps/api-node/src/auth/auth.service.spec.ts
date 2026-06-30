import { JwtService } from '@nestjs/jwt';
import { UnauthorizedException } from '@nestjs/common';
import { AuthService } from './auth.service';

describe('AuthService', () => {
  const service = new AuthService(new JwtService({ secret: 'test-secret' }));

  it('assigns Admin role from admin email', () => {
    const result = service.login('admin@example.com', 'password');
    expect(result.role).toBe('Admin');
  });

  it('rejects invalid passwords', () => {
    expect(() => service.login('admin@example.com', 'wrong')).toThrow(
      UnauthorizedException,
    );
  });

  it('does not use the demo password by default in production', () => {
    const previousEnv = process.env.NODE_ENV;
    const previousPassword = process.env.AUTH_DEMO_PASSWORD;
    process.env.NODE_ENV = 'production';
    delete process.env.AUTH_DEMO_PASSWORD;
    expect(() => service.login('admin@example.com', 'password')).toThrow(
      UnauthorizedException,
    );
    if (previousEnv === undefined) {
      delete process.env.NODE_ENV;
    } else {
      process.env.NODE_ENV = previousEnv;
    }
    if (previousPassword === undefined) {
      delete process.env.AUTH_DEMO_PASSWORD;
    } else {
      process.env.AUTH_DEMO_PASSWORD = previousPassword;
    }
  });

  it('refreshes valid tokens', () => {
    const login = service.login('editor@example.com', 'password');
    const refreshed = service.refresh(login.access_token);
    expect(refreshed.access_token).toBeTruthy();
  });

  it('rejects forged refresh tokens', () => {
    const forged = new JwtService({ secret: 'wrong-secret' }).sign({
      sub: 'admin@example.com',
      role: 'Admin',
    });
    expect(() => service.refresh(forged)).toThrow(UnauthorizedException);
  });
});
