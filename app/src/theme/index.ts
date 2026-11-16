import { useColorScheme } from 'react-native';

const light = {
  background: '#F6F7FB',
  surface: '#FFFFFF',
  surfaceMuted: '#F1F2F8',
  border: '#E4E6EF',
  text: '#14152A',
  textMuted: '#5D6178',
  primary: '#5B4BE8',
  primarySoft: '#ECEAFD',
  onPrimary: '#FFFFFF',
  success: '#157A3C',
  successSoft: '#E7F6EC',
  warning: '#8A5300',
  warningSoft: '#FFF4DF',
  danger: '#B42318',
  dangerSoft: '#FDECEA',
};

export type ThemeColors = typeof light;

const dark: ThemeColors = {
  background: '#0F1020',
  surface: '#191A2E',
  surfaceMuted: '#22243A',
  border: '#2E3150',
  text: '#F2F3FA',
  textMuted: '#A5A9C2',
  primary: '#8F84FF',
  primarySoft: '#2A2752',
  onPrimary: '#0F1020',
  success: '#4ADE80',
  successSoft: '#163323',
  warning: '#FBBF24',
  warningSoft: '#3A2D10',
  danger: '#F87171',
  dangerSoft: '#3B1A1A',
};

export function useColors(): ThemeColors {
  return useColorScheme() === 'dark' ? dark : light;
}

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 };
export const radius = { sm: 8, md: 12, lg: 16, pill: 999 };

/** Two-column results layout from this width up; below it, cards are stacked (NFR: 360–1440 px). */
export const WIDE_BREAKPOINT = 960;
