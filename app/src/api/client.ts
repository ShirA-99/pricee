import { Platform } from 'react-native';

import { getAccessKey, getServerUrl, serverReady } from '@/lib/server';

import type { ComparisonJob, Deal, FeaturedProduct, Health, PlatformId } from './types';
import { getLanguage } from '@/i18n';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

function unreachable(server: string): string {
  return Platform.OS === 'web'
    ? `Can't reach the Pricee server at ${server}. Check that the backend is running.`
    : `Can't reach the Pricee server at ${server}. Check that the backend is running, this phone is on the ` +
        'same Wi-Fi as the PC, and the server address in Settings is right.';
}

/** `server` and `key` override the saved ones (Settings tests an address before saving it). */
async function request<T>(path: string, init?: RequestInit, server?: string, key?: string): Promise<T> {
  await serverReady;
  const base = server ?? getServerUrl();
  const accessKey = key ?? getAccessKey();
  const headers = new Headers(init?.headers);
  if (accessKey) headers.set('X-Pricee-Key', accessKey);
  headers.set('Accept-Language', getLanguage()); // advice and review summaries come back in the app's language
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(unreachable(base));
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

/** Server status; pass `server` (and `key`) to test them before saving (times out after 8 s). */
export async function getHealth(server?: string, key?: string): Promise<Health> {
  if (!server) return request('/api/health');
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    return await request('/api/health', { signal: controller.signal }, server, key);
  } finally {
    clearTimeout(timer);
  }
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

/** Search by a product name the shopper typed. */
export async function compareText(query: string, refresh = false): Promise<string> {
  const body = await request<{ job_id: string }>('/api/compare/text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, refresh }),
  });
  return body.job_id;
}

/** True for something to open as a link rather than search as a name. */
export function looksLikeLink(text: string): boolean {
  return /^https?:\/\//i.test(text.trim()) || /\b(shopee\.com\.my|shp\.ee|lazada\.com\.my|tiktok\.com)\//i.test(text);
}

/** Photo search from an image link dropped on the page; the server downloads it safely. */
export async function compareImageUrl(url: string): Promise<string> {
  const body = await request<{ job_id: string }>('/api/compare/image-url', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
  });
  return body.job_id;
}

export async function compareProduct(platform: PlatformId, productId: string, refresh = false): Promise<string> {
  const body = await request<{ job_id: string }>('/api/compare/product', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ platform, product_id: productId, refresh }),
  });
  return body.job_id;
}

/** After solving a verification check in the Pricee Chrome: probe the marketplace now and resume it. */
export async function resumePlatform(platform: PlatformId): Promise<boolean> {
  const body = await request<{ resumed: boolean }>(`/api/platforms/${platform}/resume`, { method: 'POST' });
  return body.resumed;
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
