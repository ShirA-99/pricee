import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSyncExternalStore } from 'react';

/**
 * Where the Pricee backend lives. The build sets a default (EXPO_PUBLIC_API_URL, e.g. the PC's Wi-Fi
 * address for the Android APK); the shopper can change it in Settings, and the choice is kept on the
 * device so the same APK keeps working when the address changes.
 */
const KEY = 'pricee.server.v1';
export const DEFAULT_SERVER = normalizeServerUrl(process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000');

let current = DEFAULT_SERVER;
const listeners = new Set<(url: string) => void>();

/** Loaded once at start-up; API requests wait for it so the first call already uses the saved address. */
export const serverReady: Promise<void> = AsyncStorage.getItem(KEY)
  .then((saved) => {
    if (saved && saved !== current) {
      current = normalizeServerUrl(saved);
      listeners.forEach((l) => l(current));
    }
  })
  .catch(() => undefined);

export function getServerUrl(): string {
  return current;
}

/** Accepts '192.168.0.22:8000' or a full URL; adds http:// when no scheme is given, drops trailing slashes. */
export function normalizeServerUrl(input: string): string {
  const trimmed = input.trim().replace(/\/+$/, '');
  return /^https?:\/\//i.test(trimmed) ? trimmed : `http://${trimmed}`;
}

export function isValidServerUrl(input: string): boolean {
  try {
    const url = new URL(normalizeServerUrl(input));
    return (url.protocol === 'http:' || url.protocol === 'https:') && url.hostname.length > 0;
  } catch {
    return false;
  }
}

export async function setServerUrl(input: string | null): Promise<string> {
  current = input ? normalizeServerUrl(input) : DEFAULT_SERVER;
  if (input) await AsyncStorage.setItem(KEY, current);
  else await AsyncStorage.removeItem(KEY);
  listeners.forEach((l) => l(current));
  return current;
}

export function onServerChange(listener: (url: string) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** The current server address; components re-render (and refetch) when it changes. */
export function useServerUrl(): string {
  return useSyncExternalStore(onServerChange, getServerUrl, getServerUrl);
}
