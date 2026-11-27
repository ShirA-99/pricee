import { StyleSheet, Text, View } from 'react-native';

import type { PricePoint } from '@/lib/useWatchlist';
import { formatRM } from '@/lib/money';
import { space, useColors } from '@/theme';
import { t } from '@/i18n';

/**
 * A small column chart of the best true total at each check (oldest left), drawn with plain views so it
 * needs no native chart library. One series, so no legend; the newest column is the accent, older ones are
 * a lighter step of the same hue; values are in the accessible label and the summary text beside it.
 */
export function PriceHistory({ points, height = 44 }: { points: PricePoint[]; height?: number }) {
  const c = useColors();
  if (points.length < 2) {
    return (
      <Text style={[styles.empty, { color: c.textMuted }]}>
        {points.length ? t('Check again later to start a price history.') : t('No checks yet.')}
      </Text>
    );
  }
  const shown = points.slice(-20);
  const values = shown.map((p) => p.totalSen);
  const max = Math.max(...values);
  const min = Math.min(...values);
  const span = Math.max(max - min, max * 0.05, 1); // a flat history still shows as level columns
  const floor = Math.max(0, min - span * 0.6);
  return (
    <View accessibilityRole="image"
      accessibilityLabel={`Price history, ${shown.length} checks: from ${formatRM(values[0])} to ${formatRM(values[values.length - 1])}, lowest ${formatRM(min)}`}>
      <View style={[styles.chart, { height }]}>
        {shown.map((p, i) => {
          const last = i === shown.length - 1;
          const h = Math.max(3, ((p.totalSen - floor) / (max - floor || 1)) * height);
          return (
            <View key={`${p.at}-${i}`} style={[styles.bar, { height: h,
              backgroundColor: last ? c.primary : p.totalSen === min ? c.success : c.primarySoft }]} />
          );
        })}
      </View>
      <View style={styles.axis}>
        <Text style={[styles.tick, { color: c.textMuted }]}>{new Date(shown[0].at).toLocaleDateString()}</Text>
        <Text style={[styles.tick, { color: c.textMuted }]}>{t('now')}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  chart: { flexDirection: 'row', alignItems: 'flex-end', gap: 2 },
  bar: { flex: 1, maxWidth: 14, borderTopLeftRadius: 3, borderTopRightRadius: 3 },
  axis: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 2 },
  tick: { fontSize: 10 },
  empty: { fontSize: 12, fontStyle: 'italic', paddingVertical: space.xs },
});
