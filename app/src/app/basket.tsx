import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { compareText, getComparison } from '@/api/client';
import { ListingImage } from '@/components/ListingImage';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Page } from '@/components/shell/Page';
import { Button, Card, Notice, SectionTitle, Tag } from '@/components/ui';
import {
  clearBasket, optionsFrom, planBasket, putInBasket, removeFromBasket, useBasket, type BasketItem, type BasketPlan,
} from '@/lib/basket';
import { startAgain } from '@/lib/searchAgain';
import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import { rankWithMyVouchers } from '@/lib/ranking';
import { focusSearch } from '@/lib/searchFocus';
import { ago } from '@/lib/time';
import { space, useColors } from '@/theme';
import { t } from '@/i18n';

const PAUSE_MS = 4000; // between re-checks, so no marketplace sees a burst

async function recheck(item: BasketItem): Promise<void> {
  const jobId = (await startAgain(item, true)) ?? (await compareText(item.title, true));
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
      setBusy(`${t('Checking {i} of {n}', { i: i + 1, n: items.length })}: ${item.title}`);
      await recheck(item).catch(() => {});
      if (i < items.length - 1) await new Promise((r) => setTimeout(r, PAUSE_MS));
    }
    setBusy(null);
  };

  return (
    <Page>
      <SectionTitle action={items.length > 0 ? (
        <View style={styles.row}>
          <Button size="sm" variant="outline" label={t('Refresh all prices')} icon="refresh" onPress={refreshAll}
            loading={busy !== null} />
          <Button size="sm" variant="ghost" label={t('Clear')} icon="trash-outline" onPress={() => clearBasket()} />
        </View>
      ) : undefined}>{t('Basket')}</SectionTitle>
      <Text style={[styles.muted, { color: c.textMuted }]}>
        {t('The cheapest way to buy several products: across marketplaces, or all from one. Saved on this device only.')}
      </Text>
      {busy && <Notice>{busy}</Notice>}

      {items.length === 0 ? (
        <Card style={styles.empty}>
          <Ionicons name="basket-outline" size={34} color={c.primary} />
          <Text style={[styles.title, { color: c.text }]}>{t('Your basket is empty')}</Text>
          <Text style={[styles.muted, { color: c.textMuted }]}>
            {t('Compare a product, then tap "Add to basket". Add a few and Pricee works out the cheapest way to buy them all.')}
          </Text>
          <Button label={t('Compare a product')} icon="search" onPress={() => { router.navigate('/'); focusSearch(); }} />
        </Card>
      ) : (
        <>
          {plans.map((plan, i) => (
            <PlanCard key={plan.key} plan={plan} best={i === 0} savingSen={worst - plan.totalSen} />
          ))}
          {unmatched.length > 0 && (
            <Notice tone="warning">
              {t('No strong match for: {items}. They are left out of the totals.', { items: unmatched.map((i) => i.title).join(', ') })}
            </Notice>
          )}
          <SectionTitle>{t('Items ({n})', { n: items.length })}</SectionTitle>
          {items.map((item) => (
            <Card key={item.id} style={styles.item}>
              <ListingImage uri={item.imageUrl ?? undefined} style={styles.thumb} />
              <View style={styles.grow}>
                <Text style={[styles.itemTitle, { color: c.text }]} numberOfLines={2}>{item.title}</Text>
                <Text style={[styles.muted, { color: c.textMuted }]}>
                  {t('Strong matches: {n}', { n: item.options.length })} · {t('checked {when}', { when: ago(item.checkedAt) })}
                </Text>
              </View>
              <Button size="sm" variant="ghost" label={t('Remove')} icon="close" onPress={() => removeFromBasket(item.id)} />
            </Card>
          ))}
        </>
      )}
    </Page>
  );
}

function PlanCard({ plan, best, savingSen }: { plan: BasketPlan; best: boolean; savingSen: number }) {
  const c = useColors();
  const name = plan.kind === 'cheapest' ? t('Cheapest overall') : t('Everything from {platform}', { platform: PLATFORMS[plan.platform!].name });
  const marketplaces = new Set(plan.lines.map((l) => l.option.platform)).size;
  return (
    <Card style={[styles.plan, best && { borderColor: c.primary, borderWidth: 2 }]}>
      <View style={styles.planHead}>
        <View style={styles.grow}>
          <Text style={[styles.title, { color: c.text }]}>{name}</Text>
          <Text style={[styles.muted, { color: c.textMuted }]}>
            {t('Items: {n}', { n: plan.lines.length })} · {t('Marketplaces: {n}', { n: marketplaces })}
            {plan.shippingSavedSen > 0 ? ` · ${t('{amount} shipping saved (same seller)', { amount: formatRM(plan.shippingSavedSen) })}` : ''}
          </Text>
        </View>
        <View style={styles.right}>
          {best && <Tag tone="success" icon="trophy" label={t('Best plan')} />}
          <Text style={[styles.total, { color: best ? c.success : c.text }]}>{formatRM(plan.totalSen)}</Text>
          {savingSen > 0 && <Text style={[styles.muted, styles.saving, { color: c.success }]}>{t('{amount} less than the dearest plan', { amount: formatRM(savingSen) })}</Text>}
        </View>
      </View>
      {plan.lines.map((line) => (
        <View key={line.item.id} style={[styles.line, { borderColor: c.border }]}>
          <PlatformLogo platform={line.option.platform} size={16} />
          <Text style={[styles.lineTitle, { color: c.text }]} numberOfLines={1}>{line.option.title}</Text>
          <Text style={[styles.lineTotal, { color: c.text }]}>
            {formatRM(line.option.totalSen - line.shippingWaivedSen)}
          </Text>
          <Button size="sm" variant="outline" label={t('Buy')} icon="open-outline"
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
  // the price column never takes more than half the card, so plan names don't break mid-word on a phone
  right: { alignItems: 'flex-end', gap: 4, maxWidth: '50%' },
  saving: { textAlign: 'right' },
  total: { fontSize: 22, fontWeight: '900' },
  line: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderTopWidth: 1, paddingTop: space.sm },
  lineTitle: { flex: 1, fontSize: 13 },
  lineTotal: { fontSize: 14, fontWeight: '800' },
  item: { flexDirection: 'row', alignItems: 'center', gap: space.md, marginTop: space.sm },
  thumb: { width: 52, height: 52, borderRadius: 10 },
  grow: { flex: 1, gap: 2 },
  itemTitle: { fontSize: 14, fontWeight: '700' },
});
