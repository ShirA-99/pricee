import { Image } from 'expo-image';
import { StyleSheet, Text, View } from 'react-native';

import type { SourceProduct } from '@/api/types';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import { radius, space, useColors } from '@/theme';

import { Button, Card } from './ui';

export function SourceCard({ source, onRefresh, refreshing }: {
  source: SourceProduct;
  onRefresh?: () => void;
  refreshing?: boolean;
}) {
  const c = useColors();
  const platform = source.platform;
  return (
    <Card style={styles.card}>
      <View style={[styles.imageBox, { backgroundColor: c.surfaceMuted }]}>
        {source.image_url ? (
          <Image source={source.image_url} contentFit="contain" style={styles.image} accessibilityLabel={source.title} />
        ) : (
          <Text style={{ color: c.textMuted, fontSize: 28 }} aria-hidden>
            🛍
          </Text>
        )}
      </View>
      <View style={styles.body}>
        <Text style={[styles.caption, { color: c.textMuted }]}>
          {source.input_type === 'image' ? 'From your photo' : 'Comparing'}
        </Text>
        <Text style={[styles.title, { color: c.text }]} numberOfLines={3}>
          {source.title}
        </Text>
        {source.brand_model ? (
          <Text style={[styles.caption, { color: c.textMuted }]}>{source.brand_model}</Text>
        ) : null}
        {source.note ? <Text style={[styles.caption, { color: c.primary }]}>📷 {source.note}</Text> : null}
        <View style={styles.actions}>
          {platform && source.product_url ? (
            <Button
              variant="outline"
              label={`View on ${PLATFORMS[platform].name}`}
              icon="open-outline"
              onPress={() => openListing(platform, source.product_url!)}
            />
          ) : null}
          {onRefresh ? (
            <Button
              variant="outline"
              label="Refresh prices"
              icon="refresh"
              loading={refreshing}
              onPress={onRefresh}
              accessibilityHint="Fetches live prices again instead of using prices from the last hour"
            />
          ) : null}
        </View>
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center' },
  imageBox: { width: 96, height: 96, borderRadius: radius.md, alignItems: 'center', justifyContent: 'center' },
  image: { width: 88, height: 88 },
  body: { flex: 1, minWidth: 200, gap: space.xs },
  caption: { fontSize: 13 },
  title: { fontSize: 17, fontWeight: '700' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, marginTop: space.sm },
});
