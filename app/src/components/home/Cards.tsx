import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { useState } from 'react';
import { ActivityIndicator, Animated, Platform, StyleSheet, Text, View } from 'react-native';

import type { Deal, FeaturedProduct } from '@/api/types';
import { ListingImage } from '@/components/ListingImage';
import { HoverCard, useReducedMotion } from '@/components/motion';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Tag, type IconName } from '@/components/ui';
import type { Category } from '@/lib/categories';
import { formatRM, toSen } from '@/lib/money';
import { PLATFORMS } from '@/lib/platforms';
import { fillHeight, radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

/** Photo tile for a category; selected tiles get a green ring. */
export function CategoryTile({ category, selected, onPress }: {
  category: Category;
  selected: boolean;
  onPress: () => void;
}) {
  const c = useColors();
  return (
    <HoverCard onPress={onPress} accessibilityRole="button" accessibilityState={{ selected }}
      accessibilityLabel={`${t(category.label)}: ${t(category.blurb)}`}
      style={[styles.tile, { backgroundColor: c.surface, borderColor: selected ? c.primary : c.border,
        borderWidth: selected ? 2 : 1 }]}>
      <Image source={category.image} contentFit="cover" style={styles.tileImage} accessibilityLabel="" />
      <View style={styles.tileBody}>
        <View style={[styles.tileIcon, { backgroundColor: selected ? c.primary : c.primarySoft }]}>
          <Ionicons name={category.icon} size={16} color={selected ? c.onPrimary : c.primary} />
        </View>
        <View style={styles.flex}>
          <Text style={[styles.tileTitle, { color: c.text }]}>{t(category.label)}</Text>
          <Text style={[styles.tileBlurb, { color: c.textMuted }]} numberOfLines={1}>{t(category.blurb)}</Text>
        </View>
      </View>
    </HoverCard>
  );
}

const SYMBOL: Record<string, string> = { CNY: '¥', USD: 'US$' };

/** 'Popular to compare' card: real listing photo, platform, title, price; hover reveals the compare button. */
export function ProductCard({ product, loading, onCompare }: {
  product: FeaturedProduct;
  loading: boolean;
  onCompare: () => void;
}) {
  const c = useColors();
  const reduced = useReducedMotion();
  const [reveal] = useState(() => new Animated.Value(Platform.OS === 'web' ? 0 : 1));
  const show = (to: number) => Platform.OS === 'web' && Animated.timing(reveal, { toValue: to,
    duration: reduced ? 0 : 180, useNativeDriver: false }).start();
  const price = product.price ? Number(product.price) : null;
  // a well-known product shows its short name; its price is the lowest true total its last comparison found
  const name = product.query ?? product.title;
  return (
    <HoverCard onPress={onCompare} onHoverIn={() => show(1)} onHoverOut={() => show(0)} accessibilityRole="button"
      accessibilityLabel={`Compare prices for ${name}`}
      style={[styles.product, { backgroundColor: c.surface, borderColor: c.border }]}>
      <View style={[styles.productImageBox, { backgroundColor: '#FFFFFF' }]}>
        <ListingImage uri={product.image_url} style={styles.productImage} transition={200} label={product.title} />
        <View style={styles.productLogo}><PlatformLogo platform={product.platform} size={14} /></View>
        <Animated.View style={[styles.compareReveal, { backgroundColor: c.primary, opacity: reveal,
          transform: [{ translateY: reveal.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) }] }]}>
          {loading ? <ActivityIndicator color={c.onPrimary} /> : (
            <>
              <Ionicons name="git-compare-outline" size={16} color={c.onPrimary} aria-hidden />
              <Text style={[styles.compareText, { color: c.onPrimary }]}>{t('Compare prices')}</Text>
            </>
          )}
        </Animated.View>
      </View>
      <View style={styles.productBody}>
        <Text style={[styles.productTitle, { color: c.text }, product.query ? styles.productName : null]}
          numberOfLines={2}>{name}</Text>
        <Text style={[styles.productPrice, { color: price ? c.primary : c.textMuted }]}>
          {price && product.query ? t('Lowest total {price}', { price: formatRM(toSen(price)) }) : price ? t('from {price}', { price: product.currency === 'MYR' ? formatRM(toSen(price))
            : `${SYMBOL[product.currency ?? ''] ?? `${product.currency} `}${price.toFixed(2)}` }) : t('Compare prices')}
        </Text>
      </View>
    </HoverCard>
  );
}

/** A saving found by a recent comparison: from the shopper's platform to the cheaper one. */
export function DealCard({ deal, onPress }: { deal: Deal; onPress: () => void }) {
  const c = useColors();
  return (
    <HoverCard onPress={onPress} accessibilityRole="link"
      accessibilityLabel={`${deal.title}: save ${formatRM(toSen(deal.saving_myr))} on ${PLATFORMS[deal.best_platform].name}`}
      style={[styles.deal, { backgroundColor: c.surface, borderColor: c.border }]}>
      <View style={[styles.dealImageBox, { backgroundColor: '#FFFFFF' }]}>
        <ListingImage uri={deal.image_url} style={styles.productImage} />
        <View style={styles.dealBadge}><Tag tone="sale" label={`-${Math.round(deal.saving_percent)}%`} /></View>
      </View>
      <View style={styles.productBody}>
        <Text style={[styles.productTitle, { color: c.text }]} numberOfLines={2}>{deal.title}</Text>
        <View style={styles.dealRoute}>
          <PlatformLogo platform={deal.source_platform} size={13} />
          <Ionicons name="arrow-forward" size={14} color={c.textMuted} aria-hidden />
          <PlatformLogo platform={deal.best_platform} size={13} />
        </View>
        <View style={styles.dealPrices}>
          <Text style={[styles.dealNow, { color: c.primary }]}>{formatRM(toSen(deal.best_total_myr))}</Text>
          <Text style={[styles.dealWas, { color: c.textMuted }]}>{formatRM(toSen(deal.source_total_myr))}</Text>
        </View>
        <Text style={[styles.dealSave, { color: c.sale }]}>{t('You save')} {formatRM(toSen(deal.saving_myr))}</Text>
      </View>
    </HoverCard>
  );
}

export function StepCard({ icon, step, title, text }: { icon: IconName; step: number; title: string; text: string }) {
  const c = useColors();
  return (
    <View style={[styles.step, { backgroundColor: c.surface, borderColor: c.border }]}>
      <View style={[styles.stepIcon, { backgroundColor: c.primarySoft }]}>
        <Ionicons name={icon} size={26} color={c.primary} />
      </View>
      <Text style={[styles.stepNo, { color: c.primary }]}>{t('STEP')} {step}</Text>
      <Text style={[styles.stepTitle, { color: c.text }]}>{title}</Text>
      <Text style={[styles.stepText, { color: c.textMuted }]}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  tile: { borderRadius: radius.lg, overflow: 'hidden' },
  tileImage: { width: '100%', aspectRatio: 1.6 },
  tileBody: { flexDirection: 'row', alignItems: 'center', gap: space.sm, padding: space.md },
  tileIcon: { width: 32, height: 32, borderRadius: 16, alignItems: 'center', justifyContent: 'center' },
  tileTitle: { fontSize: 15, fontWeight: '800' },
  tileBlurb: { fontSize: 12 },
  product: { borderWidth: 1, borderRadius: radius.lg, overflow: 'hidden', ...fillHeight },
  productImageBox: { width: '100%', aspectRatio: 1, padding: space.md, justifyContent: 'center' },
  productImage: { width: '100%', height: '100%' },
  productLogo: { position: 'absolute', top: 8, left: 8, backgroundColor: '#FFFFFF', borderRadius: 6,
    paddingHorizontal: 6, paddingVertical: 3 },
  compareReveal: { position: 'absolute', left: space.sm, right: space.sm, bottom: space.sm, height: 38,
    borderRadius: radius.pill, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 },
  compareText: { fontSize: 13, fontWeight: '800' },
  productBody: { padding: space.md, gap: 6 },
  productTitle: { fontSize: 13, lineHeight: 18, minHeight: 36 },
  productName: { fontSize: 15, fontWeight: '700' },
  productPrice: { fontSize: 15, fontWeight: '800' },
  deal: { borderWidth: 1, borderRadius: radius.lg, overflow: 'hidden', ...fillHeight },
  dealImageBox: { width: '100%', aspectRatio: 1.25, padding: space.md },
  dealBadge: { position: 'absolute', top: 8, left: 8 },
  dealRoute: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  dealPrices: { flexDirection: 'row', alignItems: 'baseline', gap: space.sm },
  dealNow: { fontSize: 18, fontWeight: '900' },
  dealWas: { fontSize: 13, textDecorationLine: 'line-through' },
  dealSave: { fontSize: 13, fontWeight: '800' },
  step: { borderWidth: 1, borderRadius: radius.lg, padding: space.xl, gap: space.sm, ...fillHeight },
  stepIcon: { width: 54, height: 54, borderRadius: 27, alignItems: 'center', justifyContent: 'center' },
  stepNo: { fontSize: 12, fontWeight: '900', letterSpacing: 1, marginTop: space.sm },
  stepTitle: { fontSize: 17, fontWeight: '800' },
  stepText: { fontSize: 14, lineHeight: 21 },
});
