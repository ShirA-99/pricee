import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Linking, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { compareProduct, compareText, getDeals, getFeatured } from '@/api/client';
import type { Deal, FeaturedProduct } from '@/api/types';
import { Grid } from '@/components/Grid';
import { ListingImage } from '@/components/ListingImage';
import { CategoryTile, DealCard, ProductCard, StepCard } from '@/components/home/Cards';
import { HeroCarousel } from '@/components/home/HeroCarousel';
import { Accordion, FadeInUp, Skeleton } from '@/components/motion';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Page } from '@/components/shell/Page';
import { Button, Notice, SectionTitle } from '@/components/ui';
import { CATEGORIES, type Category } from '@/lib/categories';
import { FAQ } from '@/lib/faq';
import { formatRM, toSen } from '@/lib/money';
import { pickPhoto, startPhotoComparison } from '@/lib/photos';
import { PLATFORM_ORDER } from '@/lib/platforms';
import { focusSearch } from '@/lib/searchFocus';
import { useServerUrl, useServerVersion } from '@/lib/server';
import { useHealth } from '@/lib/useHealth';
import { fillHeight, radius, space, useColors, WIDE_BREAKPOINT } from '@/theme';
import { t } from '@/i18n';

type CategoryId = Category['id'];

/** Featured products for a category; null while that category is loading. */
function useFeatured(category: CategoryId | undefined) {
  const server = useServerVersion();
  const key = `${server}|${category ?? ''}`;
  const [loaded, setLoaded] = useState<{ key: string; items: FeaturedProduct[] } | null>(null);
  useEffect(() => {
    let cancelled = false;
    getFeatured(category, 12)
      .then((items) => !cancelled && setLoaded({ key, items }))
      .catch(() => !cancelled && setLoaded({ key, items: [] }));
    return () => { cancelled = true; };
  }, [category, key]);
  return loaded?.key === key ? loaded.items : null;
}

function useDeals() {
  const server = useServerVersion();
  const [deals, setDeals] = useState<Deal[]>([]);
  useEffect(() => {
    const load = () => getDeals(12).then(setDeals).catch(() => {});
    load();
    const timer = setInterval(load, 60_000);
    return () => clearInterval(timer);
  }, [server]);
  return deals;
}

export default function HomeScreen() {
  const c = useColors();
  const wide = useWindowDimensions().width >= WIDE_BREAKPOINT;
  const params = useLocalSearchParams<{ category?: string }>();
  const category = CATEGORIES.some((k) => k.id === params.category) ? (params.category as CategoryId) : undefined;
  const featured = useFeatured(category);
  const deals = useDeals();
  const { health, reachable, problem } = useHealth();
  const server = useServerUrl();
  const [error, setError] = useState<string | null>(null);
  const [comparing, setComparing] = useState<string | null>(null);

  const setCategory = (id: CategoryId | undefined) => router.setParams({ category: id ?? '' });

  const searchByPhoto = async () => {
    setError(null);
    const picked = await pickPhoto();
    if (picked.error) setError(picked.error);
    if (!picked.image) return;
    try {
      await startPhotoComparison(picked.image);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const compare = async (p: FeaturedProduct) => {
    setComparing(`${p.platform}:${p.product_id}`);
    setError(null);
    try {
      if (p.query) {
        const jobId = await compareText(p.query);
        router.push({ pathname: '/results/[jobId]', params: { jobId, q: p.query } });
      } else {
        const jobId = await compareProduct(p.platform, p.product_id);
        router.push({ pathname: '/results/[jobId]', params: { jobId, product: `${p.platform}:${p.product_id}` } });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setComparing(null);
    }
  };

  return (
    <Page>
      {reachable === false && (
        <View style={styles.offline}>
          {problem === 'needs-key' ? (
            <Notice tone="warning">
              {t('This Pricee server needs an access key. Enter it in Settings to start comparing.')}
            </Notice>
          ) : (
            <Notice tone="danger">
              {t('Can\'t reach the Pricee server at {server}. Start the backend, or check the server address.', { server })}
            </Notice>
          )}
          <Button label={problem === 'needs-key' ? t('Enter access key') : t('Server settings')}
            icon={problem === 'needs-key' ? 'key-outline' : 'settings-outline'} variant="outline" size="sm"
            onPress={() => router.push('/settings')} />
        </View>
      )}
      {health?.demo_mode && <Notice tone="warning">{t('Demo mode: results use sample data, not live marketplace prices.')}</Notice>}
      {error && <Notice tone="danger">{error}</Notice>}

      <View style={[styles.heroRow, wide && styles.heroRowWide]}>
        <FadeInUp style={styles.heroMain}>
          <HeroCarousel onLink={focusSearch} onPhoto={searchByPhoto} onAbout={() => router.push('/about')} />
        </FadeInUp>
        {wide && (
          <FadeInUp delay={120} style={styles.heroSide}>
            <SavingsPanel deals={deals} health={health} />
          </FadeInUp>
        )}
      </View>

      <View style={styles.section}>
        <SectionTitle>{t('Shop by category')}</SectionTitle>
        <Grid minItemWidth={150} maxColumns={4}>
          {CATEGORIES.map((cat, i) => (
            <FadeInUp key={cat.id} delay={i * 60}>
              <CategoryTile category={cat} selected={cat.id === category}
                onPress={() => setCategory(cat.id === category ? undefined : cat.id)} />
            </FadeInUp>
          ))}
        </Grid>
      </View>

      <View style={styles.section}>
        <SectionTitle>{t('Popular to compare')}</SectionTitle>
        <View style={styles.tabs} role="tablist">
          <CategoryTab label={t('All')} active={!category} onPress={() => setCategory(undefined)} />
          {CATEGORIES.map((cat) => (
            <CategoryTab key={cat.id} label={t(cat.label)} active={cat.id === category} onPress={() => setCategory(cat.id)} />
          ))}
        </View>
        {featured === null ? (
          <Grid minItemWidth={140} maxColumns={6}>
            {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} style={styles.productSkeleton} />)}
          </Grid>
        ) : featured.length === 0 ? (
          <Notice>
            {category
              ? t('Products appear here once Pricee has compared or indexed some listings in this category. Paste a link or search by photo to get started.')
              : t('Products appear here once Pricee has compared or indexed some listings. Paste a link or search by photo to get started.')}
          </Notice>
        ) : (
          <Grid minItemWidth={140} maxColumns={6}>
            {featured.map((p, i) => (
              <FadeInUp key={`${p.platform}:${p.product_id}`} delay={Math.min(i, 8) * 40} style={styles.fill}>
                <ProductCard product={p} loading={comparing === `${p.platform}:${p.product_id}`} onCompare={() => compare(p)} />
              </FadeInUp>
            ))}
          </Grid>
        )}
      </View>

      <PromoStrip onPhoto={searchByPhoto} identifier={health?.photo_identifier} />

      {deals.length > 0 && (
        <View style={styles.section}>
          <SectionTitle>{t('Biggest savings found')}</SectionTitle>
          <Grid minItemWidth={190} maxColumns={5}>
            {[...deals].sort((a, b) => Number(b.saving_myr) - Number(a.saving_myr)).slice(0, 10).map((d, i) => (
              <FadeInUp key={`${d.title}-${d.found_at}`} delay={i * 40} style={styles.fill}>
                <DealCard deal={d} onPress={() => Linking.openURL(d.best_url)} />
              </FadeInUp>
            ))}
          </Grid>
        </View>
      )}

      <View style={styles.section}>
        <SectionTitle>{t('How it works')}</SectionTitle>
        <Grid minItemWidth={250} maxColumns={3}>
          <StepCard step={1} icon="link" title={t('Paste a link or a photo')}
            text={t('Type a product name, paste a Shopee, Lazada or TikTok Shop link, or use a photo of the item. Photos are identified for you.')} />
          <StepCard step={2} icon="sparkles" title={t('AI finds the same product')}
            text={t('Pricee searches five marketplaces and matches photos, titles, specs and model codes.')} />
          <StepCard step={3} icon="wallet" title={t('Pay the lowest true total')}
            text={t('Results are ranked by item price, vouchers, shipping, SST and currency, all in ringgit.')} />
        </Grid>
      </View>

      <View style={[styles.section, styles.faq]}>
        <SectionTitle>{t('Frequently asked questions')}</SectionTitle>
        {FAQ.map((item) => (
          <Accordion key={item.q} title={t(item.q)}>
            <Text style={[styles.answer, { color: c.textMuted }]}>{t(item.a)}</Text>
          </Accordion>
        ))}
      </View>
    </Page>
  );
}

function CategoryTab({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  const c = useColors();
  return (
    <Pressable role="tab" accessibilityState={{ selected: active }} onPress={onPress}
      style={[styles.tab, { backgroundColor: active ? c.primary : c.surface, borderColor: active ? c.primary : c.border }]}>
      <Text style={[styles.tabText, { color: active ? c.onPrimary : c.text }]}>{label}</Text>
    </Pressable>
  );
}

/** Beside the hero: savings found by recent comparisons, or the platforms Pricee is searching right now. */
function SavingsPanel({ deals, health }: { deals: Deal[]; health: ReturnType<typeof useHealth>['health'] }) {
  const c = useColors();
  return (
    <View style={[styles.panel, { backgroundColor: c.surface, borderColor: c.border }]}>
      <View style={styles.panelHeader}>
        <View style={[styles.liveDot, { backgroundColor: c.sale }]} />
        <Text style={[styles.panelTitle, { color: c.text }]}>{deals.length ? t('Live savings') : t('Searching now')}</Text>
      </View>
      {deals.slice(0, 3).map((d, i) => (
        <FadeInUp key={`${d.title}-${d.found_at}`} delay={i * 80}>
          <Pressable onPress={() => Linking.openURL(d.best_url)} style={styles.ticker} accessibilityRole="link">
            {d.image_url ? <ListingImage uri={d.image_url} style={styles.tickerImage} contentFit="cover" iconSize={16} />
              : <View style={[styles.tickerImage, { backgroundColor: c.surfaceMuted }]} />}
            <View style={styles.flex}>
              <Text numberOfLines={1} style={[styles.tickerTitle, { color: c.text }]}>{d.title}</Text>
              <View style={styles.tickerRow}>
                <Text style={[styles.tickerSave, { color: c.sale }]}>-{formatRM(toSen(d.saving_myr))}</Text>
                <PlatformLogo platform={d.best_platform} size={12} />
              </View>
            </View>
          </Pressable>
        </FadeInUp>
      ))}
      {deals.length < 3 && (
        <>
          {deals.length > 0 && (
            <Text style={[styles.panelSub, { color: c.textMuted }]}>{t('SEARCHING NOW')}</Text>
          )}
          {PLATFORM_ORDER.map((p) => {
            const s = health?.platforms?.[p];
            const ok = s?.connected && s.last_state !== 'failed' && s.last_state !== 'timeout';
            return (
              <View key={p} style={styles.statusRow}>
                <PlatformLogo platform={p} size={16} />
                <Text style={[styles.statusText, { color: ok ? c.success : c.textMuted }]}>
                  {!s ? '…' : !s.connected ? t('Not connected') : ok ? t('Live prices') : t('Needs a check')}
                </Text>
              </View>
            );
          })}
          <Text style={[styles.panelNote, { color: c.textMuted }]}>
            {t('Savings found by comparisons appear here.')}
          </Text>
        </>
      )}
    </View>
  );
}

function PromoStrip({ onPhoto, identifier }: { onPhoto: () => void; identifier?: 'google' | 'local' }) {
  const c = useColors();
  const wide = useWindowDimensions().width >= 760;
  return (
    <View style={[styles.promo, { backgroundColor: c.forest }, wide && styles.promoWide]}>
      <View style={[styles.promoText, wide && styles.flex]}>
        <View style={[styles.promoBadge, { backgroundColor: c.primary }]}>
          <Ionicons name="camera" size={14} color="#FFFFFF" aria-hidden />
          <Text style={styles.promoBadgeText}>{t('PHOTO SEARCH')}</Text>
        </View>
        <Text style={styles.promoTitle}>{t('Seen it somewhere? Snap it and compare.')}</Text>
        <Text style={styles.promoBody}>
          {identifier === 'google'
            ? t('Your photo is identified with Google Cloud Vision, then matched across five marketplaces.')
            : t('Your photo is identified with Pricee\'s image index and AI, then matched across five marketplaces.')}
          {' '}The photo is used for that search only.
        </Text>
        <View style={styles.promoCta}>
          <Button label={t('Search by photo')} icon="camera-outline" variant="light" size="lg" onPress={onPhoto} />
        </View>
      </View>
      <Image source={require('@/assets/hero/watch.jpg')} contentFit="cover" accessibilityLabel=""
        style={[styles.promoImage, wide ? styles.promoImageWide : styles.promoImageNarrow]} />
    </View>
  );
}

const styles = StyleSheet.create({
  offline: { gap: space.sm, alignItems: 'flex-start' },
  flex: { flex: 1, minWidth: 0 },
  fill: fillHeight,
  heroRow: { gap: space.lg },
  heroRowWide: { flexDirection: 'row' },
  heroMain: { flexGrow: 1, flexShrink: 1, minWidth: 0 },
  heroSide: { width: 300 },
  section: { gap: space.md },
  tabs: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  tab: { paddingHorizontal: space.lg, paddingVertical: 8, borderRadius: radius.pill, borderWidth: 1 },
  tabText: { fontSize: 14, fontWeight: '700' },
  productSkeleton: { height: 260, borderRadius: radius.lg },
  faq: { maxWidth: 860, width: '100%', alignSelf: 'center' },
  answer: { fontSize: 14, lineHeight: 21 },
  panel: { flex: 1, borderWidth: 1, borderRadius: radius.xl, padding: space.lg, gap: space.md },
  panelHeader: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  liveDot: { width: 8, height: 8, borderRadius: 4 },
  panelTitle: { fontSize: 17, fontWeight: '800' },
  panelNote: { fontSize: 13, lineHeight: 19, marginTop: 'auto' },
  panelSub: { fontSize: 11, fontWeight: '800', letterSpacing: 1, marginTop: space.sm },
  ticker: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  tickerImage: { width: 48, height: 48, borderRadius: radius.md },
  tickerTitle: { fontSize: 13, fontWeight: '600' },
  tickerRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm, marginTop: 2 },
  tickerSave: { fontSize: 14, fontWeight: '900' },
  statusRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: 4 },
  statusText: { fontSize: 13, fontWeight: '700' },
  promo: { borderRadius: radius.xl, overflow: 'hidden' },
  promoWide: { flexDirection: 'row', alignItems: 'stretch' },
  promoText: { padding: space.xxl, gap: space.md },
  promoBadge: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', paddingHorizontal: space.md,
    paddingVertical: 5, borderRadius: radius.pill },
  promoBadgeText: { color: '#FFFFFF', fontSize: 12, fontWeight: '800', letterSpacing: 1 },
  promoTitle: { color: '#FFFFFF', fontSize: 28, lineHeight: 34, fontWeight: '900', letterSpacing: -0.5 },
  promoBody: { color: 'rgba(255,255,255,0.85)', fontSize: 15, lineHeight: 22, maxWidth: 520 },
  promoCta: { flexDirection: 'row', marginTop: space.sm },
  promoImage: { backgroundColor: '#E5E7EB' },
  promoImageWide: { width: '40%', minHeight: 280 },
  promoImageNarrow: { width: '100%', height: 200 },
});
