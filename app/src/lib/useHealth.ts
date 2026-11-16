import { useEffect, useState } from 'react';

import { getHealth } from '@/api/client';
import type { Health } from '@/api/types';

let cached: Health | null = null;
let lastFetch = 0;
const listeners = new Set<(h: Health | null) => void>();
const REFRESH_MS = 60_000;

async function refresh(): Promise<void> {
  lastFetch = Date.now();
  try {
    cached = await getHealth();
  } catch {
    cached = null;
  }
  listeners.forEach((l) => l(cached));
}

/** Server status shared by the header, footer and home page (one request a minute at most). */
export function useHealth(): { health: Health | null; reachable: boolean | undefined } {
  const [health, setHealth] = useState<Health | null>(cached);
  const [checked, setChecked] = useState(lastFetch > 0);
  useEffect(() => {
    const listener = (h: Health | null) => {
      setHealth(h);
      setChecked(true);
    };
    listeners.add(listener);
    if (Date.now() - lastFetch > REFRESH_MS) refresh();
    const timer = setInterval(() => Date.now() - lastFetch > REFRESH_MS && refresh(), REFRESH_MS);
    return () => {
      listeners.delete(listener);
      clearInterval(timer);
    };
  }, []);
  return { health, reachable: checked ? health !== null : undefined };
}
