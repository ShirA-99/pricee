import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Platform, useColorScheme, type ViewStyle } from 'react-native';

import { useLanguage } from '@/i18n';

// Emerald storefront palette (green accent, forest-green hero/footer), light and dark.
const light = {
  background: '#F5F7F6',
  surface: '#FFFFFF',
  surfaceMuted: '#F0F4F1',
  border: '#E2E8E4',
  text: '#0F1A14',
  textMuted: '#56665D',
  primary: '#16A34A',
  primaryHover: '#15803D',
  primarySoft: '#E8F7EE',
  onPrimary: '#FFFFFF',
  forest: '#0B3B2E',
  onForest: '#E7F5EC',
  onForestMuted: '#A8C7B5',
  success: '#15803D',
  successSoft: '#DCFCE7',
  warning: '#92400E',
  warningSoft: '#FEF3C7',
  danger: '#B42318',
  dangerSoft: '#FDECEA',
  sale: '#E11D48', // savings badges, as the reference's red "sale" tags
  shadow: 'rgba(15, 26, 20, 0.08)',
  shadowStrong: 'rgba(15, 26, 20, 0.16)',
};

export type ThemeColors = typeof light;

const dark: ThemeColors = {
  background: '#0A120E',
  surface: '#111C17',
  surfaceMuted: '#172520',
  border: '#22352C',
  text: '#EAF3EE',
  textMuted: '#9AB1A4',
  primary: '#22C55E',
  primaryHover: '#16A34A',
  primarySoft: '#12291D',
  onPrimary: '#04220F',
  forest: '#071F18',
  onForest: '#E7F5EC',
  onForestMuted: '#8FB09D',
  success: '#4ADE80',
  successSoft: '#12291D',
  warning: '#FBBF24',
  warningSoft: '#3A2D10',
  danger: '#F87171',
  dangerSoft: '#3B1A1A',
  sale: '#FB7185',
  shadow: 'rgba(0, 0, 0, 0.35)',
  shadowStrong: 'rgba(0, 0, 0, 0.55)',
};

export type ThemePreference = 'system' | 'light' | 'dark';
type Scheme = 'light' | 'dark';

const STORAGE_KEY = 'pricee.theme.v1';

const ThemeContext = createContext<{
  preference: ThemePreference;
  scheme: Scheme;
  setPreference: (p: ThemePreference) => void;
}>({ preference: 'system', scheme: 'light', setPreference: () => {} });

/** Light / dark / follow the system, remembered on this device. */
export function ThemePreferenceProvider({ children }: { children: ReactNode }) {
  const system = useColorScheme() === 'dark' ? 'dark' : 'light';
  const [preference, setPref] = useState<ThemePreference>('system');

  useEffect(() => {
    AsyncStorage.getItem(STORAGE_KEY)
      .then((v) => (v === 'light' || v === 'dark' || v === 'system') && setPref(v))
      .catch(() => {});
  }, []);

  const setPreference = useCallback((p: ThemePreference) => {
    setPref(p);
    AsyncStorage.setItem(STORAGE_KEY, p).catch(() => {});
  }, []);

  const value = useMemo(
    () => ({ preference, scheme: (preference === 'system' ? system : preference) as Scheme, setPreference }),
    [preference, system, setPreference],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useThemePreference() {
  return useContext(ThemeContext);
}

export function useScheme(): Scheme {
  return useContext(ThemeContext).scheme;
}

export function useColors(): ThemeColors {
  useLanguage(); // nearly every component reads colours, so this re-renders them in the new language in place
  return useScheme() === 'dark' ? dark : light;
}

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 };
export const radius = { sm: 8, md: 12, lg: 16, xl: 24, pill: 999 };

/**
 * Equal-height cards in a grid row. Web only: browsers ignore a percentage height inside an auto-height parent,
 * but Android resolves it against the scrolling page, stretching each card to about a screen tall.
 */
export const fillHeight: ViewStyle = Platform.OS === 'web' ? { height: '100%' } : {};
export const font = { hero: 40, h1: 28, h2: 22, h3: 18, body: 15, small: 13, tiny: 11 };

/** Content max width, like the reference's centred storefront. */
export const MAX_WIDTH = 1240;
/** Two-column layouts from this width up; below it, content stacks (NFR: 360–1440 px). */
export const WIDE_BREAKPOINT = 960;

/** Soft card shadow; `strong` for hover/raised states. */
export function shadow(c: ThemeColors, strong = false): ViewStyle {
  if (Platform.OS === 'web') {
    return { boxShadow: strong ? `0 12px 28px ${c.shadowStrong}` : `0 2px 10px ${c.shadow}` } as ViewStyle;
  }
  return { shadowColor: '#000', shadowOpacity: strong ? 0.16 : 0.07, shadowRadius: strong ? 16 : 8,
    shadowOffset: { width: 0, height: strong ? 8 : 2 }, elevation: strong ? 8 : 2 };
}
