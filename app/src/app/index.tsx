import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { API_URL, getHealth } from '@/api/client';
import { ImageSearch } from '@/components/ImageSearch';
import { LinkSearch } from '@/components/LinkSearch';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Card, Notice } from '@/components/ui';
import { PLATFORM_ORDER } from '@/lib/platforms';
import { radius, space, useColors } from '@/theme';

type Tab = 'link' | 'image';

const FEATURES = [
  { icon: '💰', title: 'True total cost', text: 'Item price, discounts, vouchers, shipping, SST and currency conversion.' },
  { icon: '🤖', title: 'AI product matching', text: 'Finds the same product even when each platform names it differently.' },
  { icon: '🏆', title: 'Best deal first', text: 'Ranked by what you actually pay in MYR, not the headline price.' },
  { icon: '🌏', title: 'Cross-border support', text: 'Compare Malaysian platforms with Taobao and AliExpress.' },
];

function useServerStatus() {
  const [status, setStatus] = useState<'checking' | 'ok' | 'demo' | 'down'>('checking');
  useEffect(() => {
    getHealth()
      .then((h) => setStatus(h.demo_mode ? 'demo' : 'ok'))
      .catch(() => setStatus('down'));
  }, []);
  return status;
}

export default function HomeScreen() {
  const c = useColors();
  const [tab, setTab] = useState<Tab>('link');
  const server = useServerStatus();

  return (
    <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.page}>
      <View style={styles.column}>
        <View style={styles.hero}>
          <Text role="heading" style={[styles.title, { color: c.text }]}>
            Find the same product. Pay the lowest true total.
          </Text>
          <Text style={[styles.subtitle, { color: c.textMuted }]}>
            Compare Shopee, Lazada, Taobao and AliExpress by the real cost in MYR.
          </Text>
        </View>

        {server === 'down' && (
          <Notice tone="danger">Can&apos;t reach the Pricee server at {API_URL}. Start the backend and try again.</Notice>
        )}
        {server === 'demo' && (
          <Notice tone="warning">Demo mode: results use sample data, not live marketplace prices.</Notice>
        )}

        <Card>
          <View style={[styles.tabs, { borderColor: c.border }]} role="tablist">
            <TabButton label="Product link" icon="🔗" active={tab === 'link'} onPress={() => setTab('link')} />
            <TabButton label="Image search" icon="images-outline" active={tab === 'image'} onPress={() => setTab('image')} />
          </View>
          {tab === 'link' ? <LinkSearch /> : <ImageSearch />}
        </Card>

        <View style={styles.platforms}>
          <Text style={[styles.platformsLabel, { color: c.textMuted }]}>Compares across</Text>
          <View style={styles.logoRow}>
            {PLATFORM_ORDER.map((p) => (
              <PlatformLogo key={p} platform={p} size={20} />
            ))}
          </View>
        </View>

        <View style={styles.features}>
          {FEATURES.map((f) => (
            <Card key={f.title} style={styles.feature}>
              <Text style={styles.featureIcon} aria-hidden>
                {f.icon}
              </Text>
              <Text style={[styles.featureTitle, { color: c.primary }]}>{f.title}</Text>
              <Text style={[styles.featureText, { color: c.textMuted }]}>{f.text}</Text>
            </Card>
          ))}
        </View>

        <Text style={[styles.footnote, { color: c.textMuted }]}>
          Prices, discounts and delivery fees change often. Always check the seller&apos;s page before you buy.
        </Text>
      </View>
    </ScrollView>
  );
}

function TabButton({ label, icon, active, onPress }: { label: string; icon: string; active: boolean; onPress: () => void }) {
  const c = useColors();
  return (
    <Pressable
      role="tab"
      accessibilityState={{ selected: active }}
      onPress={onPress}
      style={[styles.tab, active && { borderBottomColor: c.primary }]}>
      <Text style={[styles.tabLabel, { color: active ? c.primary : c.textMuted }]}>
        {icon} {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  page: { paddingHorizontal: space.lg, paddingVertical: space.xl, alignItems: 'center' },
  column: { width: '100%', maxWidth: 880, gap: space.lg },
  hero: { gap: space.sm },
  title: { fontSize: 28, fontWeight: '800', lineHeight: 34 },
  subtitle: { fontSize: 16, lineHeight: 22 },
  tabs: { flexDirection: 'row', borderBottomWidth: 1, marginBottom: space.xs },
  tab: { paddingVertical: space.md, paddingHorizontal: space.lg, borderBottomWidth: 3, borderBottomColor: 'transparent' },
  tabLabel: { fontSize: 15, fontWeight: '700' },
  platforms: { gap: space.sm },
  platformsLabel: { fontSize: 13 },
  logoRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.lg },
  features: { flexDirection: 'row', flexWrap: 'wrap', gap: space.md },
  feature: { flexGrow: 1, flexBasis: 190, gap: space.xs, borderRadius: radius.md },
  featureIcon: { fontSize: 22 },
  featureTitle: { fontSize: 15, fontWeight: '700' },
  featureText: { fontSize: 13, lineHeight: 18 },
  footnote: { fontSize: 12, textAlign: 'center' },
});
