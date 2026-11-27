import { Link } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';

import { useColors, useScheme } from '@/theme';
import { t } from '@/i18n';

import { LogoMark } from './LogoMark';

/** Pricee mark (the speed tag) plus the wordmark. On dark backgrounds the mark sits on a white tile. */
export function Logo({ inverse = false, compact = false }: { inverse?: boolean; compact?: boolean }) {
  const c = useColors();
  const dark = useScheme() === 'dark';
  return (
    <Link href="/" accessibilityLabel={t('Pricee home')} style={styles.link}>
      <View style={styles.row}>
        {inverse
          ? <LogoMark size={40} tile="#FFFFFF" />
          : <View style={styles.bleed}><LogoMark size={52} onDark={dark} /></View>}
        {!compact && <Text style={[styles.word, { color: inverse ? '#FFFFFF' : c.text }]}>{t('Pricee')}</Text>}
      </View>
    </Link>
  );
}

const styles = StyleSheet.create({
  link: { textDecorationLine: 'none' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  bleed: { marginVertical: -8, marginRight: -4 }, // the mark's trail leaves space round it; keep the header height
  word: { fontSize: 22, fontWeight: '900', letterSpacing: -0.5 },
});
