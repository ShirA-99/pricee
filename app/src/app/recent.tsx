import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useState } from 'react';
import { Animated, Platform, StyleSheet, Text, View } from 'react-native';

import { compareLink, compareText } from '@/api/client';
import { Grid } from '@/components/Grid';
import { FadeInUp, useReducedMotion } from '@/components/motion';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Page } from '@/components/shell/Page';
import { Button, Card, Notice, SectionTitle, Tag, type IconName } from '@/components/ui';
import { formatRM } from '@/lib/money';
import { focusSearch } from '@/lib/searchFocus';
import { ago } from '@/lib/time';
import { useRecentSearches, type RecentSearch } from '@/lib/useRecentSearches';
import { radius, space, useColors } from '@/theme';

const KIND: Record<RecentSearch['inputType'], { label: string; icon: IconName; thumb: IconName }> = {
  link: { label: 'Link', icon: 'link', thumb: 'link' },
  image: { label: 'Photo', icon: 'camera', thumb: 'image-outline' },
  text: { label: 'Name', icon: 'search', thumb: 'search' },
};

export default function RecentScreen() {
  const c = useColors();
  const { items, remove, clear } = useRecentSearches();
  const [confirming, setConfirming] = useState(false);

  return (
    <Page>
      <View style={styles.header}>
        <View style={styles.flex}>
          <SectionTitle>Recent searches</SectionTitle>
          <View style={styles.privacy}>
            <Ionicons name="phone-portrait-outline" size={14} color={c.textMuted} aria-hidden />
            <Text style={[styles.privacyText, { color: c.textMuted }]}>Saved on this device only. No account needed.</Text>
          </View>
        </View>
        {items.length > 0 && (confirming ? (
          <View style={styles.row}>
            <Text style={{ color: c.text }}>Clear all {items.length}?</Text>
            <Button size="sm" label="Clear" icon="trash-outline" onPress={() => { clear(); setConfirming(false); }} />
            <Button size="sm" variant="outline" label="Cancel" onPress={() => setConfirming(false)} />
          </View>
        ) : (
          <Button size="sm" variant="outline" label="Clear all" icon="trash-outline" onPress={() => setConfirming(true)} />
        ))}
      </View>

      {items.length === 0 ? (
        <Card style={styles.empty}>
          <View style={[styles.emptyIcon, { backgroundColor: c.primarySoft }]}>
            <Ionicons name="time-outline" size={34} color={c.primary} />
          </View>
          <Text style={[styles.emptyTitle, { color: c.text }]}>No searches yet</Text>
          <Text style={[styles.emptyText, { color: c.textMuted }]}>
            Your comparisons will appear here, so you can check prices again later.
          </Text>
          <Button label="Compare a product" icon="search" onPress={() => { router.navigate('/'); focusSearch(); }} />
        </Card>
      ) : (
        <Grid minItemWidth={260} maxColumns={3}>
          {items.map((item, i) => (
            <FadeInUp key={item.id} delay={Math.min(i, 8) * 50} style={styles.fill}>
              <RecentCard item={item} onRemove={() => remove(item.id)} />
            </FadeInUp>
          ))}
        </Grid>
      )}
    </Page>
  );
}

function RecentCard({ item, onRemove }: { item: RecentSearch; onRemove: () => void }) {
  const c = useColors();
  const reduced = useReducedMotion();
  const [out] = useState(() => new Animated.Value(1));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const removeAnimated = () => Animated.timing(out, { toValue: 0, duration: reduced ? 0 : 220,
    useNativeDriver: Platform.OS !== 'web' }).start(onRemove);

  const again = async () => {
    if (!item.url && !item.query) {
      router.navigate('/');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (item.url) {
        const jobId = await compareLink(item.url);
        router.push({ pathname: '/results/[jobId]', params: { jobId, url: item.url } });
      } else if (item.query) {
        const jobId = await compareText(item.query);
        router.push({ pathname: '/results/[jobId]', params: { jobId, q: item.query } });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Animated.View style={[styles.fill, { opacity: out, transform: [{ translateX: out.interpolate({ inputRange: [0, 1],
      outputRange: [40, 0] }) }] }]}>
      <Card style={styles.card}>
        <View style={styles.cardTop}>
          <View style={[styles.thumb, { backgroundColor: '#FFFFFF', borderColor: c.border }]}>
            {item.imageUrl ? <Image source={item.imageUrl} contentFit="contain" style={styles.thumbImage} accessibilityLabel="" />
              : <Ionicons name={KIND[item.inputType].thumb} size={26} color={c.textMuted} />}
          </View>
          <View style={styles.flex}>
            <Tag icon={KIND[item.inputType].icon} label={KIND[item.inputType].label} />
            <Text style={[styles.title, { color: c.text }]} numberOfLines={2}>{item.title}</Text>
            <Text style={[styles.meta, { color: c.textMuted }]}>{ago(item.at)} · {item.platformsCompared} platforms</Text>
          </View>
        </View>
        {item.best ? (
          <View style={[styles.best, { backgroundColor: c.primarySoft }]}>
            <Text style={[styles.bestLabel, { color: c.textMuted }]}>Best deal</Text>
            <PlatformLogo platform={item.best.platform} size={14} />
            <Text style={[styles.bestTotal, { color: c.success }]}>{formatRM(item.best.totalSen)}</Text>
          </View>
        ) : (
          <Text style={[styles.meta, { color: c.textMuted }]}>No strong match was found.</Text>
        )}
        {item.savingSen ? <Tag tone="sale" label={`Saved ${formatRM(item.savingSen)} vs your link`} /> : null}
        {error && <Notice tone="danger">{error}</Notice>}
        <View style={styles.actions}>
          <Button size="sm" label={item.url || item.query ? 'Compare again' : 'Search again with a photo'} icon="refresh"
            loading={busy} onPress={again} />
          <Button size="sm" variant="ghost" label="Remove" icon="close" onPress={removeAnimated} />
        </View>
      </Card>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  fill: { height: '100%' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, flexWrap: 'wrap' },
  header: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: space.md },
  privacy: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 4 },
  privacyText: { fontSize: 13 },
  empty: { alignItems: 'center', paddingVertical: space.xxxl, gap: space.md },
  emptyIcon: { width: 72, height: 72, borderRadius: 36, alignItems: 'center', justifyContent: 'center' },
  emptyTitle: { fontSize: 20, fontWeight: '800' },
  emptyText: { fontSize: 14, textAlign: 'center', maxWidth: 360 },
  card: { height: '100%' },
  cardTop: { flexDirection: 'row', gap: space.md },
  thumb: { width: 76, height: 76, borderRadius: radius.md, borderWidth: 1, alignItems: 'center', justifyContent: 'center',
    overflow: 'hidden' },
  thumbImage: { width: '100%', height: '100%' },
  title: { fontSize: 14, fontWeight: '700', lineHeight: 19, marginTop: 4 },
  meta: { fontSize: 12, marginTop: 2 },
  best: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderRadius: radius.md, padding: space.sm },
  bestLabel: { fontSize: 12, fontWeight: '700' },
  bestTotal: { marginLeft: 'auto', fontSize: 17, fontWeight: '900' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, marginTop: 'auto' },
});
