import { Ionicons } from '@expo/vector-icons';
import { router, usePathname } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { CATEGORIES } from '@/lib/categories';
import { MAX_WIDTH, space, useColors, useThemePreference, WIDE_BREAKPOINT, type ThemePreference } from '@/theme';

import type { IconName } from '../ui';

import { Logo } from './Logo';
import { SearchBar } from './SearchBar';
import { t } from '@/i18n';

const THEME_CYCLE: Record<ThemePreference, { next: ThemePreference; icon: IconName; label: string }> = {
  system: { next: 'light', icon: 'contrast-outline', label: 'Theme: system' },
  light: { next: 'dark', icon: 'sunny-outline', label: 'Theme: light' },
  dark: { next: 'system', icon: 'moon-outline', label: 'Theme: dark' },
};

function IconButton({ icon, label, onPress }: { icon: IconName; label: string; onPress: () => void }) {
  const c = useColors();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      style={({ pressed }) => [styles.iconButton, { backgroundColor: pressed ? c.primarySoft : c.surfaceMuted }]}>
      <Ionicons name={icon} size={20} color={c.text} />
    </Pressable>
  );
}

function NavLink({ label, icon, href, active }: { label: string; icon: IconName; href: string; active?: boolean }) {
  const c = useColors();
  const [hovered, setHovered] = useState(false);
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push(href as never)}
      onHoverIn={() => setHovered(true)}
      onHoverOut={() => setHovered(false)}
      style={({ pressed }) => [
        styles.navLink, (hovered || pressed || active) && { backgroundColor: c.primarySoft }]}>
      <Ionicons name={icon} size={16} color={active ? c.primary : c.textMuted} aria-hidden />
      <Text style={[styles.navText, { color: active ? c.primary : c.text }]}>{label}</Text>
    </Pressable>
  );
}

/** Storefront header: logo, the big search bar, help and theme; category nav underneath. */
export function Header() {
  const c = useColors();
  const { preference, setPreference } = useThemePreference();
  const wide = useWindowDimensions().width >= WIDE_BREAKPOINT;
  const path = usePathname();
  const theme = THEME_CYCLE[preference];

  const actions = (
    <View style={styles.actions}>
      <IconButton icon="help-circle-outline" label={t('How it works')} onPress={() => router.push('/about')} />
      <IconButton icon={theme.icon} label={t(theme.label)} onPress={() => setPreference(theme.next)} />
      {wide && <IconButton icon="settings-outline" label={t('Settings')} onPress={() => router.push('/settings')} />}
    </View>
  );

  return (
    <View style={[styles.header, { backgroundColor: c.surface, borderColor: c.border }]}>
      <View style={styles.inner}>
        {wide ? (
          <View style={styles.topRow}>
            <Logo />
            <View style={styles.searchWide}><SearchBar /></View>
            {actions}
          </View>
        ) : (
          <View style={styles.narrowTop}>
            <View style={styles.topRow}>
              <Logo />
              <View style={styles.spacer} />
              {actions}
            </View>
            <SearchBar />
          </View>
        )}
      </View>
      <View style={[styles.navBar, { borderColor: c.border }]}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={[styles.inner, styles.nav]}>
          {CATEGORIES.map((cat) => (
            <NavLink key={cat.id} label={t(cat.label)} icon={cat.icon} href={`/?category=${cat.id}`} />
          ))}
          {wide && <View style={styles.spacer} />}
          {wide && <NavLink label={t('Recent searches')} icon="time-outline" href="/recent" active={path === '/recent'} />}
          {wide && <NavLink label={t('Basket')} icon="basket-outline" href="/basket" active={path === '/basket'} />}
          {wide && <NavLink label={t('How it works')} icon="information-circle-outline" href="/about" active={path === '/about'} />}
        </ScrollView>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  header: { borderBottomWidth: 1, zIndex: 10 },
  inner: { width: '100%', maxWidth: MAX_WIDTH, alignSelf: 'center', paddingHorizontal: space.lg },
  topRow: { flexDirection: 'row', alignItems: 'center', gap: space.lg, paddingVertical: space.md },
  narrowTop: { paddingBottom: space.md },
  searchWide: { flex: 1, maxWidth: 720 },
  spacer: { flex: 1 },
  actions: { flexDirection: 'row', gap: space.sm },
  iconButton: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  navBar: { borderTopWidth: 1 },
  nav: { flexDirection: 'row', alignItems: 'center', gap: space.xs, paddingVertical: 6, flexGrow: 1 },
  navLink: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: space.md, paddingVertical: 8,
    borderRadius: 999 },
  navText: { fontSize: 14, fontWeight: '600' },
});
