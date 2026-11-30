import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import type { PickedImage } from '@/api/client';
import type { SourceProduct } from '@/api/types';
import { openListing } from '@/lib/openListing';
import { listingImageUrl } from '@/components/ListingImage';
import { startPhotoComparison } from '@/lib/photos';
import { PLATFORMS } from '@/lib/platforms';
import { radius, space, useColors } from '@/theme';

import { FadeInUp } from './motion';
import { Button, Card, Notice } from './ui';
import { t } from '@/i18n';

/** What is being compared: the linked product, or the shopper's photo and how it was identified. */
export function SourceCard({ source, photo, onRefresh, refreshing, watched, onToggleWatch, inBasket, onToggleBasket,
  searching, onShare, children }: {
  source: SourceProduct;
  photo?: PickedImage;
  onRefresh?: () => void;
  refreshing?: boolean;
  watched?: boolean;
  onToggleWatch?: () => void; // links and names can be watched; photos can't be re-checked later
  inBasket?: boolean;
  onToggleBasket?: () => void;
  searching?: boolean; // the basket needs the full results, so its button is shown disabled until then
  onShare?: () => void; // share the best deal once there is one
  children?: React.ReactNode; // e.g. the platform progress
}) {
  const c = useColors();
  const platform = source.platform;
  const isPhoto = source.input_type === 'image';
  const isName = source.input_type === 'text';
  // the shopper's own photo is local; a listing's photo may come from a throttled CDN, so it goes via the relay
  const image = isPhoto && photo ? photo.uri : source.image_url ? listingImageUrl(source.image_url) : null;
  const [retrying, setRetrying] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const tryName = async (name: string) => {
    if (!photo) return;
    setRetrying(name);
    setError(null);
    try {
      await startPhotoComparison(photo, name, true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRetrying(null);
    }
  };

  return (
    <Card style={styles.card}>
      <View style={styles.top}>
        <View style={[styles.imageBox, !image && !isPhoto && styles.iconBox,
          { backgroundColor: image ? '#FFFFFF' : c.primarySoft, borderColor: c.border }]}>
          {image ? (
            <Image source={image} contentFit="contain" style={styles.image} accessibilityLabel={isPhoto ? t('Your photo') : source.title} />
          ) : (
            <Ionicons name={isPhoto ? 'image-outline' : isName ? 'search' : 'cube-outline'} size={isPhoto ? 40 : 26}
              color={isName ? c.primary : c.textMuted} />
          )}
          {isPhoto && (
            <View style={[styles.photoBadge, { backgroundColor: c.primary }]}>
              <Ionicons name="camera" size={12} color="#FFFFFF" aria-hidden />
              <Text style={styles.photoBadgeText}>{t('YOUR PHOTO')}</Text>
            </View>
          )}
        </View>
        <View style={styles.body}>
          <Text style={[styles.caption, { color: c.textMuted }]}>
            {isPhoto ? t('Comparing what is in your photo')
              : isName ? (searching ? t('Searching every marketplace for') : t('Results for'))
              : t('Comparing your {platform} link', { platform: platform ? PLATFORMS[platform].name : '' })}
          </Text>
          <Text role="heading" style={[styles.title, { color: c.text }]} numberOfLines={3}>{source.title}</Text>
          {source.brand_model ? (
            <Text style={[styles.brand, { color: c.textMuted }]}>{t('Brand')}: {source.brand_model}</Text>
          ) : null}
          {source.note ? (
            <View style={styles.noteRow}>
              <Ionicons name={isPhoto ? 'scan-outline' : 'information-circle-outline'} size={15} color={c.primary} aria-hidden />
              <Text style={[styles.note, { color: c.primary }]}>{t(source.note)}</Text>
            </View>
          ) : null}
        </View>
      </View>
      <View style={styles.actions}>
        {platform && source.product_url ? (
          <Button variant="outline" size="sm" label={t('View on {platform}', { platform: PLATFORMS[platform].name })} icon="open-outline"
            onPress={() => openListing(platform, source.product_url!)} />
        ) : null}
        {onRefresh ? (
          <Button variant="outline" size="sm" label={t('Refresh prices')} icon="refresh" loading={refreshing}
            onPress={onRefresh}
            accessibilityHint={t('Fetches live prices again instead of using prices from the last hour')} />
        ) : null}
        {onToggleWatch ? (
          <Button variant={watched ? 'success' : 'outline'} size="sm" label={watched ? t('Watching') : t('Watch price')}
            icon={watched ? 'bookmark' : 'bookmark-outline'} onPress={onToggleWatch}
            accessibilityHint={t('Keeps this product on this device with its price history')} />
        ) : null}
        {onToggleBasket ? (
          <Button variant={inBasket ? 'success' : 'outline'} size="sm" label={inBasket ? t('In basket') : t('Add to basket')}
            icon={inBasket ? 'basket' : 'basket-outline'} onPress={onToggleBasket} disabled={searching}
            accessibilityHint={searching ? t('Available when the search finishes')
              : t('Adds this product to your basket to find the cheapest way to buy several products')} />
        ) : null}
        {onShare ? (
          <Button variant="ghost" size="sm" label={t('Share')} icon="share-social-outline" onPress={onShare}
            accessibilityHint={t('Shares the best deal and its link')} />
        ) : null}
      </View>

      {isPhoto && source.alternatives.length > 0 && photo && (
        <View style={styles.alternatives}>
          <Text style={[styles.altLabel, { color: c.text }]}>{t('Not right? Try:')}</Text>
          <View style={styles.chips}>
            {source.alternatives.map((name, i) => (
              <FadeInUp key={name} delay={i * 70}>
                <Pressable accessibilityRole="button" accessibilityLabel={`Search for ${name} instead`}
                  disabled={retrying !== null} onPress={() => tryName(name)}
                  style={({ pressed }) => [styles.chip, { borderColor: c.primary,
                    backgroundColor: pressed ? c.primarySoft : c.surface }]}>
                  {retrying === name ? <ActivityIndicator size="small" color={c.primary} />
                    : <Ionicons name="search" size={13} color={c.primary} aria-hidden />}
                  <Text style={[styles.chipText, { color: c.primary }]} numberOfLines={1}>{name}</Text>
                </Pressable>
              </FadeInUp>
            ))}
          </View>
        </View>
      )}
      {error && <Notice tone="danger">{error}</Notice>}
      {children}
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { gap: space.lg },
  top: { flexDirection: 'row', flexWrap: 'wrap', gap: space.lg },
  imageBox: { width: 132, height: 132, borderRadius: radius.lg, borderWidth: 1, alignItems: 'center',
    justifyContent: 'center', overflow: 'hidden' },
  iconBox: { width: 56, height: 56, borderWidth: 0 },
  image: { width: '100%', height: '100%' },
  photoBadge: { position: 'absolute', bottom: 6, left: 6, flexDirection: 'row', alignItems: 'center', gap: 4,
    paddingHorizontal: 6, paddingVertical: 2, borderRadius: radius.pill },
  photoBadgeText: { color: '#FFFFFF', fontSize: 10, fontWeight: '800', letterSpacing: 0.5 },
  body: { flex: 1, minWidth: 200, gap: 6 },
  caption: { fontSize: 13, fontWeight: '600' },
  title: { fontSize: 19, lineHeight: 25, fontWeight: '800' },
  brand: { fontSize: 13 },
  noteRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 6 },
  note: { flex: 1, fontSize: 13, fontWeight: '600' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  alternatives: { gap: space.sm },
  altLabel: { fontSize: 14, fontWeight: '700' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: space.md, paddingVertical: 7, maxWidth: 320 },
  chipText: { fontSize: 13, fontWeight: '700' },
});
