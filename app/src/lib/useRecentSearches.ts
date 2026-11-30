import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import type { InputType, PlatformId } from '@/api/types';

const STORAGE_KEY = 'pricee.recent.v1';
const MAX_ENTRIES = 20;

/** A finished comparison, remembered on this device only (no account). */
export interface RecentSearch {
  id: string; // job id
  inputType: InputType;
  title: string;
  url?: string; // link searches can be compared again
  query?: string; // name searches can be run again
  product?: string; // '<platform>:<product id>': 'Popular to compare' products can be compared again
  imageUrl?: string | null;
  best?: { platform: PlatformId; totalSen: number; title: string };
  savingSen?: number;
  platformsCompared: number;
  at: string;
}

const listeners = new Set<(items: RecentSearch[]) => void>();
let memory: RecentSearch[] | null = null;

async function load(): Promise<RecentSearch[]> {
  if (memory) return memory;
  try {
    memory = JSON.parse((await AsyncStorage.getItem(STORAGE_KEY)) ?? '[]');
  } catch {
    memory = [];
  }
  return memory ?? [];
}

async function save(items: RecentSearch[]): Promise<void> {
  memory = items;
  listeners.forEach((l) => l(items));
  await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(items)).catch(() => {});
}

export async function rememberSearch(entry: RecentSearch): Promise<void> {
  const items = await load();
  if (items.some((i) => i.id === entry.id)) return;
  // the same product searched again replaces its older entry
  const others = items.filter((i) => !(i.title === entry.title && i.inputType === entry.inputType));
  await save([entry, ...others].slice(0, MAX_ENTRIES));
}

export function useRecentSearches() {
  const [items, setItems] = useState<RecentSearch[]>(memory ?? []);
  useEffect(() => {
    listeners.add(setItems);
    load().then(setItems);
    return () => { listeners.delete(setItems); };
  }, []);
  const remove = useCallback(async (id: string) => save((await load()).filter((i) => i.id !== id)), []);
  const clear = useCallback(() => save([]), []);
  return { items, remove, clear };
}
