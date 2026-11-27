import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import { radius, shadow, space, useColors } from '@/theme';

import { ListingImage } from './ListingImage';
import { MatchBadge } from './MatchBadge';
import { CountUp, Pulse } from './motion';
import { PlatformLogo } from './PlatformLogo';
import { Button, Tag } from './ui';
import { t } from '@/i18n';

/** The cheapest *strong* match, with the saving against the shopper's link. Cheaper possible matches are pointed
 * out, never headlined. The total counts up and the card pulses when a better deal arrives. */
export function BestDealCard({ best, source, cheaperPossible, searching }: {
  best: ResultView | undefined;
  source: ResultView | undefined;
  cheaperPossible: number;
  searching: boolean;
}) {
  const c = useColors();
  const checkBelow = cheaperPossible > 0 && (
    <View style={styles.checkRow}>
      <Ionicons name="alert-circle-outline" size={16} color={c.warning} aria-hidden />
      <Text style={[styles.check, { color: c.warning }]}>
        {cheaperPossible === 1
          ? t('1 cheaper possible match below: check it\'s the same model before buying.')
          : t('{n} cheaper possible matches below: check it\'s the same model before buying.', { n: cheaperPossible })}
      </Text>
    </View>
  );

  if (!best) {
    return (
      <View style={[styles.card, { backgroundColor: c.surface, borderColor: c.border }, shadow(c)]}>
        <View style={styles.heading}>
          <Ionicons name="trophy-outline" size={20} color={c.textMuted} />
          <Text style={[styles.headingText, { color: c.text }]}>{t('Best deal')}</Text>
        </View>
        <Text style={{ color: c.textMuted }}>
          {searching ? t('Looking for the lowest true total…') : t('No strong match was found, so nothing is recommended.')}
        </Text>
        {checkBelow}
      </View>
    );
  }

  const saving = source && !best.isSource ? source.cost.totalSen - best.cost.totalSen : 0;
  const savingPercent = saving > 0 && source ? ((saving / source.cost.totalSen) * 100).toFixed(1) : null;
  const name = PLATFORMS[best.listing.platform].name;

  return (
    <Pulse trigger={best.key + best.cost.totalSen}>
      <View style={[styles.card, { backgroundColor: c.surface, borderColor: c.success, borderWidth: 2 }, shadow(c, true)]}>
        <View style={[styles.banner, { backgroundColor: c.success }]}>
          <Ionicons name="trophy" size={18} color="#FFFFFF" aria-hidden />
          <Text role="heading" style={styles.bannerText}>{searching ? t('Cheapest so far') : t('Best deal')}</Text>
          {searching && <Tag label={t('Still searching')} />}
        </View>
        <View style={styles.product}>
          <ListingImage uri={best.listing.image_url} style={styles.thumb} iconSize={22} />
          <View style={styles.flex}>
            <PlatformLogo platform={best.listing.platform} size={18} />
            <Text style={[styles.title, { color: c.text }]} numberOfLines={2}>{best.listing.title}</Text>
          </View>
        </View>
        <View style={styles.tags}>
          <Tag tone="success" icon="pricetag" label={t('Lowest true total')} />
          <MatchBadge match={best.match} isSource={best.isSource} />
        </View>
        <CountUp value={best.cost.totalSen} format={formatRM} style={[styles.total, { color: c.success }]} />
        {best.cost.myVoucherSen > 0 && <Text style={{ color: c.textMuted }}>{t('Includes your voucher')}</Text>}
        {saving > 0 && source?.listing.platform && (
          <View style={[styles.save, { backgroundColor: c.successSoft }]}>
            <Text style={[styles.saveText, { color: c.text }]}>
              {t('You save')}{' '}
              <CountUp value={saving} format={formatRM} style={[styles.saveAmount, { color: c.sale }]} /> ({savingPercent}%)
              {' '}{t('vs your {platform} link', { platform: PLATFORMS[source.listing.platform].name })}
            </Text>
          </View>
        )}
        {best.isSource && !searching && (
          <Text style={{ color: c.text }}>{t('Your link is the cheapest strong match found.')}</Text>
        )}
        {checkBelow}
        <Button variant="success" size="lg" label={t('Buy on {platform}', { platform: name })} icon="open-outline"
          onPress={() => openListing(best.listing.platform, best.listing.product_url)}
          accessibilityHint={`Opens this product in the ${name} app or website`} />
      </View>
    </Pulse>
  );
}

const styles = StyleSheet.create({
  card: { borderWidth: 1, borderRadius: radius.lg, padding: space.lg, gap: space.md, overflow: 'hidden' },
  heading: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  headingText: { fontSize: 18, fontWeight: '800' },
  banner: { flexDirection: 'row', alignItems: 'center', gap: space.sm, marginHorizontal: -space.lg,
    marginTop: -space.lg, paddingHorizontal: space.lg, paddingVertical: space.sm + 2 },
  bannerText: { color: '#FFFFFF', fontSize: 16, fontWeight: '900', flex: 1 },
  product: { flexDirection: 'row', gap: space.md, alignItems: 'center' },
  thumb: { width: 64, height: 64, borderRadius: radius.md, backgroundColor: '#FFFFFF' },
  flex: { flex: 1, minWidth: 0, gap: 4 },
  title: { fontSize: 14, lineHeight: 19 },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  total: { fontSize: 36, fontWeight: '900', fontVariant: ['tabular-nums'], letterSpacing: -0.5 },
  save: { borderRadius: radius.md, padding: space.sm + 2 },
  saveText: { fontSize: 14, lineHeight: 20 },
  saveAmount: { fontWeight: '900' },
  checkRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 6 },
  check: { flex: 1, fontSize: 13, lineHeight: 18 },
});
