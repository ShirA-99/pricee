import { Ionicons } from '@expo/vector-icons';
import { Link, router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Platform, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { compareLink, compareText } from '@/api/client';
import type { ComparisonJob, CurrencyRate, PlatformId } from '@/api/types';
import { BestDealCard } from '@/components/BestDealCard';
import { BuyingAdvice } from '@/components/BuyingAdvice';
import { CompareSheet, CompareTray } from '@/components/CompareSheet';
import { CostBreakdown } from '@/components/CostBreakdown';
import { Grid } from '@/components/Grid';
import { FadeInUp, Skeleton } from '@/components/motion';
import { PlatformLogo } from '@/components/PlatformLogo';
import { PlatformProgress } from '@/components/PlatformProgress';
import { BlockedCard, ResultCard, ResultSkeleton } from '@/components/ResultCard';
import { chipLabel, RefineBar } from '@/components/RefineBar';
import { ResultsTable } from '@/components/ResultsTable';
import { Page } from '@/components/shell/Page';
import { SourceCard } from '@/components/SourceCard';
import { Button, Card, Notice, type IconName } from '@/components/ui';
import { VoucherPanel } from '@/components/VoucherPanel';
import { optionsFrom, putInBasket, removeFromBasket, useBasket } from '@/lib/basket';
import { openListing } from '@/lib/openListing';
import { formatRM } from '@/lib/money';
import { photoFor } from '@/lib/photos';
import { shareBestDeal } from '@/lib/share';
import { focusSearch } from '@/lib/searchFocus';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import { matchTier, rankWithMyVouchers, type ListingKey, type MatchTier, type ResultView } from '@/lib/ranking';
import { formatDateTime } from '@/lib/time';
import { useComparison } from '@/lib/useComparison';
import {
  activeChips, bestRelaxation, cheapestStrong, EMPTY_FILTERS, refine, removeChip, valueReason, type Filters,
  type SortOrder,
} from '@/lib/refine';
import { useMyVouchers } from '@/lib/useMyVouchers';
import { rememberSearch } from '@/lib/useRecentSearches';
import { recordPrice, unwatch, useWatchlist, watch, watchId } from '@/lib/useWatchlist';
import { fillHeight, radius, space, useColors, WIDE_BREAKPOINT } from '@/theme';
import { t } from '@/i18n';

type Filter = 'all' | MatchTier;

export default function ResultsScreen() {
  const c = useColors();
  const { jobId, url, q, product } = useLocalSearchParams<{ jobId: string; url?: string; q?: string; product?: string }>();
  const { job, error } = useComparison(jobId);
  const { vouchers, setVoucher } = useMyVouchers();
  const wide = useWindowDimensions().width >= WIDE_BREAKPOINT;
  const [selected, setSelected] = useState<ListingKey | undefined>();
  const [filter, setFilter] = useState<Filter>('all');
  const [compareKeys, setCompareKeys] = useState<string[]>([]);
  const [comparing, setComparing] = useState(false);
  const toggleCompare = (key: string) => setCompareKeys((keys) => (keys.includes(key)
    ? keys.filter((k) => k !== key)
    : [...keys, key].slice(-3))); // at most three: a fourth replaces the oldest
  // Filters and sort start afresh for every comparison (nothing is remembered between products).
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [sort, setSort] = useState<SortOrder>('total');
  const [strongFirst, setStrongFirst] = useState(true);
  const [view, setView] = useState<'cards' | 'table'>('cards');
  const [refreshing, setRefreshing] = useState(false);
  const photo = jobId ? photoFor(jobId) : undefined;
  const { isWatched } = useWatchlist();
  const basket = useBasket();
  const watchKey = url ? watchId('link', url) : q ? watchId('text', q) : product ? watchId('product', product) : null;
  const kind = url ? 'link' : q ? 'text' : 'product';

  const results = useMemo(() => rankWithMyVouchers(job?.results ?? [], vouchers), [job?.results, vouchers]);
  const best = results.find((r) => r.isBestDeal);
  const source = results.find((r) => r.isSource);
  const selectedView = results.find((r) => r.key === selected) ?? best ?? results[0];
  const searching = !job || job.state === 'pending' || job.state === 'running';
  const isDemo = results.some((r) => r.listing.title.startsWith('[DEMO]'));
  const voucherPlatforms = PLATFORM_ORDER.filter((p) => results.some((r) => r.listing.platform === p));
  const byTier = filter === 'all' ? results : results.filter((r) => matchTier(r.match) === filter);
  const shown = refine(byTier, filters, sort, strongFirst);
  const chips = activeChips(filters);
  const refined = chips.length > 0 || sort !== 'total' || !strongFirst;
  const relax = shown.length === 0 && chips.length > 0 ? bestRelaxation(byTier, filters) : null;
  // When the filters hide the Best Deal, say what the preference costs.
  const bestHidden = !!best && chips.length > 0 && byTier.includes(best) && !shown.includes(best);
  const cheapestShown = cheapestStrong(shown);
  const valueNote = (r: ResultView) => (sort === 'value' ? valueText(valueReason(r, cheapestShown)) : undefined);
  const compareTop = () => {
    setCompareKeys(shown.slice(0, 3).map((r) => r.key));
    setComparing(true);
  };
  const compareItems = compareKeys.map((k) => results.find((r) => r.key === k)).filter((r) => r !== undefined);
  const counts = { all: results.length, strong: 0, possible: 0, low: 0 };
  results.forEach((r) => { counts[matchTier(r.match)] += 1; });

  const platformStates = PLATFORM_ORDER.map((p) => [p, job?.platforms[p]] as const);
  const running = platformStates.filter(([, s]) => s && ['pending', 'running'].includes(s.state)).length;
  const blocked = platformStates.filter(([, s]) => s && ['failed', 'timeout'].includes(s.state)) as
    [PlatformId, NonNullable<ComparisonJob['platforms'][PlatformId]>][];

  // Remember finished comparisons on this device ("Recent searches").
  useEffect(() => {
    if (!job || job.state !== 'completed' || !job.source) return;
    rememberSearch({
      id: job.id,
      inputType: job.input_type,
      title: job.source.title,
      url: url ?? undefined,
      query: job.input_type === 'text' ? (q ?? job.source.title) : undefined,
      product: product ?? undefined,
      imageUrl: job.source.image_url ?? best?.listing.image_url ?? null,
      best: best ? { platform: best.listing.platform, totalSen: best.cost.totalSen, title: best.listing.title } : undefined,
      savingSen: best && source && !best.isSource ? source.cost.totalSen - best.cost.totalSen : undefined,
      platformsCompared: Object.values(job.platforms).filter((s) => s && s.state !== 'unsupported').length,
      at: job.completed_at ?? new Date().toISOString(),
    });
    if (watchKey && best) {
      recordPrice(watchKey, { at: job.completed_at ?? new Date().toISOString(), totalSen: best.cost.totalSen,
        platform: best.listing.platform }, best.listing.image_url);
    }
  }, [job, url, q, product, best, source, watchKey]);

  const [shareNote, setShareNote] = useState<string | null>(null);
  const share = async () => {
    if (!best || !job?.source) return;
    const outcome = await shareBestDeal(job.source.title, best);
    setShareNote(outcome === 'copied' ? t('Best deal copied, ready to paste.')
      : outcome === 'failed' ? t('Sharing isn’t available here.') : null);
  };

  const toggleWatch = () => {
    if (!watchKey || !job?.source) return;
    if (isWatched(watchKey)) {
      unwatch(watchKey);
      return;
    }
    watch({ id: watchKey, kind, url: url ?? undefined, query: q ?? undefined, product: product ?? undefined,
      title: job.source.title, imageUrl: job.source.image_url ?? best?.listing.image_url ?? null },
    best && job.state === 'completed' ? { at: job.completed_at ?? new Date().toISOString(),
      totalSen: best.cost.totalSen, platform: best.listing.platform } : undefined);
  };

  const toggleBasket = () => {
    if (!watchKey || !job?.source || job.state !== 'completed') return;
    if (basket.has(watchKey)) {
      removeFromBasket(watchKey);
      return;
    }
    putInBasket({ id: watchKey, kind, url: url ?? undefined, query: q ?? undefined, product: product ?? undefined,
      title: job.source.title, imageUrl: job.source.image_url ?? best?.listing.image_url ?? null,
      options: optionsFrom(results) });
  };

  const refresh = async () => {
    if (!url && !q) return;
    setRefreshing(true);
    try {
      if (url) {
        const newJobId = await compareLink(url, true);
        router.replace({ pathname: '/results/[jobId]', params: { jobId: newJobId, url } });
      } else if (q) {
        const newJobId = await compareText(q, true);
        router.replace({ pathname: '/results/[jobId]', params: { jobId: newJobId, q } });
      }
    } finally {
      setRefreshing(false);
    }
  };

  if (error || job?.state === 'failed') {
    return (
      <Page>
        <Breadcrumb title={t('Comparison')} />
        <Card style={styles.failed}>
          <Ionicons name="alert-circle-outline" size={40} color={c.danger} />
          <Notice tone="danger">{job?.error ?? error}</Notice>
          <View style={styles.row}>
            <Button label={t('Back to search')} icon="arrow-back" onPress={() => router.navigate('/')} />
            {url && <Button variant="outline" label={t('Try again')} icon="refresh" onPress={refresh} loading={refreshing} />}
          </View>
        </Card>
      </Page>
    );
  }

  const bestTotal = best?.cost.totalSen ?? Number.POSITIVE_INFINITY;
  const cheaperPossible = results.filter((r) => matchTier(r.match) === 'possible' && r.cost.totalSen < bestTotal).length;
  const bestDeal = (
    <View style={{ gap: 12 }}>
      <BestDealCard best={best} source={source} cheaperPossible={cheaperPossible} searching={searching} />
      <BuyingAdvice advice={job?.advice} pending={job?.enrichment === 'pending'} />
    </View>
  );
  const vouchersPanel = voucherPlatforms.length > 0 && (
    <VoucherPanel platforms={voucherPlatforms} vouchers={vouchers} onChange={setVoucher} />
  );
  const progress = job && <PlatformProgress job={job} />;

  return (
    <View style={styles.screen}>
    <Page contentStyle={compareItems.length || (!wide && best) ? styles.trayRoom : undefined}
      onRefresh={url || q ? refresh : undefined} refreshing={refreshing}>
      <Breadcrumb title={job?.source?.title ?? t('Comparison')} />
      {shareNote && <Notice tone="success">{shareNote}</Notice>}
      {isDemo && <Notice tone="warning">{t('Demo data: these are sample listings, not live prices.')}</Notice>}

      <View style={[styles.layout, wide && styles.layoutWide]}>
        <View style={styles.main}>
          {job?.source ? (
            <FadeInUp>
              <SourceCard source={job.source} photo={photo} onRefresh={url || q ? refresh : undefined} refreshing={refreshing}
                watched={watchKey ? isWatched(watchKey) : false} onToggleWatch={watchKey ? toggleWatch : undefined}
                inBasket={watchKey ? basket.has(watchKey) : false}
                onToggleBasket={watchKey ? toggleBasket : undefined} searching={job?.state !== 'completed'}
                onShare={best && !searching ? share : undefined}>
                {progress}
              </SourceCard>
            </FadeInUp>
          ) : (
            <Card>
              <View style={styles.row}>
                <Skeleton style={{ width: 132, height: 132, borderRadius: radius.lg }} />
                <View style={[styles.flex, { gap: space.sm }]}>
                  <Skeleton style={{ height: 14, width: '40%' }} />
                  <Skeleton style={{ height: 22, width: '85%' }} />
                  <Text style={{ color: c.textMuted }}>
                    {photo ? t('Identifying your photo…') : t('Reading the product…')}
                  </Text>
                </View>
              </View>
              {progress}
            </Card>
          )}

          {!wide && bestDeal}

          <View style={styles.toolbar}>
            <View style={styles.tabs} role="tablist">
              {(['all', 'strong', 'possible', 'low'] as Filter[]).map((f) => (counts[f] > 0 || f === 'all') && (
                <FilterTab key={f} label={t({ all: 'All results', strong: 'Strong', possible: 'Possible', low: 'Low' }[f])}
                  count={counts[f]} active={filter === f} onPress={() => setFilter(f)} />
              ))}
            </View>
            <View style={styles.row}>
              <ViewToggle icon="grid-outline" label={t('Cards')} active={view === 'cards'} onPress={() => setView('cards')} />
              <ViewToggle icon="list-outline" label={t('Table')} active={view === 'table'} onPress={() => setView('table')} />
            </View>
          </View>
          {results.length > 0 && (
            <RefineBar results={byTier} filters={filters} onChange={setFilters} sort={sort} onSort={setSort}
              strongFirst={strongFirst} onStrongFirst={setStrongFirst}
              onCompareTop={filters.onePerMarketplace && shown.length > 1 ? compareTop : undefined} />
          )}
          <Text style={[styles.explain, { color: c.textMuted }]}>
            {refined
              ? t('Showing {shown} of {total}. Rank numbers still show each result\'s place by true total.', { shown: shown.length, total: byTier.length })
              : t('Ranked by true total in RM (price, discounts, vouchers, shipping and SST). Strong matches first.')}
          </Text>

          {bestHidden && best && shown.length > 0 && (
            <Notice>
              {cheapestShown
                ? t('Cheapest with your filters: {total} on {platform}, {extra} more than the Best Deal ({best} on {bestPlatform}).', {
                  total: formatRM(cheapestShown.cost.totalSen), platform: PLATFORMS[cheapestShown.listing.platform].name,
                  extra: formatRM(cheapestShown.cost.totalSen - best.cost.totalSen), best: formatRM(best.cost.totalSen),
                  bestPlatform: PLATFORMS[best.listing.platform].name })
                : t('No strong match meets your filters. The Best Deal is {best} on {bestPlatform}.', {
                  best: formatRM(best.cost.totalSen), bestPlatform: PLATFORMS[best.listing.platform].name })}
            </Notice>
          )}

          {job?.warnings.filter((w) => !blocked.some(([p]) => w.includes(PLATFORMS[p].name))).map((w) => (
            <Notice key={w} tone="warning">{w}</Notice>
          ))}

          {view === 'table' && shown.length > 0 ? (
            <ResultsTable results={shown} selected={selectedView?.key} onSelect={setSelected} sort={sort} onSort={setSort} />
          ) : (
            <Grid minItemWidth={210} maxColumns={wide ? 3 : 2}>
              {[
                ...shown.map((r, i) => (
                  <FadeInUp key={r.key} delay={Math.min(i, 6) * 50} style={styles.fill}>
                    <ResultCard view={r} selected={wide && r.key === selectedView?.key} expanded={!wide && r.key === selected}
                      onSelect={() => setSelected(!wide && r.key === selected ? undefined : r.key)}
                      compared={compareKeys.includes(r.key)} onCompare={() => toggleCompare(r.key)} note={valueNote(r)} />
                  </FadeInUp>
                )),
                ...(filter === 'all' && !refined ? Array.from({ length: Math.min(running, 3) }, (_, i) => <ResultSkeleton key={`s${i}`} />) : []),
                ...(filter === 'all' && chips.length === 0 ? blocked.map(([p, s]) => (
                  <BlockedCard key={`b${p}`} platform={p} needsCheck={s.needs_check}
                    message={s.message ?? t('{platform} is unavailable right now.', { platform: PLATFORMS[p].name })} />
                )) : []),
              ]}
            </Grid>
          )}
          {!searching && results.length === 0 && (
            <Card style={styles.empty}>
              <Ionicons name="search-outline" size={34} color={c.textMuted} />
              <Text style={[styles.emptyTitle, { color: c.text }]}>{t('No comparable listings were found')}</Text>
              <Text style={[styles.noteText, { color: c.textMuted }]}>
                {t('Try a shorter product name (brand and model, e.g. "Anker A1638"), another link, or a photo of the product.')}
              </Text>
              <Button label={t('New search')} icon="search" onPress={() => { router.navigate('/'); focusSearch(); }} />
            </Card>
          )}
          {!searching && results.length > 0 && shown.length === 0 && (
            <Card style={styles.empty}>
              <Ionicons name="funnel-outline" size={30} color={c.textMuted} />
              <Text style={[styles.noteText, { color: c.textMuted, textAlign: 'center' }]}>
                {t('No results match these filters. Clear a filter to see more.')}
              </Text>
              <View style={[styles.row, { justifyContent: 'center' }]}>
                {relax && (
                  <Button label={t('Remove “{filter}” to see {count}', {
                    filter: relax.chip.kind === 'text' ? relax.chip.text : chipLabel(relax.chip), count: relax.count })}
                    icon="close" onPress={() => setFilters(removeChip(filters, relax.chip))} />
                )}
                <Button variant="outline" label={t('Clear all filters')} icon="refresh"
                  onPress={() => setFilters({ ...EMPTY_FILTERS })} />
              </View>
            </Card>
          )}

          {job && <ExchangeRateNote job={job} />}
          {!wide && vouchersPanel}
        </View>

        {wide && (
          <View style={styles.side}>
            {bestDeal}
            {vouchersPanel}
            <Card>
              <View style={styles.row}>
                <Ionicons name="information-circle-outline" size={18} color={c.textMuted} aria-hidden />
                <Text style={[styles.noteTitle, { color: c.text }]}>{t('Note')}</Text>
              </View>
              <Text style={[styles.noteText, { color: c.textMuted }]}>
                {t('Prices, discounts and delivery fees change often, and estimated shipping may differ from checkout. Check the seller\'s page before you buy.')}
              </Text>
            </Card>
            {/* Only the selected listing's breakdown stays in view while the results scroll: pinning the whole column
                hid everything below the window until the end of the page. */}
            {selectedView && <View style={styles.pinned}><BreakdownCard view={selectedView} /></View>}
          </View>
        )}
      </View>
    </Page>
    {!wide && best && !compareItems.length && <BuyBar best={best} />}
    <CompareTray items={compareItems} onOpen={() => setComparing(true)} onClear={() => setCompareKeys([])} />
    <CompareSheet items={compareItems} visible={comparing && compareItems.length > 1} onClose={() => setComparing(false)}
      onRemove={(key) => setCompareKeys((keys) => keys.filter((k) => k !== key))} />
    </View>
  );
}

/** The Best value line on a card: how it compares with the cheapest strong match shown. */
function valueText(reason: ReturnType<typeof valueReason>): string | undefined {
  if (!reason) return undefined;
  if (reason.kind === 'cheapest') return t('Cheapest strong match');
  const amount = formatRM(reason.extraSen);
  if (!reason.facts.length) return t('{amount} more than the cheapest', { amount });
  const facts = reason.facts.map((f) => (f.kind === 'rating' ? `${f.rating.toFixed(1)}★`
    : f.kind === 'official' ? t('official store')
      : f.days <= 1 ? t('arrives tomorrow') : t('arrives in {days} days', { days: f.days })));
  return t('{amount} more than the cheapest, but {facts}', { amount, facts: facts.join(', ') });
}

/** Phones: the best deal stays one tap away while scrolling through results. */
function BuyBar({ best }: { best: ResultView }) {
  const c = useColors();
  return (
    <View style={[styles.buyBar, { backgroundColor: c.surface, borderColor: c.border }]} accessibilityRole="toolbar">
      <View style={styles.buyInfo}>
        <Text style={[styles.buyLabel, { color: c.textMuted }]}>{t('Best deal')}</Text>
        <View style={styles.row}>
          <PlatformLogo platform={best.listing.platform} size={14} />
          <Text style={[styles.buyTotal, { color: c.success }]}>{formatRM(best.cost.totalSen)}</Text>
        </View>
      </View>
      {/* the logo beside the total names the marketplace; a short label keeps the bar inside 360 px */}
      <Button label={t('Buy')} icon="open-outline" variant="success"
        accessibilityLabel={t('Buy on {platform}', { platform: PLATFORMS[best.listing.platform].name })}
        onPress={() => openListing(best.listing.platform, best.listing.product_url)} />
    </View>
  );
}

function Breadcrumb({ title }: { title: string }) {
  const c = useColors();
  return (
    <View style={styles.breadcrumb}>
      <Link href="/" style={[styles.crumb, { color: c.primary }]}>{t('Compare')}</Link>
      <Ionicons name="chevron-forward" size={14} color={c.textMuted} aria-hidden />
      <Text style={[styles.crumb, styles.flex, { color: c.textMuted }]} numberOfLines={1}>{title}</Text>
    </View>
  );
}

function FilterTab({ label, count, active, onPress }: { label: string; count: number; active: boolean; onPress: () => void }) {
  const c = useColors();
  return (
    <Pressable role="tab" accessibilityState={{ selected: active }} onPress={onPress}
      style={[styles.tab, { backgroundColor: active ? c.primary : c.surface, borderColor: active ? c.primary : c.border }]}>
      <Text style={[styles.tabText, { color: active ? c.onPrimary : c.text }]}>{label}</Text>
      <View style={[styles.count, { backgroundColor: active ? 'rgba(255,255,255,0.25)' : c.surfaceMuted }]}>
        <Text style={[styles.countText, { color: active ? c.onPrimary : c.textMuted }]}>{count}</Text>
      </View>
    </Pressable>
  );
}

function ViewToggle({ icon, label, active, onPress }: { icon: IconName; label: string; active: boolean; onPress: () => void }) {
  const c = useColors();
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`${label} view`} accessibilityState={{ selected: active }}
      onPress={onPress}
      style={[styles.toggle, { backgroundColor: active ? c.primarySoft : 'transparent', borderColor: c.border }]}>
      <Ionicons name={icon} size={18} color={active ? c.primary : c.textMuted} />
    </Pressable>
  );
}

function BreakdownCard({ view }: { view: ResultView }) {
  return (
    <Card>
      <CostBreakdown view={view} />
      {!view.isBestDeal && (
        <Button variant="outline" label={t('Buy on {platform}', { platform: PLATFORMS[view.listing.platform].name })} icon="open-outline"
          onPress={() => openListing(view.listing.platform, view.listing.product_url)} />
      )}
    </Card>
  );
}

function ExchangeRateNote({ job }: { job: ComparisonJob }) {
  const c = useColors();
  const rates = new Map<string, CurrencyRate>();
  for (const r of job.results) {
    if (r.landed_cost.fx) rates.set(r.landed_cost.fx.from_currency, r.landed_cost.fx);
  }
  if (rates.size === 0) return null;
  return (
    <View style={styles.fx}>
      {[...rates.values()].map((rate) => (
        <View key={rate.from_currency} style={styles.row}>
          <Ionicons name="swap-horizontal" size={14} color={c.textMuted} aria-hidden />
          <Text style={[styles.fxText, { color: c.textMuted }]}>
            {t('Exchange rate used: 1 {from} = {rate} MYR · updated {when}', { from: rate.from_currency, rate: Number(rate.rate).toFixed(4), when: formatDateTime(rate.retrieved_at) })}
            {rate.is_stale ? ` ${t('(couldn’t refresh, using last known rate)')}` : ''}
          </Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  fill: fillHeight,
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, flexWrap: 'wrap' },
  layout: { gap: space.lg },
  layoutWide: { flexDirection: 'row', alignItems: 'flex-start' },
  // grows beside the side column on wide screens; content-sized in the phone's column (flex: 1 would collapse)
  main: { flexGrow: 1, flexShrink: 1, gap: space.md, minWidth: 0 },
  // On the web the side column (best deal, breakdown) stays in view while the results scroll.
  side: { width: 350, gap: space.md, alignSelf: 'stretch' },
  pinned: Platform.OS === 'web' ? ({ position: 'sticky', top: space.lg } as object) : {},
  screen: { flex: 1 },
  buyBar: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center',
    justifyContent: 'space-between', gap: space.md, paddingHorizontal: space.lg, paddingVertical: space.sm,
    borderTopWidth: 1, shadowColor: '#000', shadowOpacity: 0.12, shadowRadius: 12, shadowOffset: { width: 0, height: -4 },
    elevation: 8 },
  buyInfo: { gap: 2 },
  buyLabel: { fontSize: 11, fontWeight: '700', textTransform: 'uppercase' },
  buyTotal: { fontSize: 20, fontWeight: '900' },
  trayRoom: { paddingBottom: 96 },
  empty: { alignItems: 'center', gap: space.sm, paddingVertical: space.xl },
  emptyTitle: { fontSize: 17, fontWeight: '800', textAlign: 'center' },
  breadcrumb: { flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: -space.sm },
  crumb: { fontSize: 13, fontWeight: '600' },
  failed: { alignItems: 'flex-start', gap: space.md, maxWidth: 640 },
  toolbar: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: space.sm,
    marginTop: space.sm },
  tabs: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, flexShrink: 1, minWidth: 0 },
  tab: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingLeft: space.md, paddingRight: 6, paddingVertical: 6,
    borderRadius: radius.pill, borderWidth: 1 },
  tabText: { fontSize: 13, fontWeight: '700' },
  count: { minWidth: 22, paddingHorizontal: 6, borderRadius: radius.pill, alignItems: 'center' },
  countText: { fontSize: 12, fontWeight: '800' },
  toggle: { width: 36, height: 36, borderRadius: radius.md, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  explain: { fontSize: 13, lineHeight: 19 },
  fx: { gap: 4 },
  fxText: { fontSize: 12 },
  noteTitle: { fontSize: 15, fontWeight: '700' },
  noteText: { fontSize: 13, lineHeight: 18 },
});
