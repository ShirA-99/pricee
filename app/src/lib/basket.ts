import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';

import type { PlatformId } from '@/api/types';

import type { ResultView } from './ranking';

const STORAGE_KEY = 'pricee.basket.v1';
const MAX_ITEMS = 20;

/** One way to buy a basket item: a strong match from a comparison, with its true total. */
export interface BasketOption {
  platform: PlatformId;
  productId: string;
  title: string;
  url: string;
  imageUrl?: string | null;
  seller?: string | null;
  totalSen: number; // true total, shipping included
  shippingSen: number;
}

/** A product in the basket, kept on this device only, with the options its comparison found. */
export interface BasketItem {
  id: string; // same as the watchlist id: 'link:<url>', 'text:<name>' or 'product:<platform>:<product id>'
  kind: 'link' | 'text' | 'product';
  url?: string;
  query?: string;
  product?: string; // '<platform>:<product id>' of a 'Popular to compare' product
  title: string;
  imageUrl?: string | null;
  addedAt: string;
  checkedAt: string;
  options: BasketOption[];
}

export interface PlanLine {
  item: BasketItem;
  option: BasketOption;
  shippingWaivedSen: number; // shipping not paid again because the same seller sends another item
}

export interface BasketPlan {
  key: string;
  kind: 'cheapest' | 'platform';
  platform?: PlatformId;
  lines: PlanLine[];
  totalSen: number;
  shippingSavedSen: number;
}

/** Strong matches only (never a listing flagged as too cheap), cheapest first. */
export function optionsFrom(views: ResultView[]): BasketOption[] {
  return views
    .filter((v) => v.match.strong && !v.match.price_warning)
    .map((v) => ({
      platform: v.listing.platform,
      productId: v.listing.product_id,
      title: v.listing.title,
      url: v.listing.product_url,
      imageUrl: v.listing.image_url,
      seller: v.listing.seller ?? null,
      totalSen: v.cost.totalSen,
      shippingSen: v.cost.shippingSen,
    }))
    .sort((a, b) => a.totalSen - b.totalSen);
}

/** One order per seller: when several items come from the same seller on the same marketplace, shipping is paid
 * once (the highest single fee is kept, the others are waived). Sellers without a name are never merged. */
function withMergedShipping(choices: { item: BasketItem; option: BasketOption }[]): PlanLine[] {
  const lines: PlanLine[] = choices.map((c) => ({ ...c, shippingWaivedSen: 0 }));
  const groups = new Map<string, PlanLine[]>();
  for (const line of lines) {
    if (!line.option.seller) continue;
    const key = `${line.option.platform}:${line.option.seller.toLowerCase()}`;
    groups.set(key, [...(groups.get(key) ?? []), line]);
  }
  for (const group of groups.values()) {
    if (group.length < 2) continue;
    const keep = group.reduce((a, b) => (b.option.shippingSen > a.option.shippingSen ? b : a));
    for (const line of group) if (line !== keep) line.shippingWaivedSen = line.option.shippingSen;
  }
  return lines;
}

function plan(key: string, kind: BasketPlan['kind'], choices: { item: BasketItem; option: BasketOption }[],
  platform?: PlatformId): BasketPlan {
  const lines = withMergedShipping(choices);
  const shippingSavedSen = lines.reduce((s, l) => s + l.shippingWaivedSen, 0);
  const totalSen = lines.reduce((s, l) => s + l.option.totalSen, 0) - shippingSavedSen;
  return { key, kind, platform, lines, totalSen, shippingSavedSen };
}

/**
 * Ways to buy the whole basket: the cheapest option for every item (possibly from several marketplaces), and one
 * plan per marketplace that has a strong match for every item. Cheapest plan first. Items with no option at all
 * are returned separately.
 */
export function planBasket(items: BasketItem[]): { plans: BasketPlan[]; unmatched: BasketItem[] } {
  const matched = items.filter((i) => i.options.length > 0);
  const unmatched = items.filter((i) => i.options.length === 0);
  if (!matched.length) return { plans: [], unmatched };

  const cheapest = (options: BasketOption[]) => options.reduce((a, b) => (b.totalSen < a.totalSen ? b : a));
  const plans: BasketPlan[] = [
    plan('cheapest', 'cheapest', matched.map((item) => ({ item, option: cheapest(item.options) }))),
  ];
  const platforms = new Set(matched.flatMap((i) => i.options.map((o) => o.platform)));
  for (const platform of platforms) {
    const choices = matched.map((item) => {
      const here = item.options.filter((o) => o.platform === platform);
      return { item, option: here.length ? cheapest(here) : undefined };
    });
    if (choices.every((c) => c.option)) {
      plans.push(plan(`platform:${platform}`, 'platform', choices as { item: BasketItem; option: BasketOption }[],
        platform));
    }
  }
  plans.sort((a, b) => a.totalSen - b.totalSen || (a.kind === 'cheapest' ? -1 : 1));
  return { plans, unmatched };
}

// ---------------------------------------------------------------------------------------------- storage

const listeners = new Set<(items: BasketItem[]) => void>();
let memory: BasketItem[] | null = null;

async function load(): Promise<BasketItem[]> {
  if (memory) return memory;
  try {
    memory = JSON.parse((await AsyncStorage.getItem(STORAGE_KEY)) ?? '[]');
  } catch {
    memory = [];
  }
  return memory ?? [];
}

async function save(items: BasketItem[]): Promise<void> {
  memory = items;
  listeners.forEach((l) => l(items));
  await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(items)).catch(() => {});
}

/** Add an item, or replace its options when it is already in the basket. */
export async function putInBasket(item: Omit<BasketItem, 'addedAt' | 'checkedAt'>): Promise<void> {
  const items = await load();
  const now = new Date().toISOString();
  const existing = items.find((i) => i.id === item.id);
  const next = existing
    ? items.map((i) => (i.id === item.id ? { ...i, ...item, checkedAt: now } : i))
    : [{ ...item, addedAt: now, checkedAt: now }, ...items].slice(0, MAX_ITEMS);
  await save(next);
}

export async function removeFromBasket(id: string): Promise<void> {
  await save((await load()).filter((i) => i.id !== id));
}

export async function clearBasket(): Promise<void> {
  await save([]);
}

export function useBasket() {
  const [items, setItems] = useState<BasketItem[]>(memory ?? []);
  useEffect(() => {
    listeners.add(setItems);
    load().then(setItems);
    return () => {
      listeners.delete(setItems);
    };
  }, []);
  return { items, has: (id: string) => items.some((i) => i.id === id) };
}
