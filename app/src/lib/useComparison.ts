import { useEffect, useState } from 'react';

import { ApiError, getComparison } from '@/api/client';
import type { ComparisonJob } from '@/api/types';

const POLL_MS = 1000;
const ENRICH_POLL_MS = 2000; // advice and review insights arrive after the ranking
const ENRICH_MAX_MS = 150_000;
const MAX_NETWORK_RETRIES = 5;

/** Poll a comparison job every second until it completes or fails (NFR: progress within 2 s). */
export function useComparison(jobId: string | undefined) {
  const [job, setJob] = useState<ComparisonJob | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;

    const poll = async () => {
      try {
        const next = await getComparison(jobId);
        if (cancelled) return;
        failures = 0;
        setJob(next);
        setError(null);
        if (next.state === 'failed') return;
        if (next.state === 'completed') {
          const doneAt = next.completed_at ? Date.parse(next.completed_at) : Date.now();
          if (next.enrichment !== 'pending' || Date.now() - doneAt > ENRICH_MAX_MS) return;
          timer = setTimeout(poll, ENRICH_POLL_MS);
          return;
        }
      } catch (e) {
        if (cancelled) return;
        const apiError = e instanceof ApiError ? e : new ApiError(String(e));
        if (apiError.status === 404 || ++failures > MAX_NETWORK_RETRIES) {
          setError(apiError.message);
          return;
        }
      }
      timer = setTimeout(poll, POLL_MS);
    };

    poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [jobId]);

  return { job, error };
}
