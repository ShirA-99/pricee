import type { PlatformId } from '@/api/types';

import { matchTier, type ResultView } from './ranking';

/**
 * Narrowing and re-ordering the results. Ranking (true total) is untouched: rank numbers always show each result's
 * place by true total; filters change only what is shown and sorts only the order it is shown in.
 *
 * Pure functions with English labels as keys: the components translate them with t().
 */

export type FlagId =
  | 'official' | 'topRated' | 'popular' | 'reviewed'
  | 'local' | 'freeShipping' | 'exactShipping'
  | 'onSale' | 'voucher'
  | 'hideTooCheap';
export type FlagGroup = 'delivery' | 'trust' | 'deals' | 'safety';
export type Within = 1 | 3 | 7;

export interface Filters {
  /** Marketplaces to show; empty means all. Several are ORed. */
  platforms: PlatformId[];
  /** Bounds on the true total, in sen. */
  minSen: number | null;
  maxSen: number | null;
  /** Delivered within this many days (the slowest estimate the marketplace gives). */
  within: Within | null;
  flags: FlagId[];
  /** Words that must all appear in the title, seller or brand/model. */
  text: string;
  /** Keep only each marketplace's best result. */
  onePerMarketplace: boolean;
}

export const EMPTY_FILTERS: Filters = {
  platforms: [], minSen: null, maxSen: null, within: null, flags: [], text: '', onePerMarketplace: false,
};

export const deliveryDays = (r: ResultView): number | null =>
  r.listing.delivery_max_days ?? r.listing.delivery_min_days ?? null;

const reductionsSen = (r: ResultView) => r.cost.discountSen + r.cost.shopVoucherSen + r.cost.myVoucherSen;

export const FLAGS: { id: FlagId; group: FlagGroup; label: string; test: (r: ResultView) => boolean }[] = [
  { id: 'local', group: 'delivery', label: 'Ships from Malaysia', test: (r) => r.listing.ships_locally === true },
  { id: 'freeShipping', group: 'delivery', label: 'Free shipping', test: (r) => r.cost.shippingSen === 0 },
  { id: 'exactShipping', group: 'delivery', label: 'Exact shipping fee', test: (r) => !r.cost.shippingEstimated },
  { id: 'official', group: 'trust', label: 'Official store', test: (r) => !!r.listing.official_store },
  { id: 'topRated', group: 'trust', label: '4★ & up', test: (r) => (r.listing.rating ?? 0) >= 4 },
  { id: 'popular', group: 'trust', label: '100+ sold', test: (r) => (r.listing.sold_count ?? 0) >= 100 },
  { id: 'reviewed', group: 'trust', label: '50+ reviews', test: (r) => (r.listing.rating_count ?? 0) >= 50 },
  { id: 'onSale', group: 'deals', label: 'On sale', test: (r) => r.cost.discountSen > 0 },
  { id: 'voucher', group: 'deals', label: 'Voucher applied', test: (r) => r.cost.shopVoucherSen + r.cost.myVoucherSen > 0 },
  { id: 'hideTooCheap', group: 'safety', label: 'Hide “too cheap” listings', test: (r) => !r.match.price_warning },
];

export const WITHIN: { days: Within; label: string }[] = [
  { days: 1, label: 'Tomorrow' },
  { days: 3, label: 'Within 3 days' },
  { days: 7, label: 'Within 7 days' },
];

const flagById = new Map(FLAGS.map((f) => [f.id, f]));
export const flagLabel = (id: FlagId) => flagById.get(id)!.label;

function words(text: string): string[] {
  return text.toLowerCase().split(/\s+/).filter(Boolean);
}

/** True when the result passes every active filter (one-per-marketplace aside, which looks at the whole list). */
export function passes(r: ResultView, f: Filters): boolean {
  const l = r.listing;
  if (f.platforms.length && !f.platforms.includes(l.platform)) return false;
  if (f.minSen !== null && r.cost.totalSen < f.minSen) return false;
  if (f.maxSen !== null && r.cost.totalSen > f.maxSen) return false;
  if (f.within !== null) {
    const days = deliveryDays(r);
    if (days === null || days > f.within) return false;
  }
  for (const id of f.flags) if (!flagById.get(id)!.test(r)) return false;
  const wanted = words(f.text);
  if (wanted.length) {
    const hay = [l.title, l.seller, l.brand_model].filter(Boolean).join(' ').toLowerCase();
    const squashed = hay.replace(/\s+/g, ''); // "30ml" also finds "30 ml"
    if (!wanted.every((w) => hay.includes(w) || squashed.includes(w))) return false;
  }
  return true;
}

/** Each marketplace's best result: the first in rank order, preferring one without a "too cheap" warning. */
export function onePerMarketplace(results: ResultView[]): ResultView[] {
  const ordered = [...results].sort((a, b) =>
    Number(!!a.match.price_warning) - Number(!!b.match.price_warning) || a.rank - b.rank);
  const seen = new Set<PlatformId>();
  const kept = new Set(ordered.filter((r) => {
    if (seen.has(r.listing.platform)) return false;
    seen.add(r.listing.platform);
    return true;
  }));
  return results.filter((r) => kept.has(r)); // keep the incoming order
}

export function applyFilters(results: ResultView[], f: Filters): ResultView[] {
  const kept = results.filter((r) => passes(r, f));
  return f.onePerMarketplace ? onePerMarketplace(kept) : kept;
}

// ---- Toggling and counting -------------------------------------------------------------------------------------

export const toggleFlag = (f: Filters, id: FlagId): Filters =>
  ({ ...f, flags: f.flags.includes(id) ? f.flags.filter((x) => x !== id) : [...f.flags, id] });

export const togglePlatform = (f: Filters, p: PlatformId): Filters =>
  ({ ...f, platforms: f.platforms.includes(p) ? f.platforms.filter((x) => x !== p) : [...f.platforms, p] });

export const setWithin = (f: Filters, days: Within): Filters => ({ ...f, within: f.within === days ? null : days });

/** How many results would show with this option chosen (a platform counts on its own, as the group is ORed). */
export const countFlag = (results: ResultView[], f: Filters, id: FlagId) =>
  applyFilters(results, f.flags.includes(id) ? f : toggleFlag(f, id)).length;
export const countPlatform = (results: ResultView[], f: Filters, p: PlatformId) =>
  applyFilters(results, { ...f, platforms: [p] }).length;
export const countWithin = (results: ResultView[], f: Filters, days: Within) =>
  applyFilters(results, { ...f, within: days }).length;

/** An option is offered only when it would keep at least one result on its own. */
export const offersFlag = (results: ResultView[], id: FlagId) => results.some(flagById.get(id)!.test);
export const offersWithin = (results: ResultView[], days: Within) =>
  results.some((r) => { const d = deliveryDays(r); return d !== null && d <= days; });

export type ActiveChip =
  | { key: string; kind: 'platform'; platform: PlatformId }
  | { key: string; kind: 'min' | 'max'; sen: number }
  | { key: string; kind: 'within'; days: Within }
  | { key: string; kind: 'flag'; flag: FlagId }
  | { key: string; kind: 'text'; text: string }
  | { key: string; kind: 'one' };

export function activeChips(f: Filters): ActiveChip[] {
  const chips: ActiveChip[] = f.platforms.map((p) => ({ key: `p:${p}`, kind: 'platform' as const, platform: p }));
  if (f.minSen !== null) chips.push({ key: 'min', kind: 'min', sen: f.minSen });
  if (f.maxSen !== null) chips.push({ key: 'max', kind: 'max', sen: f.maxSen });
  if (f.within !== null) chips.push({ key: 'within', kind: 'within', days: f.within });
  f.flags.forEach((id) => chips.push({ key: `f:${id}`, kind: 'flag', flag: id }));
  if (f.text.trim()) chips.push({ key: 'text', kind: 'text', text: f.text.trim() });
  if (f.onePerMarketplace) chips.push({ key: 'one', kind: 'one' });
  return chips;
}

export function removeChip(f: Filters, chip: ActiveChip): Filters {
  switch (chip.kind) {
    case 'platform': return togglePlatform(f, chip.platform);
    case 'min': return { ...f, minSen: null };
    case 'max': return { ...f, maxSen: null };
    case 'within': return { ...f, within: null };
    case 'flag': return toggleFlag(f, chip.flag);
    case 'text': return { ...f, text: '' };
    case 'one': return { ...f, onePerMarketplace: false };
  }
}

/** The single active filter whose removal brings back the most results (for the "nothing matches" state). */
export function bestRelaxation(results: ResultView[], f: Filters): { chip: ActiveChip; count: number } | null {
  const current = applyFilters(results, f).length;
  let best: { chip: ActiveChip; count: number } | null = null;
  for (const chip of activeChips(f)) {
    const count = applyFilters(results, removeChip(f, chip)).length;
    if (count > current && (!best || count > best.count)) best = { chip, count };
  }
  return best;
}

// ---- Presets ---------------------------------------------------------------------------------------------------

export type PresetId = 'safest' | 'fast' | 'cheapest';
export const PRESETS: { id: PresetId; label: string; icon: 'shield-checkmark-outline' | 'flash-outline' | 'pricetag-outline';
  filters: Omit<Filters, 'text'>; sort?: SortOrder }[] = [
  { id: 'safest', label: 'Safest buy', icon: 'shield-checkmark-outline',
    filters: { ...EMPTY_FILTERS, flags: ['official', 'topRated', 'hideTooCheap'] } },
  { id: 'fast', label: 'Fast & local', icon: 'flash-outline', filters: { ...EMPTY_FILTERS, flags: ['local'], within: 3 } },
  { id: 'cheapest', label: 'Cheapest overall', icon: 'pricetag-outline', filters: { ...EMPTY_FILTERS }, sort: 'total' },
];

/** A preset replaces the filters but keeps any words typed into "Search in results". */
export const applyPreset = (f: Filters, id: PresetId): Filters =>
  ({ ...PRESETS.find((p) => p.id === id)!.filters, text: f.text });

const sameSet = <T,>(a: T[], b: T[]) => a.length === b.length && a.every((x) => b.includes(x));
export function presetActive(f: Filters, sort: SortOrder, id: PresetId): boolean {
  const p = PRESETS.find((x) => x.id === id)!;
  const g = p.filters;
  return sameSet(f.platforms, g.platforms) && sameSet(f.flags, g.flags) && f.minSen === g.minSen
    && f.maxSen === g.maxSen && f.within === g.within && f.onePerMarketplace === g.onePerMarketplace
    && (!p.sort || p.sort === sort);
}

// ---- Sorting ---------------------------------------------------------------------------------------------------

export type SortOrder = 'total' | 'value' | 'delivery' | 'rating' | 'sold' | 'match' | 'discount' | 'shipping';

export const SORTS: { id: SortOrder; label: string }[] = [
  { id: 'total', label: 'Lowest true total' },
  { id: 'value', label: 'Best value' },
  { id: 'delivery', label: 'Fastest delivery' },
  { id: 'rating', label: 'Top rated' },
  { id: 'sold', label: 'Most sold' },
  { id: 'match', label: 'Best match' },
  { id: 'discount', label: 'Biggest discount' },
  { id: 'shipping', label: 'Lowest shipping' },
];

const TIER = { strong: 0, possible: 1, low: 2 } as const;

/** The cheapest strong match without a "too cheap" warning: the yardstick for Best value. */
export function cheapestStrong(results: ResultView[]): ResultView | undefined {
  return results.filter((r) => r.match.strong && !r.match.price_warning)
    .reduce<ResultView | undefined>((best, r) => (!best || r.cost.totalSen < best.cost.totalSen ? r : best), undefined);
}

/**
 * Best value: mostly price, then how sure the match is, the rating and how fast it arrives.
 * Weights: price 0.55 (cheapest strong total / this total), match 0.20, rating 0.15, delivery 0.10.
 */
export function valueScore(r: ResultView, yardstickSen: number): number {
  const price = Math.min(1, yardstickSen / Math.max(r.cost.totalSen, 1));
  const rating = r.listing.rating ? r.listing.rating / 5 : 0.7;
  const days = deliveryDays(r);
  const delivery = days === null ? 0.4 : 1 - Math.min(days, 21) / 21;
  return 0.55 * price + 0.2 * r.match.confidence + 0.15 * rating + 0.1 * delivery;
}

export type ValueFact = { kind: 'rating'; rating: number } | { kind: 'delivery'; days: number } | { kind: 'official' };
export type ValueReason = { kind: 'cheapest' } | { kind: 'dearer'; extraSen: number; facts: ValueFact[] };

/** Why a result sits where it does under Best value, compared with the cheapest strong match. */
export function valueReason(r: ResultView, cheapest: ResultView | undefined): ValueReason | null {
  if (!cheapest) return null;
  if (r.key === cheapest.key) return { kind: 'cheapest' };
  const extraSen = r.cost.totalSen - cheapest.cost.totalSen;
  if (extraSen < 0) return null; // cheaper but not a safe strong match: the match badge and warning explain it
  const facts: ValueFact[] = [];
  const rating = r.listing.rating ?? 0;
  if (rating && rating >= (cheapest.listing.rating ?? 0) + 0.1) facts.push({ kind: 'rating', rating });
  const days = deliveryDays(r);
  const theirs = deliveryDays(cheapest);
  if (days !== null && (theirs === null || days < theirs)) facts.push({ kind: 'delivery', days });
  if (r.listing.official_store && !cheapest.listing.official_store) facts.push({ kind: 'official' });
  return { kind: 'dearer', extraSen, facts };
}

type Key = (r: ResultView) => number[];

export function sortResults(results: ResultView[], sort: SortOrder, strongFirst = true): ResultView[] {
  const yardstick = cheapestStrong(results)?.cost.totalSen
    ?? Math.min(...results.map((r) => r.cost.totalSen), Number.POSITIVE_INFINITY);
  const keys: Record<SortOrder, Key> = {
    total: (r) => [r.cost.totalSen],
    value: (r) => [r.match.price_warning ? 1 : 0, -valueScore(r, yardstick)],
    delivery: (r) => [deliveryDays(r) ?? 99],
    rating: (r) => [-(r.listing.rating ?? 0), -(r.listing.rating_count ?? r.listing.sold_count ?? 0)],
    sold: (r) => [-(r.listing.sold_count ?? 0)],
    match: (r) => [-r.match.confidence],
    discount: (r) => [-reductionsSen(r)],
    shipping: (r) => [r.cost.shippingSen, r.cost.shippingEstimated ? 1 : 0, r.cost.totalSen],
  };
  const key = keys[sort];
  const decorated = results.map((r) => ({ r, k: [strongFirst ? TIER[matchTier(r.match)] : 0, ...key(r), r.rank] }));
  decorated.sort((a, b) => {
    for (let i = 0; i < a.k.length; i += 1) if (a.k[i] !== b.k[i]) return a.k[i] - b.k[i];
    return 0;
  });
  return decorated.map((d) => d.r);
}

/** Filter, then order: what the results list shows. */
export function refine(results: ResultView[], filters: Filters, sort: SortOrder, strongFirst = true): ResultView[] {
  return sortResults(applyFilters(results, filters), sort, strongFirst);
}

// ---- Card text helpers -----------------------------------------------------------------------------------------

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
