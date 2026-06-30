import { Injectable, UnauthorizedException } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';

@Injectable()
export class AuthService {
  constructor(private readonly jwt: JwtService) {}

  login(email: string, password: string) {
    const expectedPassword =
      process.env.AUTH_DEMO_PASSWORD ??
      (process.env.NODE_ENV === 'production' ? '' : 'password');
    if (!email || password !== expectedPassword) {
      throw new UnauthorizedException('invalid_credentials');
    }
    const role = email.includes('admin') ? 'Admin' : 'Editor';
    return { access_token: this.jwt.sign({ sub: email, role }), role };
  }

  refresh(token: string) {
    let decoded: { sub?: string; role?: string };
    try {
      decoded = this.jwt.verify<{ sub?: string; role?: string }>(token);
    } catch {
      throw new UnauthorizedException('invalid_token');
    }
    if (!decoded.sub) {
      throw new UnauthorizedException('invalid_token');
    }
    return {
      access_token: this.jwt.sign({
        sub: decoded.sub,
        role: decoded.role ?? 'Editor',
      }),
    };
  }
}
