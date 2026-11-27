import { Ionicons } from '@expo/vector-icons';
import { Link } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';

import { useColors } from '@/theme';
import { t } from '@/i18n';

/** Pricee mark: a price tag in a green tile plus the wordmark. */
export function Logo({ inverse = false, compact = false }: { inverse?: boolean; compact?: boolean }) {
  const c = useColors();
  return (
    <Link href="/" accessibilityLabel={t('Pricee home')} style={styles.link}>
      <View style={styles.row}>
        <View style={[styles.mark, { backgroundColor: inverse ? '#FFFFFF' : c.primary }]}>
          <Ionicons name="pricetag" size={18} color={inverse ? c.primary : '#FFFFFF'} aria-hidden />
        </View>
        {!compact && <Text style={[styles.word, { color: inverse ? '#FFFFFF' : c.text }]}>{t('Pricee')}</Text>}
      </View>
    </Link>
  );
}

const styles = StyleSheet.create({
  link: { textDecorationLine: 'none' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  mark: { width: 34, height: 34, borderRadius: 10, alignItems: 'center', justifyContent: 'center',
    transform: [{ rotate: '-8deg' }] },
  word: { fontSize: 22, fontWeight: '900', letterSpacing: -0.5 },
});
