import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import type { MatchScore } from '@/api/types';
import { radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

/** The matcher's components and their weights (backend config MatchWeights). */
const COMPONENTS: { key: 'image' | 'title' | 'specification' | 'brand_model'; label: string; weight: number }[] = [
  { key: 'image', label: 'Photo', weight: 40 },
  { key: 'title', label: 'Title', weight: 30 },
  { key: 'specification', label: 'Specs', weight: 20 },
  { key: 'brand_model', label: 'Brand / model', weight: 10 },
];

function pct(value: number): string {
  return `${Math.round(value * 100)}%`;
}

/** How the rules moved the score (they override the weighted mix, see backend scorer.rule_settings). */
function ruleNote(reasons: string[]): string | null {
  if (reasons.some((r) => r.startsWith('Different'))) {
    return 'A different model code or size keeps this below a possible match, whatever the other parts say.';
  }
  if (reasons.some((r) => r.startsWith('Same model code'))) {
    return 'The model codes match, which makes this at least a strong match even when photos differ.';
  }
  return null;
}

/** "Why this match": each component as a meter with its weight, then the rule outcomes in words. */
export function WhyMatch({ match, isSource }: { match: MatchScore; isSource?: boolean }) {
  const c = useColors();
  if (isSource) {
    return <Text style={[styles.note, { color: c.textMuted }]}>{t('This is the product you started from.')}</Text>;
  }
  const used = COMPONENTS.filter((k) => match[k.key] !== null);
  const totalWeight = used.reduce((sum, k) => sum + k.weight, 0) || 1;
  return (
    <View style={styles.wrap} accessibilityLabel={`Match ${pct(match.confidence)}`}>
      <Text style={[styles.heading, { color: c.text }]}>
        Match {pct(match.confidence)}
        <Text style={[styles.note, { color: c.textMuted }]}>
          {'  '}{match.strong ? 'strong' : match.low_confidence ? 'low' : 'possible'}
        </Text>
      </Text>
      {COMPONENTS.map((k) => {
        const value = match[k.key];
        const share = value === null ? null : Math.round((k.weight / totalWeight) * 100);
        return (
          <View key={k.key} style={styles.row} accessibilityLabel={value === null ? `${t(k.label)}: ${t('not available')}`
            : `${k.label}: ${pct(value)}, ${share}% of the score`}>
            <Text style={[styles.label, { color: c.text }]}>{t(k.label)}</Text>
            <View style={[styles.track, { backgroundColor: c.primarySoft }]}>
              {value !== null && (
                <View style={[styles.fill, { backgroundColor: c.primary, width: `${Math.max(2, value * 100)}%` }]} />
              )}
            </View>
            <Text style={[styles.value, { color: value === null ? c.textMuted : c.text }]}>
              {value === null ? 'n/a' : pct(value)}
            </Text>
            <Text style={[styles.weight, { color: c.textMuted }]}>{share === null ? '' : `×${share}%`}</Text>
          </View>
        );
      })}
      {used.length < COMPONENTS.length && (
        <Text style={[styles.note, { color: c.textMuted }]}>
          {t("n/a parts weren't available for this listing, so the others count for more.")}
        </Text>
      )}
      {ruleNote(match.reasons ?? []) && (
        <Text style={[styles.note, { color: c.textMuted }]}>{ruleNote(match.reasons ?? [])}</Text>
      )}
      {(match.reasons ?? []).map((reason) => {
        const good = reason.startsWith('Same');
        return (
          <View key={reason} style={styles.reason}>
            <Ionicons name={good ? 'checkmark-circle' : 'alert-circle'} size={15}
              color={good ? c.success : c.warning} aria-hidden />
            <Text style={[styles.reasonText, { color: c.text }]}>{reason}</Text>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  heading: { fontSize: 13, fontWeight: '800' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  label: { width: 84, fontSize: 12 },
  track: { flex: 1, height: 8, borderRadius: radius.pill, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: radius.pill },
  value: { width: 34, fontSize: 12, fontWeight: '700', textAlign: 'right', fontVariant: ['tabular-nums'] },
  weight: { width: 36, fontSize: 11, textAlign: 'right' },
  note: { fontSize: 11, lineHeight: 15 },
  reason: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  reasonText: { fontSize: 12, flex: 1 },
});
