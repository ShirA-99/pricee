import { StyleSheet, Text, View } from 'react-native';

import { formatAmount, formatRM } from '@/lib/money';
import { PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import { ago } from '@/lib/time';
import { space, useColors } from '@/theme';
import { t } from '@/i18n';

function Row({ label, value, note, emphasis, positive }: {
  label: string;
  value: string;
  note?: string;
  emphasis?: boolean;
  positive?: boolean;
}) {
  const c = useColors();
  return (
    <View style={styles.row}>
      <View style={styles.labelCol}>
        <Text style={[styles.label, { color: emphasis ? c.text : c.textMuted }, emphasis && styles.bold]}>{label}</Text>
        {note ? <Text style={[styles.note, { color: c.textMuted }]}>{note}</Text> : null}
      </View>
      <Text
        style={[
          styles.value,
          { color: positive ? c.success : c.text },
          emphasis && [styles.total, { color: c.success }],
        ]}>
        {value}
      </Text>
    </View>
  );
}

/** Itemised landed cost; every row is shown even when zero so the total can be checked by hand. */
export function CostBreakdown({ view, showTitle = true }: { view: ResultView; showTitle?: boolean }) {
  const c = useColors();
  const { cost, listing } = view;
  const fxNote = cost.fx
    ? `${formatAmount(listing.original_price ?? listing.price, listing.currency)} @ ${Number(cost.fx.rate).toFixed(4)}`
    : undefined;
  const sstPercent = `${Math.round(Number(cost.sstRate) * 100)}%`;

  return (
    <View style={styles.wrap}>
      {showTitle && (
        <Text role="heading" style={[styles.title, { color: c.text }]}>
          {t('Cost breakdown')} ({PLATFORMS[listing.platform].name})
        </Text>
      )}
      <Row label={t('Item price (MYR)')} value={formatRM(cost.itemSen)} note={fxNote} />
      <Row label={t('Discount')} value={formatRM(-cost.discountSen)} positive={cost.discountSen > 0} />
      <Row label={t('Shop voucher')} value={formatRM(-cost.shopVoucherSen)} positive={cost.shopVoucherSen > 0} />
      {cost.myVoucherSen > 0 && <Row label={t('Your voucher')} value={formatRM(-cost.myVoucherSen)} positive />}
      <Row label={t('After discount')} value={formatRM(cost.afterDiscountSen)} />
      <Row label={`SST (${sstPercent})`} value={formatRM(cost.sstSen)} />
      <Row
        label={t('Shipping to Malaysia')}
        value={formatRM(cost.shippingSen)}
        note={cost.shippingEstimated ? t('Estimated from rate tables') : t('Shown by the seller')}
      />
      <View style={[styles.divider, { backgroundColor: c.border }]} />
      <Row label={t('True total (MYR)')} value={formatRM(cost.totalSen)} emphasis />
      <Text style={[styles.note, { color: c.textMuted }]}>{t('Price retrieved {when}', { when: ago(listing.retrieved_at) })}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  title: { fontSize: 16, fontWeight: '700', marginBottom: space.xs },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: space.md },
  labelCol: { flex: 1 },
  label: { fontSize: 14 },
  bold: { fontWeight: '700' },
  note: { fontSize: 12, marginTop: 2 },
  value: { fontSize: 14, fontVariant: ['tabular-nums'] },
  total: { fontSize: 18, fontWeight: '800' },
  divider: { height: 1, marginVertical: space.xs },
});
