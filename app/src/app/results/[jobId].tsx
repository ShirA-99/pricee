import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useMemo, useState } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { compareLink } from '@/api/client';
import type { ComparisonJob, CurrencyRate } from '@/api/types';
import { BestDealCard } from '@/components/BestDealCard';
import { CostBreakdown } from '@/components/CostBreakdown';
import { PlatformProgress } from '@/components/PlatformProgress';
import { ResultCard } from '@/components/ResultCard';
import { ResultsTable } from '@/components/ResultsTable';
import { SourceCard } from '@/components/SourceCard';
import { Button, Card, Notice } from '@/components/ui';
import { VoucherPanel } from '@/components/VoucherPanel';
import { openListing } from '@/lib/openListing';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import { matchTier, rankWithMyVouchers, type ListingKey } from '@/lib/ranking';
import { formatDateTime } from '@/lib/time';
import { useComparison } from '@/lib/useComparison';
import { useMyVouchers } from '@/lib/useMyVouchers';
import { space, useColors, WIDE_BREAKPOINT } from '@/theme';

export default function ResultsScreen() {
  const c = useColors();
  const { jobId, url } = useLocalSearchParams<{ jobId: string; url?: string }>();
  const { job, error } = useComparison(jobId);
  const { vouchers, setVoucher } = useMyVouchers();
  const { width } = useWindowDimensions();
  const wide = width >= WIDE_BREAKPOINT;
  const [selected, setSelected] = useState<ListingKey | undefined>();
  const [expanded, setExpanded] = useState<ListingKey | undefined>();
  const [refreshing, setRefreshing] = useState(false);

  const results = useMemo(() => rankWithMyVouchers(job?.results ?? [], vouchers), [job?.results, vouchers]);
  const best = results.find((r) => r.isBestDeal);
  const source = results.find((r) => r.isSource);
  const selectedView = results.find((r) => r.key === selected) ?? best ?? results[0];
  const searching = !job || job.state === 'pending' || job.state === 'running';
  const isDemo = results.some((r) => r.listing.title.startsWith('[DEMO]'));
  const voucherPlatforms = PLATFORM_ORDER.filter((p) => results.some((r) => r.listing.platform === p));

  const refresh = async () => {
    if (!url) return;
    setRefreshing(true);
    try {
      const newJobId = await compareLink(url, true);
      router.replace({ pathname: '/results/[jobId]', params: { jobId: newJobId, url } });
    } finally {
      setRefreshing(false);
    }
  };

  const header = <Stack.Screen options={{ title: 'Comparison' }} />;

  if (error || job?.state === 'failed') {
    return (
      <View style={[styles.center, { backgroundColor: c.background }]}>
        {header}
        <View style={styles.narrowColumn}>
          <Notice tone="danger">{job?.error ?? error}</Notice>
          <Button label="Try another link" onPress={() => router.back()} />
        </View>
      </View>
    );
  }

  if (!job) {
    return (
      <View style={[styles.center, { backgroundColor: c.background }]}>
        {header}
        <ActivityIndicator size="large" color={c.primary} />
        <Text style={{ color: c.textMuted }}>Reading the product…</Text>
      </View>
    );
  }

  const bestTotal = best?.cost.totalSen ?? Number.POSITIVE_INFINITY;
  const cheaperPossible = results.filter((r) => matchTier(r.match) === 'possible' && r.cost.totalSen < bestTotal).length;
  const bestDeal = (
    <BestDealCard best={best} source={source} cheaperPossible={cheaperPossible} searching={searching} />
  );
  const vouchersPanel = voucherPlatforms.length > 0 && (
    <VoucherPanel platforms={voucherPlatforms} vouchers={vouchers} onChange={setVoucher} />
  );

  return (
    <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.page}>
      {header}
      <View style={[styles.layout, wide && styles.layoutWide]}>
        <View style={styles.main}>
          {isDemo && <Notice tone="warning">Demo data: these are sample listings, not live prices.</Notice>}
          <PlatformProgress job={job} />
          {!wide && bestDeal}
          {job.source ? (
            <SourceCard source={job.source} onRefresh={url ? refresh : undefined} refreshing={refreshing} />
          ) : (
            <Card>
              <ActivityIndicator color={c.primary} />
            </Card>
          )}
          <Notice>
            Ranked by the lowest true total cost in MYR (item price, discounts, shop vouchers, shipping, currency
            conversion and SST): strong matches first, then possible matches to check, then low matches.
          </Notice>
          {job.warnings.map((w) => (
            <Notice key={w} tone="warning">
              {w}
            </Notice>
          ))}

          {results.length === 0 && searching && (
            <Card style={styles.waiting}>
              <ActivityIndicator color={c.primary} />
              <Text style={{ color: c.textMuted }}>Results appear here as each platform responds…</Text>
            </Card>
          )}

          {wide ? (
            results.length > 0 && <ResultsTable results={results} selected={selectedView?.key} onSelect={setSelected} />
          ) : (
            results.map((r) => (
              <ResultCard
                key={r.key}
                view={r}
                expanded={expanded === r.key}
                onToggle={() => setExpanded(expanded === r.key ? undefined : r.key)}
              />
            ))
          )}

          <ExchangeRateNote job={job} />
          {!wide && vouchersPanel}
        </View>

        {wide && (
          <View style={styles.side}>
            {bestDeal}
            {selectedView && (
              <Card>
                <CostBreakdown view={selectedView} />
                {!selectedView.isBestDeal && (
                  <Button
                    variant="outline"
                    label={`Buy on ${PLATFORMS[selectedView.listing.platform].name}`}
                    icon="open-outline"
                    onPress={() => openListing(selectedView.listing.platform, selectedView.listing.product_url)}
                  />
                )}
              </Card>
            )}
            {vouchersPanel}
            <Card>
              <Text style={[styles.noteTitle, { color: c.text }]}>Note</Text>
              <Text style={[styles.noteText, { color: c.textMuted }]}>
                Prices, discounts and delivery fees change often, and estimated shipping may differ from checkout.
                Check the seller&apos;s page before you buy.
              </Text>
            </Card>
          </View>
        )}
      </View>
    </ScrollView>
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
        <Text key={rate.from_currency} style={[styles.fxText, { color: c.textMuted }]}>
          Exchange rate used: 1 {rate.from_currency} = {Number(rate.rate).toFixed(4)} MYR · updated{' '}
          {formatDateTime(rate.retrieved_at)}
          {rate.is_stale ? ' (couldn’t refresh, using last known rate)' : ''}
        </Text>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  page: { paddingHorizontal: space.lg, paddingVertical: space.lg, alignItems: 'center' },
  layout: { width: '100%', maxWidth: 1320, gap: space.lg },
  layoutWide: { flexDirection: 'row', alignItems: 'flex-start' },
  main: { flex: 1, gap: space.md, minWidth: 0 },
  side: { width: 340, gap: space.md },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: space.md, padding: space.lg },
  narrowColumn: { width: '100%', maxWidth: 480, gap: space.md },
  waiting: { alignItems: 'center' },
  fx: { gap: 2 },
  fxText: { fontSize: 12 },
  noteTitle: { fontSize: 15, fontWeight: '700' },
  noteText: { fontSize: 13, lineHeight: 18 },
});
