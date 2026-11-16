import type { ResultView } from './ranking';

/** Optional narrowing of the results; ranking (true total) is untouched, only what is shown changes. */
export type Refinement = 'official' | 'topRated' | 'local' | 'freeShipping';
export type SortOrder = 'total' | 'delivery' | 'rating';

export const REFINEMENTS: { id: Refinement; label: string; test: (r: ResultView) => boolean }[] = [
  { id: 'official', label: 'Official store', test: (r) => !!r.listing.official_store },
  { id: 'topRated', label: '4★ & up', test: (r) => (r.listing.rating ?? 0) >= 4 },
  { id: 'local', label: 'Ships from Malaysia', test: (r) => r.listing.ships_locally === true },
  { id: 'freeShipping', label: 'Free shipping', test: (r) => r.cost.shippingSen === 0 },
];

export const SORTS: { id: SortOrder; label: string }[] = [
  { id: 'total', label: 'Lowest true total' },
  { id: 'delivery', label: 'Fastest delivery' },
  { id: 'rating', label: 'Top rated' },
];

const fastest = (r: ResultView) => r.listing.delivery_max_days ?? r.listing.delivery_min_days ?? 99;

export function refine(results: ResultView[], active: Set<Refinement>, sort: SortOrder): ResultView[] {
  const tests = REFINEMENTS.filter((f) => active.has(f.id)).map((f) => f.test);
  const kept = results.filter((r) => tests.every((t) => t(r)));
  if (sort === 'total') return kept; // already in rank order
  const sorted = [...kept];
  if (sort === 'delivery') sorted.sort((a, b) => fastest(a) - fastest(b) || a.rank - b.rank);
  if (sort === 'rating') {
    sorted.sort((a, b) => (b.listing.rating ?? 0) - (a.listing.rating ?? 0)
      || (b.listing.rating_count ?? b.listing.sold_count ?? 0) - (a.listing.rating_count ?? a.listing.sold_count ?? 0)
      || a.rank - b.rank);
  }
  return sorted;
}

/** "2–5 days" / "Tomorrow" */
export function deliveryText(min?: number | null, max?: number | null): string | null {
  if (!min && !max) return null;
  const lo = min ?? max!;
  const hi = max ?? min!;
  if (hi <= 1) return 'Tomorrow';
  return lo === hi ? `${hi} days` : `${lo}–${hi} days`;
}

/** "1.2k" for counts on cards. */
export function compactCount(n: number): string {
  if (n >= 10000) return `${Math.round(n / 1000)}k`;
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, '')}k`;
  return String(n);
}
