import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { PlatformId } from '@/api/types';
import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import { compactCount, deliveryText } from '@/lib/refine';
import { fillHeight, radius, space, useColors } from '@/theme';

import { ResumeButton } from './CheckBanner';
import { CostBreakdown } from './CostBreakdown';
import { ListingImage } from './ListingImage';
import { MatchBadge } from './MatchBadge';
import { PriceWarning } from './PriceWarning';
import { ReviewInsights } from './ReviewInsights';
import { HoverCard, Skeleton } from './motion';
import { PlatformLogo } from './PlatformLogo';
import { Button, RankBadge, Tag } from './ui';
import { WhyMatch } from './WhyMatch';
import { t } from '@/i18n';

/** A result as a storefront product card: photo, rank, platform, true total, match; breakdown on demand. */
export function ResultCard({ view, selected, expanded, onSelect, compared = false, onCompare, note }: {
  view: ResultView;
  selected: boolean;
  expanded: boolean; // show the breakdown inside the card (phones)
  onSelect: () => void;
  compared?: boolean; // ticked for side-by-side comparison
  onCompare?: () => void;
  note?: string; // e.g. the Best value reason
}) {
  const c = useColors();
  const name = PLATFORMS[view.listing.platform].name;
  const { cost } = view;
  const borderColor = view.isBestDeal ? c.success : selected ? c.primary : c.border;
  const [why, setWhy] = useState(false);
  return (
    // Not a button itself (it contains buttons); clicking anywhere selects it, and "Details" does the same by keyboard.
    <HoverCard onPress={onSelect} accessible={false}
      style={[styles.card, { backgroundColor: c.surface, borderColor, borderWidth: view.isBestDeal || selected ? 2 : 1 },
        view.match.low_confidence && styles.dimmed]}>
      <View style={[styles.imageBox, { backgroundColor: '#FFFFFF' }]}>
        <ListingImage uri={view.listing.image_url} style={styles.image} transition={200} label={view.listing.title}
          iconSize={40} />
        <View style={styles.rank}><RankBadge rank={view.rank} /></View>
        {view.isBestDeal && <View style={styles.best}><Tag tone="success" icon="trophy" label={t('Best deal')} /></View>}
        {view.isSource && !view.isBestDeal && <View style={styles.best}><Tag label={t('Your link')} /></View>}
      </View>
      <View style={styles.body}>
        <PlatformLogo platform={view.listing.platform} size={15} />
        <Text style={[styles.title, { color: c.text }]} numberOfLines={2}>{view.listing.title}</Text>
        <TrustLines view={view} />
        <Text style={[styles.total, { color: view.isBestDeal ? c.success : c.text }]}>{formatRM(cost.totalSen)}</Text>
        {note && (
          <View style={styles.note}>
            <Ionicons name="sparkles-outline" size={13} color={c.primary} aria-hidden />
            <Text style={[styles.noteText, { color: c.primary }]}>{note}</Text>
          </View>
        )}
        <Text style={[styles.small, { color: c.textMuted }]} numberOfLines={2}>
          {t('Item')} {formatRM(cost.afterDiscountSen)} · {t('Ship')} {formatRM(cost.shippingSen)}
          {cost.shippingEstimated ? ` (${t('est.')})` : ''} · SST {formatRM(cost.sstSen)}
        </Text>
        <PriceWarning match={view.match} />
        {view.insight && (view.insight.count > 0 || view.insight.pros.length > 0 || view.insight.cons.length > 0) && (
          <ReviewInsights insight={view.insight} />
        )}
        <View style={styles.matchRow}>
          <MatchBadge match={view.match} isSource={view.isSource} />
          {!view.isSource && (
            <Pressable onPress={() => setWhy((w) => !w)} accessibilityRole="button" hitSlop={6}
              accessibilityState={{ expanded: why }} accessibilityLabel={t('Why this match')}>
              <Text style={[styles.whyLink, { color: c.primary }]}>{why ? t('Hide why') : t('Why this match?')}</Text>
            </Pressable>
          )}
        </View>
        {why && (
          <View style={[styles.details, { borderColor: c.border }]}>
            <WhyMatch match={view.match} />
          </View>
        )}
        {expanded && (
          <View style={[styles.details, { borderColor: c.border }]}>
            <CostBreakdown view={view} showTitle={false} />
          </View>
        )}
        <View style={styles.actions}>
          <Button size="sm" variant={view.isBestDeal ? 'success' : 'outline'} label={t('Buy on {platform}', { platform: name })} icon="open-outline"
            onPress={() => openListing(view.listing.platform, view.listing.product_url)} />
          <Button size="sm" variant="ghost" label={expanded ? t('Hide') : t('Details')}
            icon={expanded ? 'chevron-up' : 'receipt-outline'} onPress={onSelect}
            accessibilityHint={`Shows how the ${formatRM(cost.totalSen)} true total is made up`} />
          {onCompare && (
            <Pressable onPress={onCompare} accessibilityRole="checkbox" accessibilityState={{ checked: compared }}
              accessibilityLabel={t('Compare side by side')} hitSlop={6} style={styles.compare}>
              <Ionicons name={compared ? 'checkbox' : 'square-outline'} size={18}
                color={compared ? c.primary : c.textMuted} />
              <Text style={[styles.compareText, { color: compared ? c.primary : c.textMuted }]}>{t('Compare')}</Text>
            </Pressable>
          )}
        </View>
      </View>
    </HoverCard>
  );
}

/** Official store, stars, units sold, where it ships from and how long delivery takes. */
function TrustLines({ view }: { view: ResultView }) {
  const c = useColors();
  const l = view.listing;
  const delivery = deliveryText(l.delivery_min_days, l.delivery_max_days);
  const facts = [
    l.rating ? `★ ${l.rating.toFixed(1)}${l.rating_count ? ` (${compactCount(l.rating_count)})` : ''}` : null,
    l.sold_count ? `${compactCount(l.sold_count)} sold` : null,
  ].filter(Boolean);
  if (!l.official_store && !facts.length && !delivery) return null;
  return (
    <View style={styles.trust}>
      {(l.official_store || facts.length > 0) && (
        <View style={styles.trustRow}>
          {l.official_store && (
            <View style={[styles.official, { backgroundColor: c.primarySoft }]}>
              <Ionicons name="shield-checkmark" size={11} color={c.primary} aria-hidden />
              <Text style={[styles.officialText, { color: c.primary }]}>{l.official_store}</Text>
            </View>
          )}
          {facts.length > 0 && (
            <Text style={[styles.small, { color: c.textMuted }]} numberOfLines={1}>{facts.join(' · ')}</Text>
          )}
        </View>
      )}
      {delivery && (
        <View style={styles.trustRow}>
          <Ionicons name={l.ships_locally ? 'car-outline' : 'airplane-outline'} size={13} color={c.textMuted}
            aria-hidden />
          <Text style={[styles.small, { color: c.textMuted }]} numberOfLines={1}>
            {l.ships_from ? `${l.ships_from} · ` : ''}{delivery}
          </Text>
        </View>
      )}
    </View>
  );
}

/** Placeholder card while a platform is still searching. */
export function ResultSkeleton() {
  const c = useColors();
  return (
    <View style={[styles.card, { backgroundColor: c.surface, borderColor: c.border }]}>
      <Skeleton style={styles.skeletonImage} />
      <View style={styles.body}>
        <Skeleton style={{ height: 14, width: '40%' }} />
        <Skeleton style={{ height: 14, width: '90%' }} />
        <Skeleton style={{ height: 22, width: '50%' }} />
        <Skeleton style={{ height: 12, width: '70%' }} />
      </View>
    </View>
  );
}

/** A platform that couldn't be searched, explained instead of silently missing. */
export function BlockedCard({ platform, message, needsCheck = false, onResumed }: {
  platform: PlatformId;
  message: string;
  needsCheck?: boolean;
  onResumed?: () => void;
}) {
  const c = useColors();
  return (
    <View style={[styles.card, styles.blocked, { backgroundColor: c.warningSoft, borderColor: c.warningSoft }]}>
      <Ionicons name={needsCheck ? 'shield-checkmark-outline' : 'cloud-offline-outline'} size={30} color={c.warning} />
      <PlatformLogo platform={platform} size={18} />
      <Text style={[styles.blockedText, { color: c.warning }]}>{message}</Text>
      <Text style={[styles.small, { color: c.textMuted }]}>{t('The other platforms are still compared.')}</Text>
      {needsCheck && <ResumeButton platform={platform} onResumed={onResumed} />}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: radius.lg, overflow: 'hidden', ...fillHeight },
  dimmed: { opacity: 0.85 },
  matchRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.sm },
  trust: { gap: 3 },
  note: { flexDirection: 'row', alignItems: 'flex-start', gap: 4 },
  noteText: { fontSize: 12, lineHeight: 16, fontWeight: '700', flexShrink: 1 },
  compare: { flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: 36, paddingHorizontal: 4 },
  compareText: { fontSize: 12, fontWeight: '700' },
  trustRow: { flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' },
  official: { flexDirection: 'row', alignItems: 'center', gap: 3, paddingHorizontal: 6, paddingVertical: 2,
    borderRadius: radius.sm },
  officialText: { fontSize: 11, fontWeight: '800' },
  whyLink: { fontSize: 12, fontWeight: '700', textDecorationLine: 'underline' },
  imageBox: { width: '100%', aspectRatio: 1.15, padding: space.md, alignItems: 'center', justifyContent: 'center' },
  image: { width: '100%', height: '100%' },
  rank: { position: 'absolute', top: 8, left: 8 },
  best: { position: 'absolute', top: 10, right: 8 },
  // flexGrow, not flex: 1 (a zero flex-basis collapses content-sized cards on Android)
  body: { padding: space.md, gap: 6, flexGrow: 1 },
  title: { fontSize: 13, lineHeight: 18, minHeight: 36 },
  total: { fontSize: 22, fontWeight: '900', fontVariant: ['tabular-nums'] },
  small: { fontSize: 12, lineHeight: 17 },
  details: { borderTopWidth: 1, paddingTop: space.sm, marginTop: space.xs },
  actions: { marginTop: 'auto', paddingTop: space.sm, flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  skeletonImage: { width: '100%', aspectRatio: 1.15, borderRadius: 0 },
  blocked: { borderWidth: 1, padding: space.lg, gap: space.sm, alignItems: 'flex-start', justifyContent: 'center' },
  blockedText: { fontSize: 14, fontWeight: '700', lineHeight: 20 },
});
