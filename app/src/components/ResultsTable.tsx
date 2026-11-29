import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { formatRM } from '@/lib/money';
import { PLATFORMS } from '@/lib/platforms';
import type { ListingKey, ResultView } from '@/lib/ranking';
import type { SortOrder } from '@/lib/refine';
import { space, useColors } from '@/theme';

import { MatchBadge } from './MatchBadge';
import { PriceWarning } from './PriceWarning';
import { PlatformLogo } from './PlatformLogo';
import { RankBadge } from './ui';
import { t } from '@/i18n';

const COLUMNS = [
  { key: 'rank', label: 'Rank', flex: 0.6 },
  { key: 'platform', label: 'Product', flex: 2.4 },
  { key: 'item', label: 'Item (MYR)', flex: 1 },
  { key: 'discount', label: 'Discount', flex: 1 },
  { key: 'after', label: 'After discount', flex: 1.1 },
  { key: 'sst', label: 'SST', flex: 0.9 },
  { key: 'shipping', label: 'Shipping', flex: 1 },
  { key: 'total', label: 'True total', flex: 1.1 },
  { key: 'match', label: 'Match', flex: 1.6 },
] as const;

const MIN_WIDTH = 860;

/** Column headers that sort the table when pressed. */
const SORTABLE: Partial<Record<(typeof COLUMNS)[number]['key'], SortOrder>> = {
  rank: 'total', total: 'total', discount: 'discount', shipping: 'shipping', match: 'match',
};

/** Wide-screen ranked table; selecting a row shows its breakdown beside the table. */
export function ResultsTable({ results, selected, onSelect, sort, onSort }: {
  results: ResultView[];
  selected: ListingKey | undefined;
  onSelect: (key: ListingKey) => void;
  sort?: SortOrder;
  onSort?: (sort: SortOrder) => void;
}) {
  const c = useColors();
  // A horizontal ScrollView measures children with unlimited width, so long titles would stretch the table off
  // screen; give it the container's width (or the minimum, scrolling only when the screen really is narrower).
  const [width, setWidth] = useState(0);
  return (
    <View onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
    <ScrollView horizontal contentContainerStyle={styles.scroll}>
      <View
        style={[styles.table, { width: Math.max(width, MIN_WIDTH), borderColor: c.border, backgroundColor: c.surface }]}
        role="table">
        <View style={[styles.row, styles.header, { borderColor: c.border }]} role="row">
          {COLUMNS.map((col) => {
            const order = SORTABLE[col.key];
            if (!order || !onSort) {
              return (
                <Text key={col.key} role="columnheader" style={[styles.cell, styles.headerText, { flex: col.flex, color: c.text }]}>
                  {t(col.label)}
                </Text>
              );
            }
            const active = sort === order;
            return (
              <Pressable key={col.key} role="columnheader" onPress={() => onSort(order)} accessibilityRole="button"
                accessibilityLabel={t('Sort by {column}', { column: t(col.label) })} accessibilityState={{ selected: active }}
                style={[styles.cell, styles.sortHeader, { flex: col.flex }]}>
                <Text style={[styles.headerText, { color: active ? c.primary : c.text }]}>{t(col.label)}</Text>
                {active && col.key !== 'rank' && (
                  <Ionicons name={order === 'total' || order === 'shipping' ? 'arrow-up' : 'arrow-down'} size={12}
                    color={c.primary} aria-hidden />
                )}
              </Pressable>
            );
          })}
        </View>
        {results.map((r) => {
          const isSelected = r.key === selected;
          const reductions = r.cost.discountSen + r.cost.shopVoucherSen + r.cost.myVoucherSen;
          return (
            <Pressable
              key={r.key}
              role="row"
              accessibilityRole="button"
              accessibilityState={{ selected: isSelected }}
              accessibilityLabel={`Rank ${r.rank}, ${PLATFORMS[r.listing.platform].name}, true total ${formatRM(r.cost.totalSen)}`}
              accessibilityHint={t('Shows the cost breakdown')}
              onPress={() => onSelect(r.key)}
              style={({ pressed }) => [
                styles.row,
                { borderColor: c.border },
                (isSelected || pressed) && { backgroundColor: c.primarySoft },
                r.match.low_confidence && styles.dimmed,
              ]}>
              <View style={[styles.cell, styles.rankCell, { flex: 0.6 }]}><RankBadge rank={r.rank} size={26} /></View>
              <View style={[styles.cell, styles.product, { flex: 2.4 }]}>
                <PlatformLogo platform={r.listing.platform} size={18} />
                <Text style={[styles.small, { color: c.textMuted }]} numberOfLines={2}>
                  {r.listing.title}
                </Text>
              </View>
              <Money flex={1} sen={r.cost.itemSen} />
              <View style={[styles.cell, { flex: 1 }]}>
                <Text style={[styles.money, { color: reductions ? c.success : c.textMuted }]}>{formatRM(-reductions)}</Text>
                {r.cost.myVoucherSen > 0 && <Text style={[styles.small, { color: c.textMuted }]}>{t('incl. your voucher')}</Text>}
              </View>
              <Money flex={1.1} sen={r.cost.afterDiscountSen} />
              <Money flex={0.9} sen={r.cost.sstSen} />
              <View style={[styles.cell, { flex: 1 }]}>
                <Text style={[styles.money, { color: c.text }]}>{formatRM(r.cost.shippingSen)}</Text>
                {r.cost.shippingEstimated && <Text style={[styles.small, { color: c.textMuted }]}>{t('estimated')}</Text>}
              </View>
              <Text style={[styles.cell, styles.money, styles.total, { flex: 1.1, color: r.isBestDeal ? c.success : c.text }]}>
                {formatRM(r.cost.totalSen)}
              </Text>
              <View style={[styles.cell, { flex: 1.6 }]}>
                <MatchBadge match={r.match} isSource={r.isSource} />
                <PriceWarning match={r.match} compact />
              </View>
            </Pressable>
          );
        })}
      </View>
    </ScrollView>
    </View>
  );
}

function Money({ sen, flex, color }: { sen: number; flex: number; color?: string }) {
  const c = useColors();
  return <Text style={[styles.cell, styles.money, { flex, color: color ?? c.text }]}>{formatRM(sen)}</Text>;
}

const styles = StyleSheet.create({
  scroll: { flexGrow: 1 },
  table: { borderWidth: 1, borderRadius: 12, overflow: 'hidden' },
  product: { gap: 2, minWidth: 0 },
  row: { flexDirection: 'row', alignItems: 'center', borderBottomWidth: 1, paddingVertical: space.md, cursor: 'pointer' },
  header: { paddingVertical: space.sm },
  headerText: { fontSize: 13, fontWeight: '700' },
  sortHeader: { flexDirection: 'row', alignItems: 'center', gap: 3 },
  cell: { paddingHorizontal: space.sm, flexBasis: 0 },
  rankCell: { alignItems: 'center' },
  money: { fontSize: 14, fontVariant: ['tabular-nums'] },
  total: { fontWeight: '800', fontSize: 15 },
  small: { fontSize: 11 },
  dimmed: { opacity: 0.7 },
});
