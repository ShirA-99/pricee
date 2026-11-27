import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { compareLink, compareText, getComparison } from '@/api/client';
import { ListingImage } from '@/components/ListingImage';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Page } from '@/components/shell/Page';
import { Button, Card, Notice, SectionTitle, Tag } from '@/components/ui';
import {
  clearBasket, optionsFrom, planBasket, putInBasket, removeFromBasket, useBasket, type BasketItem, type BasketPlan,
} from '@/lib/basket';
import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import { rankWithMyVouchers } from '@/lib/ranking';
import { focusSearch } from '@/lib/searchFocus';
import { ago } from '@/lib/time';
import { space, useColors } from '@/theme';

const PAUSE_MS = 4000; // between re-checks, so no marketplace sees a burst

async function recheck(item: BasketItem): Promise<void> {
  const jobId = item.kind === 'link' && item.url ? await compareLink(item.url, true) : await compareText(item.query ?? item.title, true);
  for (let i = 0; i < 90; i++) {
    const job = await getComparison(jobId);
    if (job.state === 'completed') {
      await putInBasket({ ...item, options: optionsFrom(rankWithMyVouchers(job.results, {})) });
      return;
    }
    if (job.state === 'failed') return;
    await new Promise((r) => setTimeout(r, 1000));
  }
}

export default function BasketScreen() {
  const c = useColors();
  const { items } = useBasket();
  const [busy, setBusy] = useState<string | null>(null);
  const { plans, unmatched } = planBasket(items);
  const worst = plans.length ? Math.max(...plans.map((p) => p.totalSen)) : 0;

  const refreshAll = async () => {
    for (const [i, item] of items.entries()) {
      setBusy(`Checking ${i + 1} of ${items.length}: ${item.title}`);
      await recheck(item).catch(() => {});
      if (i < items.length - 1) await new Promise((r) => setTimeout(r, PAUSE_MS));
    }
    setBusy(null);
  };

  return (
    <Page>
      <SectionTitle action={items.length > 0 ? (
        <View style={styles.row}>
          <Button size="sm" variant="outline" label="Refresh all prices" icon="refresh" onPress={refreshAll}
            loading={busy !== null} />
          <Button size="sm" variant="ghost" label="Clear" icon="trash-outline" onPress={() => clearBasket()} />
        </View>
      ) : undefined}>Basket</SectionTitle>
      <Text style={[styles.muted, { color: c.textMuted }]}>
        The cheapest way to buy several products: across marketplaces, or all from one. Saved on this device only.
      </Text>
      {busy && <Notice>{busy}</Notice>}

      {items.length === 0 ? (
        <Card style={styles.empty}>
          <Ionicons name="basket-outline" size={34} color={c.primary} />
          <Text style={[styles.title, { color: c.text }]}>Your basket is empty</Text>
          <Text style={[styles.muted, { color: c.textMuted }]}>
            Compare a product, then tap &quot;Add to basket&quot;. Add a few and Pricee works out the cheapest way to buy
            them all.
          </Text>
          <Button label="Compare a product" icon="search" onPress={() => { router.navigate('/'); focusSearch(); }} />
        </Card>
      ) : (
        <>
          {plans.map((plan, i) => (
            <PlanCard key={plan.key} plan={plan} best={i === 0} savingSen={worst - plan.totalSen} />
          ))}
          {unmatched.length > 0 && (
            <Notice tone="warning">
              No strong match for: {unmatched.map((i) => i.title).join(', ')}. They are left out of the totals.
            </Notice>
          )}
          <SectionTitle>Items ({items.length})</SectionTitle>
          {items.map((item) => (
            <Card key={item.id} style={styles.item}>
              <ListingImage uri={item.imageUrl ?? undefined} style={styles.thumb} />
              <View style={styles.grow}>
                <Text style={[styles.itemTitle, { color: c.text }]} numberOfLines={2}>{item.title}</Text>
                <Text style={[styles.muted, { color: c.textMuted }]}>
                  {item.options.length} strong match{item.options.length === 1 ? '' : 'es'} · checked {ago(item.checkedAt)}
                </Text>
              </View>
              <Button size="sm" variant="ghost" label="Remove" icon="close" onPress={() => removeFromBasket(item.id)} />
            </Card>
          ))}
        </>
      )}
    </Page>
  );
}

function PlanCard({ plan, best, savingSen }: { plan: BasketPlan; best: boolean; savingSen: number }) {
  const c = useColors();
  const name = plan.kind === 'cheapest' ? 'Cheapest overall' : `Everything from ${PLATFORMS[plan.platform!].name}`;
  const marketplaces = new Set(plan.lines.map((l) => l.option.platform)).size;
  return (
    <Card style={[styles.plan, best && { borderColor: c.primary, borderWidth: 2 }]}>
      <View style={styles.planHead}>
        <View style={styles.grow}>
          <Text style={[styles.title, { color: c.text }]}>{name}</Text>
          <Text style={[styles.muted, { color: c.textMuted }]}>
            {plan.lines.length} item{plan.lines.length === 1 ? '' : 's'} · {marketplaces} marketplace{marketplaces === 1 ? '' : 's'}
            {plan.shippingSavedSen > 0 ? ` · RM${(plan.shippingSavedSen / 100).toFixed(2)} shipping saved (same seller)` : ''}
          </Text>
        </View>
        <View style={styles.right}>
          {best && <Tag tone="success" icon="trophy" label="Best plan" />}
          <Text style={[styles.total, { color: best ? c.success : c.text }]}>{formatRM(plan.totalSen)}</Text>
          {savingSen > 0 && <Text style={[styles.muted, { color: c.success }]}>{formatRM(savingSen)} less than the dearest plan</Text>}
        </View>
      </View>
      {plan.lines.map((line) => (
        <View key={line.item.id} style={[styles.line, { borderColor: c.border }]}>
          <PlatformLogo platform={line.option.platform} size={16} />
          <Text style={[styles.lineTitle, { color: c.text }]} numberOfLines={1}>{line.option.title}</Text>
          <Text style={[styles.lineTotal, { color: c.text }]}>
            {formatRM(line.option.totalSen - line.shippingWaivedSen)}
          </Text>
          <Button size="sm" variant="outline" label="Buy" icon="open-outline"
            onPress={() => openListing(line.option.platform, line.option.url)} />
        </View>
      ))}
    </Card>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: space.sm, flexWrap: 'wrap' },
  muted: { fontSize: 13, lineHeight: 18 },
  empty: { alignItems: 'center', gap: space.md, padding: space.xl },
  title: { fontSize: 17, fontWeight: '800' },
  plan: { gap: space.sm, marginTop: space.md },
  planHead: { flexDirection: 'row', gap: space.md, alignItems: 'flex-start' },
  right: { alignItems: 'flex-end', gap: 4 },
  total: { fontSize: 22, fontWeight: '900' },
  line: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderTopWidth: 1, paddingTop: space.sm },
  lineTitle: { flex: 1, fontSize: 13 },
  lineTotal: { fontSize: 14, fontWeight: '800' },
  item: { flexDirection: 'row', alignItems: 'center', gap: space.md, marginTop: space.sm },
  thumb: { width: 52, height: 52, borderRadius: 10 },
  grow: { flex: 1, gap: 2 },
  itemTitle: { fontSize: 14, fontWeight: '700' },
});
