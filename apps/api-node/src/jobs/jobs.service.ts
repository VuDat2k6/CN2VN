import { HttpService } from '@nestjs/axios';
import { Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { firstValueFrom } from 'rxjs';

@Injectable()
export class JobsService {
  private readonly pythonBaseUrl: string;

  constructor(
    private readonly http: HttpService,
    config: ConfigService,
  ) {
    this.pythonBaseUrl =
      config.get<string>('PYTHON_API_URL') ?? 'http://localhost:8000';
  }

  async proxy<T>(
    method: 'get' | 'post' | 'patch' | 'delete',
    path: string,
    body?: unknown,
  ): Promise<T> {
    const response = await firstValueFrom(
      this.http.request<T>({
        method,
        url: `${this.pythonBaseUrl}${path}`,
        data: body,
      }),
    );
    return response.data;
  }
}
