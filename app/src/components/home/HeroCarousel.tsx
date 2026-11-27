import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { useEffect, useState } from 'react';
import { Animated, Easing, Platform, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { useReducedMotion } from '@/components/motion';
import { Button, type IconName } from '@/components/ui';
import { radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

interface Slide {
  eyebrow: string;
  title: string;
  text: string;
  image: number;
  cta: { label: string; icon: IconName; action: 'link' | 'photo' };
}

const SLIDES: Slide[] = [
  { eyebrow: 'True total price', title: 'Find the same product.\nPay the lowest total.',
    text: 'Compare Shopee, Lazada, TikTok Shop, Taobao and AliExpress by what you really pay in ringgit.',
    image: require('@/assets/hero/headphones.jpg'), cta: { label: 'Paste a link', icon: 'link', action: 'link' } },
  { eyebrow: 'Search by photo', title: 'Snap it.\nWe will find it cheaper.',
    text: 'Identified with Google Lens technology, then matched on every platform with AI.',
    image: require('@/assets/hero/powerbank.jpg'), cta: { label: 'Search by photo', icon: 'camera', action: 'photo' } },
  { eyebrow: 'Cross-border, no surprises', title: 'Shipping, SST and currency.\nAll included.',
    text: 'Taobao and AliExpress prices converted live, with forwarder shipping and 8% SST added.',
    image: require('@/assets/hero/shopping.jpg'), cta: { label: 'How it works', icon: 'information-circle', action: 'link' } },
];

const INTERVAL_MS = 6000;

/** Auto-advancing hero (cross-fade + slide), pauses on hover; dots and arrows to navigate. */
export function HeroCarousel({ onLink, onPhoto, onAbout }: { onLink: () => void; onPhoto: () => void; onAbout: () => void }) {
  const c = useColors();
  const reduced = useReducedMotion();
  const { width } = useWindowDimensions();
  const narrow = width < 700;
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [fades] = useState(() => SLIDES.map((_, i) => new Animated.Value(i === 0 ? 1 : 0)));

  useEffect(() => {
    if (paused || reduced) return;
    const timer = setTimeout(() => setIndex((i) => (i + 1) % SLIDES.length), INTERVAL_MS);
    return () => clearTimeout(timer);
  }, [index, paused, reduced]);

  useEffect(() => {
    Animated.parallel(fades.map((value, i) => Animated.timing(value, {
      toValue: i === index ? 1 : 0, duration: reduced ? 0 : 600, easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== 'web',
    }))).start();
  }, [index, fades, reduced]);

  const go = (step: number) => setIndex((i) => (i + step + SLIDES.length) % SLIDES.length);
  const act = (slide: Slide) => (slide.cta.action === 'photo' ? onPhoto() : slide.cta.label === 'How it works' ? onAbout() : onLink());

  return (
    <Pressable
      onHoverIn={() => setPaused(true)}
      onHoverOut={() => setPaused(false)}
      accessibilityRole="none"
      style={[styles.hero, { height: narrow ? 340 : 400, backgroundColor: c.forest }]}>
      {SLIDES.map((slide, i) => {
        const translateX = fades[i].interpolate({ inputRange: [0, 1], outputRange: [24, 0] });
        return (
          <Animated.View
            key={slide.eyebrow}
            pointerEvents={i === index ? 'auto' : 'none'}
            aria-hidden={i !== index}
            style={[StyleSheet.absoluteFill, { opacity: fades[i] }]}>
            <Image source={slide.image} contentFit="cover" style={StyleSheet.absoluteFill}
              accessibilityLabel="" transition={0} />
            <View style={[StyleSheet.absoluteFill, { backgroundColor: c.forest, opacity: narrow ? 0.72 : 0.55 }]} />
            {!narrow && <View style={[styles.panel, { backgroundColor: c.forest }]} />}
            <Animated.View style={[styles.content, narrow && styles.contentNarrow, { transform: [{ translateX }] }]}>
              <View style={[styles.eyebrow, { backgroundColor: c.primary }]}>
                <Text style={styles.eyebrowText}>{t(slide.eyebrow).toUpperCase()}</Text>
              </View>
              <Text role="heading" style={[styles.title, narrow && styles.titleNarrow]}>{t(slide.title)}</Text>
              <Text style={styles.text}>{t(slide.text)}</Text>
              <View style={styles.ctas}>
                <Button label={t(slide.cta.label)} icon={slide.cta.icon} variant="light" size="lg" onPress={() => act(slide)} />
              </View>
            </Animated.View>
          </Animated.View>
        );
      })}

      {!narrow && (
        <>
          <ArrowButton icon="chevron-back" side="left" onPress={() => go(-1)} />
          <ArrowButton icon="chevron-forward" side="right" onPress={() => go(1)} />
        </>
      )}
      <View style={styles.dots}>
        {SLIDES.map((slide, i) => (
          <Pressable key={slide.eyebrow} accessibilityRole="button" accessibilityLabel={`${i + 1}: ${t(slide.eyebrow)}`}
            accessibilityState={{ selected: i === index }} onPress={() => setIndex(i)} hitSlop={8}
            style={[styles.dot, { width: i === index ? 26 : 8, backgroundColor: i === index ? '#FFFFFF' : 'rgba(255,255,255,0.5)' }]} />
        ))}
      </View>
    </Pressable>
  );
}

function ArrowButton({ icon, side, onPress }: { icon: IconName; side: 'left' | 'right'; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={side === 'left' ? t('Previous slide') : t('Next slide')}
      onPress={onPress} style={[styles.arrow, side === 'left' ? { left: 14 } : { right: 14 }]}>
      <Ionicons name={icon} size={22} color="#FFFFFF" />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  hero: { borderRadius: radius.xl, overflow: 'hidden' },
  panel: { position: 'absolute', left: 0, top: 0, bottom: 0, width: '55%', opacity: 0.55 },
  content: { position: 'absolute', left: 56, top: 0, bottom: 0, right: '38%', justifyContent: 'center', gap: space.md },
  contentNarrow: { left: space.xl, right: space.xl },
  eyebrow: { alignSelf: 'flex-start', paddingHorizontal: space.md, paddingVertical: 5, borderRadius: radius.pill },
  eyebrowText: { color: '#FFFFFF', fontSize: 12, fontWeight: '800', letterSpacing: 1 },
  title: { color: '#FFFFFF', fontSize: 40, lineHeight: 46, fontWeight: '900', letterSpacing: -0.8 },
  titleNarrow: { fontSize: 28, lineHeight: 34 },
  text: { color: 'rgba(255,255,255,0.88)', fontSize: 16, lineHeight: 23, maxWidth: 460 },
  ctas: { flexDirection: 'row', gap: space.sm, marginTop: space.sm },
  arrow: { position: 'absolute', top: '50%', marginTop: -20, width: 40, height: 40, borderRadius: 20,
    backgroundColor: 'rgba(255,255,255,0.18)', alignItems: 'center', justifyContent: 'center' },
  dots: { position: 'absolute', bottom: 18, left: 0, right: 0, flexDirection: 'row', justifyContent: 'center', gap: 6 },
  dot: { height: 8, borderRadius: 4 },
});
