import { useEffect, useState } from 'react';

import { ApiError, getHealth } from '@/api/client';
import type { Health } from '@/api/types';
import { onServerChange } from '@/lib/server';

/** Why the server is not usable: it did not answer, or it answered but wants an access key. */
export type ServerProblem = 'unreachable' | 'needs-key' | null;
type Status = { health: Health | null; problem: ServerProblem };

let cached: Status = { health: null, problem: null };
let lastFetch = 0;
const listeners = new Set<(s: Status) => void>();
const REFRESH_MS = 60_000;

export async function refreshHealth(): Promise<void> {
  lastFetch = Date.now();
  try {
    cached = { health: await getHealth(), problem: null };
  } catch (e) {
    cached = { health: null, problem: e instanceof ApiError && e.status === 401 ? 'needs-key' : 'unreachable' };
  }
  listeners.forEach((l) => l(cached));
}
const refresh = refreshHealth;

// A new server address or key (Settings, or the saved ones loading at start-up) means a new status.
onServerChange(() => {
  if (listeners.size) refresh();
  else lastFetch = 0;
});

/** Server status shared by the header, footer and home page (one request a minute at most). */
export function useHealth(): { health: Health | null; reachable: boolean | undefined; problem: ServerProblem } {
  const [status, setStatus] = useState<Status>(cached);
  const [checked, setChecked] = useState(lastFetch > 0);
  useEffect(() => {
    const listener = (s: Status) => {
      setStatus(s);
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
  return {
    health: status.health,
    reachable: checked ? status.health !== null : undefined,
    problem: checked ? status.problem : null,
  };
}
