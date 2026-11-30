import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import type { PlatformId } from '@/api/types';

const STORAGE_KEY = 'pricee.watch.v1';
const MAX_POINTS = 60;
const MAX_ITEMS = 30;

/** One best true total seen by a comparison. */
export interface PricePoint {
  at: string;
  totalSen: number;
  platform: PlatformId;
}

/** A product the shopper is watching, kept on this device only. Links, names and popular products can be re-checked. */
export interface WatchItem {
  id: string; // 'link:<url>', 'text:<name>' or 'product:<platform>:<product id>'
  kind: 'link' | 'text' | 'product';
  url?: string;
  query?: string;
  product?: string; // '<platform>:<product id>' of a 'Popular to compare' product
  title: string;
  imageUrl?: string | null;
  addedAt: string;
  history: PricePoint[];
}

export function watchId(kind: 'link' | 'text' | 'product', value: string): string {
  return `${kind}:${kind === 'text' ? value.trim().toLowerCase() : value.trim()}`;
}

const listeners = new Set<(items: WatchItem[]) => void>();
let memory: WatchItem[] | null = null;

async function load(): Promise<WatchItem[]> {
  if (memory) return memory;
  try {
    memory = JSON.parse((await AsyncStorage.getItem(STORAGE_KEY)) ?? '[]');
  } catch {
    memory = [];
  }
  return memory ?? [];
}

async function save(items: WatchItem[]): Promise<void> {
  memory = items;
  listeners.forEach((l) => l(items));
  await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(items)).catch(() => {});
}

export async function watch(item: Omit<WatchItem, 'addedAt' | 'history'>, first?: PricePoint): Promise<void> {
  const items = await load();
  if (items.some((i) => i.id === item.id)) return;
  await save([{ ...item, addedAt: new Date().toISOString(), history: first ? [first] : [] }, ...items]
    .slice(0, MAX_ITEMS));
}

export async function unwatch(id: string): Promise<void> {
  await save((await load()).filter((i) => i.id !== id));
}

/** Add a finished comparison's best total to a watched product (ignored if not watched or already recorded). */
export async function recordPrice(id: string, point: PricePoint, imageUrl?: string | null): Promise<void> {
  const items = await load();
  const item = items.find((i) => i.id === id);
  if (!item) return;
  const last = item.history[item.history.length - 1];
  if (last && last.at === point.at) return;
  const updated = { ...item, imageUrl: item.imageUrl ?? imageUrl, history: [...item.history, point].slice(-MAX_POINTS) };
  await save(items.map((i) => (i.id === id ? updated : i)));
}

/** Lowest total within the last `days`, the latest one and the change since the check before it. */
export function priceSummary(item: WatchItem, days = 30) {
  const since = Date.now() - days * 86400_000;
  const recent = item.history.filter((p) => new Date(p.at).getTime() >= since);
  const latest = item.history[item.history.length - 1];
  const previous = item.history[item.history.length - 2];
  const lowest = recent.length ? Math.min(...recent.map((p) => p.totalSen)) : undefined;
  return {
    latest,
    lowest,
    isLowest: latest !== undefined && lowest !== undefined && latest.totalSen <= lowest,
    change: latest && previous ? latest.totalSen - previous.totalSen : undefined,
  };
}

export function useWatchlist() {
  const [items, setItems] = useState<WatchItem[]>(memory ?? []);
  useEffect(() => {
    listeners.add(setItems);
    load().then(setItems);
    return () => {
      listeners.delete(setItems);
    };
  }, []);
  const isWatched = useCallback((id: string) => items.some((i) => i.id === id), [items]);
  return { items, isWatched, watch, unwatch };
}
