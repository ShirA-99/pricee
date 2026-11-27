import { Ionicons } from '@expo/vector-icons';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Animated, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { compareLink, compareText } from '@/api/client';
import { Grid } from '@/components/Grid';
import { ListingImage } from '@/components/ListingImage';
import { FadeInUp, useReducedMotion } from '@/components/motion';
import { PlatformLogo } from '@/components/PlatformLogo';
import { PriceHistory } from '@/components/PriceHistory';
import { Page } from '@/components/shell/Page';
import { Button, Card, Notice, SectionTitle, Tag, type IconName } from '@/components/ui';
import { formatRM } from '@/lib/money';
import { focusSearch } from '@/lib/searchFocus';
import { ago } from '@/lib/time';
import { useRecentSearches, type RecentSearch } from '@/lib/useRecentSearches';
import { priceSummary, useWatchlist, type WatchItem } from '@/lib/useWatchlist';
import { fillHeight, radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

const KIND: Record<RecentSearch['inputType'], { label: string; icon: IconName; thumb: IconName }> = {
  link: { label: 'Link', icon: 'link', thumb: 'link' },
  image: { label: 'Photo', icon: 'camera', thumb: 'image-outline' },
  text: { label: 'Name', icon: 'search', thumb: 'search' },
};

export default function RecentScreen() {
  const c = useColors();
  const { items, remove, clear } = useRecentSearches();
  const watchlist = useWatchlist();
  const params = useLocalSearchParams<{ tab?: string }>();
  const [tab, setTab] = useState<'recent' | 'watching'>(params.tab === 'watching' ? 'watching' : 'recent');
  const [confirming, setConfirming] = useState(false);

  return (
    <Page>
      <View style={styles.header}>
        <View style={styles.titleBlock}>
          <SectionTitle>{tab === 'recent' ? t('Recent searches') : t('Watching')}</SectionTitle>
          <View style={styles.privacy}>
            <Ionicons name="phone-portrait-outline" size={14} color={c.textMuted} aria-hidden />
            <Text style={[styles.privacyText, { color: c.textMuted }]}>{t('Saved on this device only. No account needed.')}</Text>
          </View>
        </View>
        <View style={[styles.tabs, { borderColor: c.border }]} role="tablist">
          {(['recent', 'watching'] as const).map((t) => (
            <Pressable key={t} role="tab" aria-selected={tab === t} onPress={() => setTab(t)}
              style={[styles.tab, tab === t && { backgroundColor: c.primary }]}>
              <Ionicons name={t === 'recent' ? 'time-outline' : 'bookmark-outline'} size={15}
                color={tab === t ? c.onPrimary : c.textMuted} aria-hidden />
              <Text style={[styles.tabText, { color: tab === t ? c.onPrimary : c.text }]}>
                {t === 'recent' ? `Recent ${items.length}` : `Watching ${watchlist.items.length}`}
              </Text>
            </Pressable>
          ))}
        </View>
        {tab === 'recent' && items.length > 0 && (confirming ? (
          <View style={styles.row}>
            <Text style={{ color: c.text }}>{t('Clear all {n}?', { n: items.length })}</Text>
            <Button size="sm" label={t('Clear')} icon="trash-outline" onPress={() => { clear(); setConfirming(false); }} />
            <Button size="sm" variant="outline" label={t('Cancel')} onPress={() => setConfirming(false)} />
          </View>
        ) : (
          <Button size="sm" variant="outline" label={t('Clear all')} icon="trash-outline" onPress={() => setConfirming(true)} />
        ))}
      </View>

      {tab === 'watching' ? (
        watchlist.items.length === 0 ? (
          <Card style={styles.empty}>
            <View style={[styles.emptyIcon, { backgroundColor: c.primarySoft }]}>
              <Ionicons name="bookmark-outline" size={34} color={c.primary} />
            </View>
            <Text style={[styles.emptyTitle, { color: c.text }]}>{t('Nothing watched yet')}</Text>
            <Text style={[styles.emptyText, { color: c.textMuted }]}>
              {t('On a comparison, tap Watch price. Each time you check it again, Pricee adds the best total to its price history, so you can see when it\'s cheapest.')}
            </Text>
          </Card>
        ) : (
          <Grid minItemWidth={280} maxColumns={3}>
            {watchlist.items.map((item, i) => (
              <FadeInUp key={item.id} delay={Math.min(i, 8) * 50} style={styles.fill}>
                <WatchCard item={item} onRemove={() => watchlist.unwatch(item.id)} />
              </FadeInUp>
            ))}
          </Grid>
        )
      ) : items.length === 0 ? (
        <Card style={styles.empty}>
          <View style={[styles.emptyIcon, { backgroundColor: c.primarySoft }]}>
            <Ionicons name="time-outline" size={34} color={c.primary} />
          </View>
          <Text style={[styles.emptyTitle, { color: c.text }]}>{t('No searches yet')}</Text>
          <Text style={[styles.emptyText, { color: c.textMuted }]}>
            {t('Your comparisons will appear here, so you can check prices again later.')}
          </Text>
          <Button label={t('Compare a product')} icon="search" onPress={() => { router.navigate('/'); focusSearch(); }} />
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
            {item.imageUrl ? <ListingImage uri={item.imageUrl} style={styles.thumbImage} iconSize={20} />
              : <Ionicons name={KIND[item.inputType].thumb} size={26} color={c.textMuted} />}
          </View>
          <View style={styles.flex}>
            <Tag icon={KIND[item.inputType].icon} label={t(KIND[item.inputType].label)} />
            <Text style={[styles.title, { color: c.text }]} numberOfLines={2}>{item.title}</Text>
            <Text style={[styles.meta, { color: c.textMuted }]}>{ago(item.at)} · {item.platformsCompared} platforms</Text>
          </View>
        </View>
        {item.best ? (
          <View style={[styles.best, { backgroundColor: c.primarySoft }]}>
            <Text style={[styles.bestLabel, { color: c.textMuted }]}>{t('Best deal')}</Text>
            <PlatformLogo platform={item.best.platform} size={14} />
            <Text style={[styles.bestTotal, { color: c.success }]}>{formatRM(item.best.totalSen)}</Text>
          </View>
        ) : (
          <Text style={[styles.meta, { color: c.textMuted }]}>{t('No strong match was found.')}</Text>
        )}
        {item.savingSen ? <Tag tone="sale" label={t('Saved {amount} vs your link', { amount: formatRM(item.savingSen) })} /> : null}
        {error && <Notice tone="danger">{error}</Notice>}
        <View style={styles.actions}>
          <Button size="sm" label={item.url || item.query ? t('Compare again') : t('Search again with a photo')} icon="refresh"
            loading={busy} onPress={again} />
          <Button size="sm" variant="ghost" label={t('Remove')} icon="close" onPress={removeAnimated} />
        </View>
      </Card>
    </Animated.View>
  );
}

/** A watched product: price history, latest and lowest best total, and a fresh re-check. */
function WatchCard({ item, onRemove }: { item: WatchItem; onRemove: () => void }) {
  const c = useColors();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { latest, lowest, isLowest, change } = priceSummary(item);

  const check = async () => {
    setBusy(true);
    setError(null);
    try {
      if (item.url) {
        const jobId = await compareLink(item.url, true);
        router.push({ pathname: '/results/[jobId]', params: { jobId, url: item.url } });
      } else if (item.query) {
        const jobId = await compareText(item.query, true);
        router.push({ pathname: '/results/[jobId]', params: { jobId, q: item.query } });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card style={styles.card}>
      <View style={styles.cardTop}>
        <View style={[styles.thumb, { backgroundColor: '#FFFFFF', borderColor: c.border }]}>
          {item.imageUrl ? <ListingImage uri={item.imageUrl} style={styles.thumbImage} iconSize={20} />
            : <Ionicons name={item.kind === 'text' ? 'search' : 'link'} size={26} color={c.textMuted} />}
        </View>
        <View style={styles.flex}>
          <Tag icon="bookmark" label={item.kind === 'text' ? t('Name') : t('Link')} />
          <Text style={[styles.title, { color: c.text }]} numberOfLines={2}>{item.title}</Text>
          <Text style={[styles.meta, { color: c.textMuted }]}>
            {item.history.length} {item.history.length === 1 ? 'check' : 'checks'}
            {latest ? ` · last ${ago(latest.at)}` : ''}
          </Text>
        </View>
      </View>
      {latest ? (
        <View style={[styles.best, { backgroundColor: c.primarySoft }]}>
          <Text style={[styles.bestLabel, { color: c.textMuted }]}>{t('Best now')}</Text>
          <PlatformLogo platform={latest.platform} size={14} />
          <Text style={[styles.bestTotal, { color: c.success }]}>{formatRM(latest.totalSen)}</Text>
          {change !== undefined && change !== 0 && (
            <Text style={[styles.change, { color: change < 0 ? c.success : c.danger }]}>
              {change < 0 ? '▼' : '▲'} {formatRM(Math.abs(change))}
            </Text>
          )}
        </View>
      ) : null}
      <PriceHistory points={item.history} />
      {lowest !== undefined && item.history.length > 1 && (
        <Tag tone={isLowest ? 'sale' : 'neutral'} icon={isLowest ? 'trending-down' : 'analytics-outline'}
          label={isLowest ? t('Lowest in 30 days') : `${t('Lowest in 30 days')}: ${formatRM(lowest)}`} />
      )}
      {error && <Notice tone="danger">{error}</Notice>}
      <View style={styles.actions}>
        <Button size="sm" label={t('Check again')} icon="refresh" loading={busy} onPress={check}
          accessibilityHint={t('Runs a fresh comparison and adds it to the price history')} />
        <Button size="sm" variant="ghost" label={t('Stop watching')} icon="close" onPress={onRemove} />
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  tabs: { flexDirection: 'row', borderWidth: 1, borderRadius: radius.pill, padding: 3, gap: 2 },
  tab: { flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: space.md, paddingVertical: 7,
    borderRadius: radius.pill, minHeight: 36 },
  tabText: { fontSize: 13, fontWeight: '700' },
  change: { fontSize: 12, fontWeight: '800', marginLeft: 'auto' },
  flex: { flex: 1, minWidth: 0 },
  fill: fillHeight,
  // In a wrapping row, flex: 1 (zero basis) squeezes the title to nothing on Android: give it a real minimum.
  titleBlock: { flexGrow: 1, flexShrink: 1, minWidth: 220 },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, flexWrap: 'wrap' },
  header: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: space.md },
  privacy: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 4 },
  privacyText: { fontSize: 13 },
  empty: { alignItems: 'center', paddingVertical: space.xxxl, gap: space.md },
  emptyIcon: { width: 72, height: 72, borderRadius: 36, alignItems: 'center', justifyContent: 'center' },
  emptyTitle: { fontSize: 20, fontWeight: '800' },
  emptyText: { fontSize: 14, textAlign: 'center', maxWidth: 360 },
  card: fillHeight,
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
