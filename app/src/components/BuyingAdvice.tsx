import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import type { Advice } from '@/api/types';
import { Skeleton } from '@/components/motion';
import { useColors } from '@/theme';
import { t } from '@/i18n';

export function sourceLabel(source: string): string {
  return source === 'claude' ? t('AI summary by Claude')
    : source === 'local' ? t('AI summary by Qwen, on the Pricee server')
      : t('Summary from Pricee\'s rules');
}

/** Which listing to buy and why: worked out by Pricee's rules, optionally reworded by an AI writer. */
export function BuyingAdvice({ advice, pending }: { advice: Advice | null | undefined; pending: boolean }) {
  const c = useColors();
  if (!advice && !pending) return null;
  return (
    <View style={[styles.card, { backgroundColor: c.surface, borderColor: c.border }]}
      accessibilityRole="summary" accessibilityLabel={t('Buying advice')}>
      <View style={styles.head}>
        <Ionicons name="sparkles" size={16} color={c.primary} aria-hidden />
        <Text style={[styles.title, { color: c.text }]}>{t('Buying advice')}</Text>
      </View>
      {advice ? (
        <>
          <Text style={[styles.headline, { color: c.text }]}>{advice.headline}</Text>
          {advice.points.map((point) => (
            <View key={point} style={styles.point}>
              <Text style={[styles.bullet, { color: c.primary }]}>•</Text>
              <Text style={[styles.text, { color: c.textMuted }]}>{point}</Text>
            </View>
          ))}
          <Text style={[styles.source, { color: c.textMuted }]}>
            {sourceLabel(advice.source)}{pending ? ` · ${t('AI wording on its way…')}` : ''}
          </Text>
        </>
      ) : (
        <View style={styles.pending}>
          <Text style={[styles.text, { color: c.textMuted }]}>{t('Reading reviews and writing advice…')}</Text>
          <Skeleton style={styles.line} />
          <Skeleton style={[styles.line, { width: '70%' }]} />
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderWidth: 1, borderRadius: 16, padding: 14, gap: 8 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  title: { fontSize: 15, fontWeight: '800' },
  headline: { fontSize: 14, fontWeight: '700', lineHeight: 20 },
  point: { flexDirection: 'row', gap: 6 },
  bullet: { fontSize: 14, lineHeight: 19, fontWeight: '900' },
  text: { fontSize: 13, lineHeight: 19, flexShrink: 1 },
  source: { fontSize: 11, marginTop: 2 },
  pending: { gap: 8 },
  line: { height: 12, borderRadius: 6 },
});
