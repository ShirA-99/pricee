import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { Modal, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import { matchTier, type ResultView } from '@/lib/ranking';
import { compactCount, deliveryText } from '@/lib/refine';
import { radius, space, useColors } from '@/theme';

import { PlatformLogo } from './PlatformLogo';
import { Button } from './ui';

type Row = {
  label: string;
  value: (r: ResultView) => string;
  /** Lower or higher is better; the best value in the row is highlighted. */
  score?: (r: ResultView) => number | null;
  better?: 'low' | 'high';
};

const ROWS: Row[] = [
  { label: 'True total', value: (r) => formatRM(r.cost.totalSen), score: (r) => r.cost.totalSen, better: 'low' },
  { label: 'Item after discounts', value: (r) => formatRM(r.cost.afterDiscountSen) },
  { label: 'Shipping', value: (r) => `${formatRM(r.cost.shippingSen)}${r.cost.shippingEstimated ? ' (est.)' : ''}`,
    score: (r) => r.cost.shippingSen, better: 'low' },
  { label: 'SST (8%)', value: (r) => formatRM(r.cost.sstSen) },
  { label: 'Delivery', value: (r) => deliveryText(r.listing.delivery_min_days, r.listing.delivery_max_days) ?? '–',
    score: (r) => r.listing.delivery_max_days ?? null, better: 'low' },
  { label: 'Ships from', value: (r) => r.listing.ships_from ?? '–' },
  { label: 'Rating', value: (r) => (r.listing.rating ? `★ ${r.listing.rating.toFixed(1)}${r.listing.rating_count
    ? ` (${compactCount(r.listing.rating_count)})` : ''}` : '–'), score: (r) => r.listing.rating ?? null, better: 'high' },
  { label: 'Sold', value: (r) => (r.listing.sold_count ? compactCount(r.listing.sold_count) : '–'),
    score: (r) => r.listing.sold_count ?? null, better: 'high' },
  { label: 'Store', value: (r) => r.listing.official_store ?? r.listing.seller ?? '–' },
  { label: 'Match', value: (r) => (r.isSource ? 'Your product'
    : `${{ strong: 'Strong', possible: 'Possible', low: 'Low' }[matchTier(r.match)]} · ${Math.round(r.match.confidence * 100)}%`),
    score: (r) => (r.isSource ? 1 : r.match.confidence), better: 'high' },
];

function bestIndex(row: Row, items: ResultView[]): number | null {
  if (!row.score) return null;
  const scores = items.map(row.score);
  const known = scores.filter((s): s is number => s !== null);
  if (known.length < 2 || new Set(known).size === 1) return null; // nothing to tell apart
  const target = row.better === 'high' ? Math.max(...known) : Math.min(...known);
  return scores.indexOf(target);
}

/** Up to three results side by side; the best value in each row is highlighted (with an icon, not only colour). */
export function CompareSheet({ items, visible, onClose, onRemove }: {
  items: ResultView[];
  visible: boolean;
  onClose: () => void;
  onRemove: (key: string) => void;
}) {
  const c = useColors();
  const { width } = useWindowDimensions();
  const column = Math.max(200, Math.min(300, (Math.min(width, 1100) - 200) / Math.max(items.length, 1)));
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <View style={[styles.backdrop, { backgroundColor: 'rgba(0,0,0,0.45)' }]}>
        <View style={[styles.sheet, { backgroundColor: c.surface }]} accessibilityViewIsModal>
          <View style={[styles.head, { borderColor: c.border }]}>
            <Text role="heading" style={[styles.title, { color: c.text }]}>Compare side by side</Text>
            <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel="Close" hitSlop={10}>
              <Ionicons name="close" size={24} color={c.text} />
            </Pressable>
          </View>
          <ScrollView>
            <ScrollView horizontal contentContainerStyle={styles.grid}>
              <View style={styles.labels}>
                <View style={styles.headerCell} />
                {ROWS.map((row) => (
                  <Text key={row.label} style={[styles.label, styles.cell, { color: c.textMuted }]}>{row.label}</Text>
                ))}
              </View>
              {items.map((item, col) => (
                <View key={item.key} style={[styles.column, { width: column, borderColor: c.border }]}>
                  <View style={styles.headerCell}>
                    <Pressable onPress={() => onRemove(item.key)} accessibilityRole="button" hitSlop={8}
                      accessibilityLabel="Remove from comparison" style={styles.remove}>
                      <Ionicons name="close-circle" size={20} color={c.textMuted} />
                    </Pressable>
                    <View style={[styles.thumb, { backgroundColor: '#FFFFFF' }]}>
                      {item.listing.image_url && (
                        <Image source={item.listing.image_url} contentFit="contain" style={styles.image}
                          accessibilityLabel="" />
                      )}
                    </View>
                    <PlatformLogo platform={item.listing.platform} size={14} />
                    <Text style={[styles.itemTitle, { color: c.text }]} numberOfLines={3}>{item.listing.title}</Text>
                  </View>
                  {ROWS.map((row) => {
                    const best = bestIndex(row, items) === col;
                    return (
                      <View key={row.label} style={[styles.cell, styles.valueCell, best && { backgroundColor: c.primarySoft }]}>
                        {best && <Ionicons name="checkmark-circle" size={14} color={c.success} aria-label="Best" />}
                        <Text style={[styles.value, { color: best ? c.success : c.text },
                          row.label === 'True total' && styles.total]} numberOfLines={2}>{row.value(item)}</Text>
                      </View>
                    );
                  })}
                  <View style={styles.buy}>
                    <Button size="sm" variant={item.isBestDeal ? 'success' : 'outline'} icon="open-outline"
                      label={`Buy on ${PLATFORMS[item.listing.platform].name}`}
                      onPress={() => openListing(item.listing.platform, item.listing.product_url)} />
                  </View>
                </View>
              ))}
            </ScrollView>
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

/** The sticky tray that collects results to compare. */
export function CompareTray({ items, onOpen, onClear }: {
  items: ResultView[];
  onOpen: () => void;
  onClear: () => void;
}) {
  const c = useColors();
  if (!items.length) return null;
  return (
    <View style={styles.trayWrap} pointerEvents="box-none">
    <View style={[styles.tray, { backgroundColor: c.surface, borderColor: c.border }]} accessibilityRole="toolbar">
      <View style={styles.trayThumbs}>
        {items.map((item) => (
          <View key={item.key} style={[styles.trayThumb, { borderColor: c.border, backgroundColor: '#FFFFFF' }]}>
            {item.listing.image_url && <Image source={item.listing.image_url} contentFit="contain" style={styles.image}
              accessibilityLabel="" />}
          </View>
        ))}
      </View>
      <Text style={[styles.trayText, { color: c.text }]}>
        {items.length === 1 ? 'Pick one or two more to compare' : `${items.length} selected`}
      </Text>
      <Button size="sm" variant="ghost" label="Clear" onPress={onClear} />
      <Button size="sm" label={`Compare ${items.length}`} icon="git-compare-outline" onPress={onOpen}
        disabled={items.length < 2} />
    </View>
    </View>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: space.md },
  sheet: { width: '100%', maxWidth: 1100, maxHeight: '92%', borderRadius: radius.xl, overflow: 'hidden' },
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', padding: space.lg,
    borderBottomWidth: 1 },
  title: { fontSize: 18, fontWeight: '900' },
  grid: { padding: space.lg, gap: space.sm },
  labels: { width: 130 },
  column: { borderLeftWidth: 1, paddingHorizontal: space.sm },
  headerCell: { height: 190, gap: 6, paddingBottom: space.sm },
  remove: { position: 'absolute', right: 0, top: 0, zIndex: 1 },
  thumb: { width: '100%', height: 100, borderRadius: radius.md, overflow: 'hidden' },
  image: { width: '100%', height: '100%' },
  itemTitle: { fontSize: 12, lineHeight: 16 },
  cell: { minHeight: 40, justifyContent: 'center', paddingVertical: 6 },
  valueCell: { flexDirection: 'row', alignItems: 'center', gap: 5, borderRadius: radius.sm, paddingHorizontal: 6 },
  label: { fontSize: 12, fontWeight: '700' },
  value: { fontSize: 13, flexShrink: 1 },
  total: { fontSize: 16, fontWeight: '900' },
  buy: { paddingVertical: space.md },
  trayWrap: { position: 'absolute', left: space.md, right: space.md, bottom: space.md, alignItems: 'center' },
  tray: { width: '100%', maxWidth: 720, flexDirection: 'row', alignItems: 'center', gap: space.sm, padding: space.sm, borderWidth: 1,
    borderRadius: radius.pill, shadowColor: '#000', shadowOpacity: 0.18, shadowRadius: 18,
    shadowOffset: { width: 0, height: 6 }, elevation: 8 },
  trayThumbs: { flexDirection: 'row', gap: 4 },
  trayThumb: { width: 36, height: 36, borderRadius: 18, borderWidth: 1, overflow: 'hidden' },
  trayText: { flex: 1, fontSize: 13, fontWeight: '700' },
});
