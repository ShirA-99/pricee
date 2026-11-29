import { Image } from 'expo-image';
import { StyleSheet, Text, View } from 'react-native';

import type { PlatformId } from '@/api/types';
import { PLATFORMS } from '@/lib/platforms';
import { useColors, useScheme } from '@/theme';

/** Marketplace logo with an accessible name; square icons also show the name as text. */
export function PlatformLogo({ platform, size = 22 }: { platform: PlatformId; size?: number }) {
  const c = useColors();
  // Some wordmarks are dark text, so they sit on a light plate in dark mode.
  const plate = useScheme() === 'dark' && PLATFORMS[platform].wordmark;
  const info = PLATFORMS[platform];
  return (
    <View style={styles.row} accessible accessibilityLabel={info.name} role="img">
      <View style={plate && styles.plate}>
        <Image
          source={info.logo}
          contentFit="contain"
          contentPosition="left"
          style={{ height: size, width: info.wordmark ? size * 3.6 : size }}
        />
      </View>
      {!info.wordmark && <Text style={[styles.name, { color: c.text }]}>{info.name}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  plate: { backgroundColor: '#FFFFFF', borderRadius: 4, paddingHorizontal: 4, paddingVertical: 2 },
  name: { fontSize: 14, fontWeight: '600', flexShrink: 1 }, // wraps in narrow cells on Android as it does on the web
});
