import { Image } from 'expo-image';
import { router } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useHealth } from '@/lib/useHealth';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import { MAX_WIDTH, radius, space, useColors } from '@/theme';

import { Logo } from './Logo';
import { t } from '@/i18n';

function FooterLink({ label, href }: { label: string; href: string }) {
  const c = useColors();
  return (
    <Pressable accessibilityRole="link" onPress={() => router.push(href as never)}>
      <Text style={[styles.link, { color: c.onForest }]}>{label}</Text>
    </Pressable>
  );
}

/** Dark green storefront footer: about, links, supported platforms (with live status) and the fine print. */
export function Footer() {
  const c = useColors();
  const { health } = useHealth();
  return (
    <View style={[styles.footer, { backgroundColor: c.forest }]}>
      <View style={styles.inner}>
        <View style={styles.columns}>
          <View style={[styles.column, styles.about]}>
            <Logo inverse />
            <Text style={[styles.text, { color: c.onForestMuted }]}>
              {t('Pricee finds the same product across Malaysia\'s marketplaces and ranks it by what you really pay: item price, discounts, shop vouchers, shipping, SST and currency conversion.')}
            </Text>
          </View>
          <View style={styles.column}>
            <Text style={[styles.heading, { color: c.onForest }]}>{t('Explore')}</Text>
            <FooterLink label={t('Compare prices')} href="/" />
            <FooterLink label={t('Recent searches')} href="/recent" />
            <FooterLink label={t('How it works')} href="/about" />
          </View>
          <View style={styles.column}>
            <Text style={[styles.heading, { color: c.onForest }]}>{t('Platforms')}</Text>
            <View style={styles.logos}>
              {PLATFORM_ORDER.map((p) => {
                const status = health?.platforms?.[p];
                const ok = status?.connected && status.last_state !== 'failed' && status.last_state !== 'timeout';
                return (
                  <View key={p} style={styles.logoPlate} accessibilityLabel={`${PLATFORMS[p].name}: ${
                    !status ? 'status unknown' : ok ? 'available' : 'unavailable right now'}`}>
                    <Image source={PLATFORMS[p].logo} contentFit="contain" style={styles.logo} />
                    {status && <View style={[styles.dot, { backgroundColor: ok ? '#22C55E' : '#F59E0B' }]} />}
                  </View>
                );
              })}
            </View>
          </View>
        </View>
        <View style={[styles.bottom, { borderColor: 'rgba(255,255,255,0.12)' }]}>
          <Text style={[styles.small, { color: c.onForestMuted }]}>
            {t('© 2026 Pricee · Final-year project prototype · Prices change often; check the seller\'s page before you buy. Marketplace names and logos belong to their owners. Photos: Unsplash.')}
          </Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  footer: { marginTop: space.xxxl },
  inner: { width: '100%', maxWidth: MAX_WIDTH, alignSelf: 'center', paddingHorizontal: space.lg, paddingTop: space.xxl },
  columns: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xxl },
  column: { minWidth: 160, gap: space.sm },
  about: { flexBasis: 320, flexGrow: 1, maxWidth: 440 },
  heading: { fontSize: 15, fontWeight: '800', marginBottom: space.xs },
  text: { fontSize: 14, lineHeight: 21 },
  link: { fontSize: 14, paddingVertical: 2 },
  logos: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, maxWidth: 260 },
  logoPlate: { backgroundColor: '#FFFFFF', borderRadius: radius.sm, paddingHorizontal: 10, paddingVertical: 6 },
  logo: { width: 84, height: 22 },
  dot: { position: 'absolute', top: 4, right: 4, width: 7, height: 7, borderRadius: 4 },
  bottom: { borderTopWidth: 1, marginTop: space.xl, paddingVertical: space.lg },
  small: { fontSize: 12, lineHeight: 18 },
});
