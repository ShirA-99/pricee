import { router } from 'expo-router';

import { compareLink, compareProduct, compareText } from '@/api/client';
import type { PlatformId } from '@/api/types';

/** What a saved comparison needs to be run again: its link, the name typed, or a 'Popular to compare' product. */
export interface SearchRef {
  url?: string;
  query?: string;
  product?: string; // '<platform>:<product id>'
}

export function canSearchAgain(ref: SearchRef): boolean {
  return Boolean(ref.url || ref.query || ref.product);
}

/** Starts the comparison again and returns its job id (null when there is nothing to search with, e.g. a photo). */
export async function startAgain(ref: SearchRef, refresh = false): Promise<string | null> {
  if (ref.url) return compareLink(ref.url, refresh);
  if (ref.query) return compareText(ref.query, refresh);
  if (ref.product) {
    const at = ref.product.indexOf(':');
    return compareProduct(ref.product.slice(0, at) as PlatformId, ref.product.slice(at + 1), refresh);
  }
  return null;
}

/** The results route params that let the results page watch, basket and re-run this comparison. */
export function resultParams(jobId: string, ref: SearchRef) {
  return ref.url ? { jobId, url: ref.url } : ref.query ? { jobId, q: ref.query }
    : ref.product ? { jobId, product: ref.product } : { jobId };
}

export function openResults(jobId: string, ref: SearchRef): void {
  router.push({ pathname: '/results/[jobId]', params: resultParams(jobId, ref) });
}
