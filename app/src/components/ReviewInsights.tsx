import { StyleSheet, Text, View } from 'react-native';

import type { ReviewInsight } from '@/api/types';
import { sourceLabel } from '@/components/BuyingAdvice';
import { useColors } from '@/theme';
import { t } from '@/i18n';

/** What shoppers say about one listing: star bars (when the marketplace shows them), summary, praise, complaints. */
export function ReviewInsights({ insight }: { insight: ReviewInsight }) {
  const c = useColors();
  const total = Object.values(insight.distribution).reduce<number>((a, b) => a + (b ?? 0), 0);
  return (
    <View style={[styles.box, { backgroundColor: c.surfaceMuted, borderColor: c.border }]}
      accessibilityLabel={`Review insights: ${insight.summary}`}>
      <Text style={[styles.title, { color: c.text }]}>{t('Review insights')}</Text>
      {total > 0 && (
        <View style={styles.bars} accessibilityElementsHidden>
          {[5, 4, 3, 2, 1].map((star) => {
            const n = insight.distribution[star] ?? 0;
            return (
              <View key={star} style={styles.barRow}>
                <Text style={[styles.star, { color: c.textMuted }]}>{star}★</Text>
                <View style={[styles.track, { backgroundColor: c.border }]}>
                  <View style={[styles.fill, { width: `${(100 * n) / total}%`, backgroundColor: star >= 4 ? c.success : star === 3 ? c.warning : c.danger }]} />
                </View>
                <Text style={[styles.count, { color: c.textMuted }]}>{n}</Text>
              </View>
            );
          })}
        </View>
      )}
      <Text style={[styles.summary, { color: c.text }]}>{insight.summary}</Text>
      {(insight.pros.length > 0 || insight.cons.length > 0) && (
        <View style={styles.chips}>
          {insight.pros.map((p) => (
            <Text key={`+${p}`} style={[styles.chip, { backgroundColor: c.primarySoft, color: c.primary }]}>+ {p}</Text>
          ))}
          {insight.cons.map((p) => (
            <Text key={`-${p}`} style={[styles.chip, { backgroundColor: c.warningSoft, color: c.warning }]}>− {p}</Text>
          ))}
        </View>
      )}
      <Text style={[styles.source, { color: c.textMuted }]}>
        {sourceLabel(insight.source)}{insight.sample_size ? ` · ${t('{n} recent reviews read', { n: insight.sample_size })}` : ''}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { borderWidth: 1, borderRadius: 12, padding: 10, gap: 6, marginTop: 6 },
  title: { fontSize: 13, fontWeight: '800' },
  bars: { gap: 3 },
  barRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  star: { fontSize: 11, width: 22 },
  track: { flex: 1, height: 6, borderRadius: 3, overflow: 'hidden' },
  fill: { height: 6, borderRadius: 3 },
  count: { fontSize: 11, width: 34, textAlign: 'right' },
  summary: { fontSize: 13, lineHeight: 18 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 5 },
  chip: { fontSize: 11, fontWeight: '700', paddingHorizontal: 7, paddingVertical: 3, borderRadius: 999, overflow: 'hidden' },
  source: { fontSize: 10 },
});
