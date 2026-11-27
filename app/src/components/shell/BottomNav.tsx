import { Ionicons } from '@expo/vector-icons';
import { router, usePathname } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { space, useColors } from '@/theme';

import type { IconName } from '../ui';
import { t } from '@/i18n';

const TABS: { label: string; href: string; icon: IconName; activeIcon: IconName }[] = [
  { label: 'Compare', href: '/', icon: 'search-outline', activeIcon: 'search' },
  { label: 'Recent', href: '/recent', icon: 'time-outline', activeIcon: 'time' },
  { label: 'Basket', href: '/basket', icon: 'basket-outline', activeIcon: 'basket' },
  { label: 'How it works', href: '/about', icon: 'information-circle-outline', activeIcon: 'information-circle' },
  { label: 'Settings', href: '/settings', icon: 'settings-outline', activeIcon: 'settings' },
];

/** Phone navigation (narrow web and Android). */
export function BottomNav() {
  const c = useColors();
  const path = usePathname();
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.bar, { backgroundColor: c.surface, borderColor: c.border, paddingBottom: insets.bottom }]}>
      {TABS.map((tab) => {
        const active = tab.href === '/' ? path === '/' || path.startsWith('/results') : path === tab.href;
        return (
          <Pressable
            key={tab.href}
            accessibilityRole="tab"
            accessibilityState={{ selected: active }}
            onPress={() => router.navigate(tab.href as never)}
            style={styles.tab}>
            <Ionicons name={active ? tab.activeIcon : tab.icon} size={22} color={active ? c.primary : c.textMuted} />
            <Text style={[styles.label, { color: active ? c.primary : c.textMuted }]}>{t(tab.label)}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', borderTopWidth: 1 },
  tab: { flex: 1, alignItems: 'center', paddingVertical: space.sm, gap: 2 },
  label: { fontSize: 11, fontWeight: '700' },
});
