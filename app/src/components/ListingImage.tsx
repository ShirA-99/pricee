import { Ionicons } from '@expo/vector-icons';
import { Image, type ImageContentFit } from 'expo-image';
import { useState } from 'react';
import { StyleSheet, View, type ImageStyle, type StyleProp, type ViewStyle } from 'react-native';

import { getServerUrl } from '@/lib/server';
import { useColors } from '@/theme';

// AliExpress and Taobao image servers throttle many full-size requests from one connection, so their photos are
// loaded through Pricee's image relay (GET /img), which fetches each one once as a thumbnail and caches it.
const RELAYED = /^https:\/\/([a-z0-9-]+\.)*(aliexpress-media\.com|alicdn\.com)\//i;

export function listingImageUrl(url: string): string {
  return RELAYED.test(url) ? `${getServerUrl()}/img?u=${encodeURIComponent(url)}` : url;
}

/** A marketplace product photo; if it can't be loaded, a neutral placeholder instead of an empty box. */
export function ListingImage({ uri, style, contentFit = 'contain', transition, label = '', iconSize = 28 }: {
  uri: string | null | undefined;
  style?: StyleProp<ImageStyle>;
  contentFit?: ImageContentFit;
  transition?: number;
  label?: string;
  iconSize?: number;
}) {
  const c = useColors();
  const [failed, setFailed] = useState<string | null>(null);
  if (!uri || failed === uri) {
    return (
      <View style={[style as StyleProp<ViewStyle>, styles.placeholder, { backgroundColor: c.surfaceMuted }]}
        accessibilityLabel={label}>
        <Ionicons name="image-outline" size={iconSize} color={c.textMuted} />
      </View>
    );
  }
  return (
    <Image source={listingImageUrl(uri)} contentFit={contentFit} style={style} transition={transition}
      accessibilityLabel={label} onError={() => setFailed(uri)} recyclingKey={uri} />
  );
}

const styles = StyleSheet.create({
  placeholder: { alignItems: 'center', justifyContent: 'center' },
});
