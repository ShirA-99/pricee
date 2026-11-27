import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import type { MatchScore } from '@/api/types';
import { useColors } from '@/theme';
import { t } from '@/i18n';

/** "Too cheap" warning: priced far below the other strong matches, so possibly fake, used or another variant. */
export function PriceWarning({ match, compact = false }: { match: MatchScore; compact?: boolean }) {
  const c = useColors();
  if (!match.price_warning) return null;
  return (
    <View style={[styles.box, { backgroundColor: c.warningSoft }]} accessibilityRole="alert"
      accessibilityLabel={`Warning: ${match.price_warning}`}>
      <Ionicons name="warning-outline" size={13} color={c.warning} aria-hidden />
      <Text style={[styles.text, { color: c.warning }]} numberOfLines={compact ? 1 : 3}>
        {compact ? t('Too cheap? Check it') : match.price_warning}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: 'row', alignItems: 'flex-start', gap: 5, borderRadius: 8, paddingHorizontal: 8,
    paddingVertical: 5, alignSelf: 'flex-start' },
  text: { fontSize: 12, fontWeight: '600', flexShrink: 1 },
});
