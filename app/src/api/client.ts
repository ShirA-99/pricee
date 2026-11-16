import { Platform } from 'react-native';

import type { ComparisonJob, Deal, FeaturedProduct, Health, PlatformId } from './types';

export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

const UNREACHABLE =
  "Can't reach the Pricee server. Check that the backend is running and EXPO_PUBLIC_API_URL points to it.";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError(UNREACHABLE);
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status}).`;
    try {
      const body = await response.json();
      if (typeof body?.detail === 'string') detail = body.detail;
    } catch {
      // keep the generic message
    }
    throw new ApiError(detail, response.status);
  }
  return response.json() as Promise<T>;
}

export function getHealth(): Promise<Health> {
  return request('/api/health');
}

export async function compareLink(url: string, refresh = false): Promise<string> {
  const body = await request<{ job_id: string }>('/api/compare/link', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, refresh }),
  });
  return body.job_id;
}

export interface PickedImage {
  uri: string;
  name: string;
  mimeType: string;
  file?: File; // web only
}

/** Photo search; `name` (a 'Not right? Try:' choice) skips identification and searches for that name. */
export async function compareImage(image: PickedImage, name?: string): Promise<string> {
  const form = new FormData();
  if (Platform.OS === 'web' && image.file) {
    form.append('file', image.file, image.name);
  } else {
    // React Native's FormData accepts a { uri, name, type } descriptor for local files.
    form.append('file', { uri: image.uri, name: image.name, type: image.mimeType } as unknown as Blob);
  }
  if (name) form.append('name', name);
  const body = await request<{ job_id: string }>('/api/compare/image', { method: 'POST', body: form });
  return body.job_id;
}

export async function compareProduct(platform: PlatformId, productId: string): Promise<string> {
  const body = await request<{ job_id: string }>('/api/compare/product', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ platform, product_id: productId }),
  });
  return body.job_id;
}

export function getComparison(jobId: string): Promise<ComparisonJob> {
  return request(`/api/compare/${encodeURIComponent(jobId)}`);
}

export function getFeatured(category?: string, limit = 12): Promise<FeaturedProduct[]> {
  const query = new URLSearchParams({ limit: String(limit), ...(category ? { category } : {}) });
  return request(`/api/featured?${query}`);
}

export function getDeals(limit = 12): Promise<Deal[]> {
  return request(`/api/deals?limit=${limit}`);
}
