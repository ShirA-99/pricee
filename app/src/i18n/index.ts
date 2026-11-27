import AsyncStorage from '@react-native-async-storage/async-storage';
import { getLocales } from 'expo-localization';
import { useSyncExternalStore } from 'react';

import { ms } from './ms';
import { zh } from './zh';

/** Pricee's interface languages: English, Bahasa Melayu and Simplified Chinese. */
export type Language = 'en' | 'ms' | 'zh';
export const LANGUAGES: { code: Language; label: string }[] = [
  { code: 'en', label: 'English' },
  { code: 'ms', label: 'Bahasa Melayu' },
  { code: 'zh', label: '中文' },
];

const STORAGE_KEY = 'pricee.lang.v1';
// English text is the key (gettext style): a missing translation shows the English, never a blank.
const DICTIONARIES: Record<Language, Record<string, string>> = { en: {}, ms, zh };

function deviceLanguage(): Language {
  const code = getLocales()[0]?.languageCode ?? 'en';
  return code === 'ms' ? 'ms' : code === 'zh' ? 'zh' : 'en';
}

let current: Language = deviceLanguage();
const listeners = new Set<() => void>();

AsyncStorage.getItem(STORAGE_KEY).then((saved) => {
  if (saved === 'en' || saved === 'ms' || saved === 'zh') setLanguage(saved, false);
}).catch(() => {});

export function getLanguage(): Language {
  return current;
}

export function setLanguage(language: Language, persist = true): void {
  if (language === current) return;
  current = language;
  listeners.forEach((l) => l());
  if (persist) AsyncStorage.setItem(STORAGE_KEY, language).catch(() => {});
}

/** Translate `text` (English) into the current language, filling `{name}` placeholders from `vars`. */
export function t(text: string, vars?: Record<string, string | number>): string {
  const translated = DICTIONARIES[current][text] ?? text;
  return vars ? translated.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? `{${k}}`)) : translated;
}

/** The current language; re-renders the caller when it changes. */
function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useLanguage(): Language {
  return useSyncExternalStore(subscribe, getLanguage, getLanguage);
}
