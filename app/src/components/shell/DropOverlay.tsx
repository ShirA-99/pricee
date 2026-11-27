import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Animated, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { useReducedMotion } from '@/components/motion';
import { useImageDrop } from '@/lib/useImageDrop';
import { radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

/** Web: the "drop it here" layer for photos, product links and image links, plus progress and errors. */
export function DropOverlay() {
  const c = useColors();
  const { dragging, busy, error, dismiss } = useImageDrop();
  const reduced = useReducedMotion();
  const [pulse] = useState(() => new Animated.Value(0));

  useEffect(() => {
    if (!dragging || reduced) return;
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(pulse, { toValue: 1, duration: 700, useNativeDriver: false }),
      Animated.timing(pulse, { toValue: 0, duration: 700, useNativeDriver: false }),
    ]));
    loop.start();
    return () => loop.stop();
  }, [dragging, reduced, pulse]);

  useEffect(() => {
    if (!error) return;
    const timer = setTimeout(dismiss, 7000);
    return () => clearTimeout(timer);
  }, [error, dismiss]);

  if (Platform.OS !== 'web') return null;
  return (
    <>
      {dragging && (
        <View style={[styles.layer, { backgroundColor: 'rgba(11, 59, 46, 0.88)' },
          { backdropFilter: 'blur(6px)' } as object]} pointerEvents="none">
          <Animated.View style={[styles.zone, { borderColor: '#86EFAC',
            transform: [{ scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1.02] }) }] }]}>
            <View style={[styles.icon, { backgroundColor: c.primary }]}>
              <Ionicons name="images-outline" size={40} color="#FFFFFF" />
            </View>
            <Text style={styles.title}>{t('Drop to find it cheaper')}</Text>
            <Text style={styles.text}>{t('A product photo, a Shopee, Lazada or TikTok Shop link, or an image from another site')}</Text>
          </Animated.View>
        </View>
      )}
      {(busy || error) && (
        <View style={styles.toastWrap} pointerEvents="box-none">
          <View style={[styles.toast, { backgroundColor: error ? c.dangerSoft : c.surface, borderColor: c.border }]}
            accessibilityRole="alert">
            {busy ? <ActivityIndicator color={c.primary} /> : <Ionicons name="alert-circle" size={20} color={c.danger} />}
            <Text style={[styles.toastText, { color: error ? c.danger : c.text }]}>{busy ?? error}</Text>
            {error && (
              <Pressable onPress={dismiss} accessibilityRole="button" accessibilityLabel={t('Dismiss')} hitSlop={8}>
                <Ionicons name="close" size={18} color={c.textMuted} />
              </Pressable>
            )}
          </View>
        </View>
      )}
    </>
  );
}

const styles = StyleSheet.create({
  layer: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 1000, padding: space.xl,
    alignItems: 'center', justifyContent: 'center' },
  zone: { width: '100%', maxWidth: 720, flex: 1, maxHeight: 460, borderWidth: 3, borderStyle: 'dashed',
    borderRadius: radius.xl, alignItems: 'center', justifyContent: 'center', gap: space.md, padding: space.xl },
  icon: { width: 84, height: 84, borderRadius: 42, alignItems: 'center', justifyContent: 'center' },
  title: { color: '#FFFFFF', fontSize: 28, fontWeight: '900', textAlign: 'center' },
  text: { color: '#E7F5EC', fontSize: 15, textAlign: 'center', maxWidth: 420 },
  toastWrap: { position: 'absolute', top: 16, left: 0, right: 0, zIndex: 1001, alignItems: 'center' },
  toast: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingHorizontal: space.lg,
    paddingVertical: space.md, borderRadius: radius.pill, borderWidth: 1, maxWidth: 560,
    shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 16, shadowOffset: { width: 0, height: 6 } },
  toastText: { fontSize: 14, fontWeight: '700', flexShrink: 1 },
});
