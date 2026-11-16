import type { ReactNode } from 'react';
import { Platform, RefreshControl, ScrollView, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { MAX_WIDTH, space, useColors } from '@/theme';

import { Footer } from './Footer';

/** A scrolling page: centred content at the storefront width, then the footer. Phones can pull to refresh. */
export function Page({ children, contentStyle, full = false, onRefresh, refreshing = false }: {
  children: ReactNode;
  contentStyle?: StyleProp<ViewStyle>;
  full?: boolean; // let children span the full width (e.g. a hero band)
  onRefresh?: () => void;
  refreshing?: boolean;
}) {
  const c = useColors();
  return (
    <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.scroll}
      refreshControl={onRefresh && Platform.OS !== 'web'
        ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} colors={[c.primary]} tintColor={c.primary} />
        : undefined}>
      <View style={[full ? styles.full : styles.content, contentStyle]}>{children}</View>
      <Footer />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flexGrow: 1 },
  // flexGrow keeps the footer at the bottom of short pages
  content: { width: '100%', maxWidth: MAX_WIDTH, alignSelf: 'center', paddingHorizontal: space.lg,
    paddingTop: space.xl, gap: space.xl, flexGrow: 1 },
  full: { width: '100%', gap: space.xl, flexGrow: 1 },
});
