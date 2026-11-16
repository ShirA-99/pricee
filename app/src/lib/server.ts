import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSyncExternalStore } from 'react';
import { Platform } from 'react-native';

/**
 * Where the Pricee backend lives, and the access key it may ask for. The build sets a default address
 * (EXPO_PUBLIC_API_URL); the shopper can change both in Settings (e.g. to a tunnel address), and the
 * choice is kept on the device so the same APK keeps working when the address changes.
 */
const URL_KEY = 'pricee.server.v1';
const ACCESS_KEY = 'pricee.accesskey.v1';

/**
 * The exported web app is served by the backend itself (locally or through the tunnel), so it talks to
 * whatever address it was opened from (EXPO_PUBLIC_WEB_SAME_ORIGIN=1 in .env.production). The dev
 * server and the Android app use EXPO_PUBLIC_API_URL.
 */
function defaultServer(): string {
  if (Platform.OS === 'web' && process.env.EXPO_PUBLIC_WEB_SAME_ORIGIN === '1' && typeof window !== 'undefined') {
    return window.location.origin;
  }
  return normalizeServerUrl(process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000');
}

export const DEFAULT_SERVER = defaultServer();

let current = DEFAULT_SERVER;
let accessKey = '';
let version = 0; // bumps on every change, so screens can refetch
const listeners = new Set<() => void>();

function changed(): void {
  version += 1;
  listeners.forEach((l) => l());
}

/** Loaded once at start-up; API requests wait for it so the first call already uses the saved values. */
export const serverReady: Promise<void> = Promise.all([AsyncStorage.getItem(URL_KEY), AsyncStorage.getItem(ACCESS_KEY)])
  .then(([savedUrl, savedKey]) => {
    if (savedUrl) current = normalizeServerUrl(savedUrl);
    if (savedKey) accessKey = savedKey;
    if (savedUrl || savedKey) changed();
  })
  .catch(() => undefined);

export function getServerUrl(): string {
  return current;
}

export function getAccessKey(): string {
  return accessKey;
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

/** Save the address (null = back to the build's default) and the access key ('' = none). */
export async function setServer(input: string | null, key: string): Promise<string> {
  current = input ? normalizeServerUrl(input) : DEFAULT_SERVER;
  accessKey = key.trim();
  await (input ? AsyncStorage.setItem(URL_KEY, current) : AsyncStorage.removeItem(URL_KEY));
  await (accessKey ? AsyncStorage.setItem(ACCESS_KEY, accessKey) : AsyncStorage.removeItem(ACCESS_KEY));
  changed();
  return current;
}

export function onServerChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** The current server address; components re-render when it changes. */
export function useServerUrl(): string {
  return useSyncExternalStore(onServerChange, getServerUrl, getServerUrl);
}

/** Changes whenever the address or key changes; use it as an effect dependency to refetch. */
export function useServerVersion(): number {
  return useSyncExternalStore(onServerChange, () => version, () => version);
}
