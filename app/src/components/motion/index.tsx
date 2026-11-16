/**
 * Animation primitives. All use React Native's Animated API (same on web and Android) and switch off when the
 * device asks for reduced motion (WCAG 2.3.3; Doc II NFR Accessibility).
 */
import { Ionicons } from '@expo/vector-icons';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import {
  AccessibilityInfo,
  Animated,
  Easing,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  View,
  type PressableProps,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { radius, shadow, space, useColors } from '@/theme';

const NATIVE = Platform.OS !== 'web';

export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setReduced).catch(() => {});
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => sub.remove();
  }, []);
  return reduced;
}

/** Fades and slides its children up when first shown; `delay` staggers lists. */
export function FadeInUp({ children, delay = 0, distance = 16, style }: {
  children: ReactNode;
  delay?: number;
  distance?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const reduced = useReducedMotion();
  const progress = useState(() => new Animated.Value(0))[0];
  useEffect(() => {
    Animated.timing(progress, {
      toValue: 1,
      duration: reduced ? 0 : 420,
      delay: reduced ? 0 : delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: NATIVE,
    }).start();
  }, [progress, delay, reduced]);
  const translateY = progress.interpolate({ inputRange: [0, 1], outputRange: [distance, 0] });
  return <Animated.View style={[style, { opacity: progress, transform: [{ translateY }] }]}>{children}</Animated.View>;
}

/** A pressable card that lifts on hover (web) and presses in slightly; the storefront's product-card feel. */
export function HoverCard({ children, style, onPress, lift = true, ...rest }: Omit<PressableProps, 'style' | 'children'> & {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
  lift?: boolean;
}) {
  const c = useColors();
  const reduced = useReducedMotion();
  const hover = useState(() => new Animated.Value(0))[0];
  const press = useState(() => new Animated.Value(0))[0];
  const [hovered, setHovered] = useState(false);
  const to = (value: Animated.Value, toValue: number) =>
    Animated.timing(value, { toValue, duration: reduced ? 0 : 160, useNativeDriver: NATIVE }).start();

  const translateY = hover.interpolate({ inputRange: [0, 1], outputRange: [0, lift ? -4 : 0] });
  const scale = press.interpolate({ inputRange: [0, 1], outputRange: [1, 0.97] });
  return (
    <Pressable
      {...rest}
      onPress={onPress}
      onHoverIn={() => { setHovered(true); to(hover, 1); }}
      onHoverOut={() => { setHovered(false); to(hover, 0); }}
      onPressIn={() => to(press, 1)}
      onPressOut={() => to(press, 0)}>
      <Animated.View style={[style, shadow(c, hovered), { transform: [{ translateY }, { scale }] }]}>
        {children}
      </Animated.View>
    </Pressable>
  );
}

/** Pulsing placeholder block shown while results load. */
export function Skeleton({ style }: { style?: StyleProp<ViewStyle> }) {
  const c = useColors();
  const reduced = useReducedMotion();
  const pulse = useState(() => new Animated.Value(0))[0];
  useEffect(() => {
    if (reduced) return;
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(pulse, { toValue: 1, duration: 700, easing: Easing.inOut(Easing.ease), useNativeDriver: NATIVE }),
      Animated.timing(pulse, { toValue: 0, duration: 700, easing: Easing.inOut(Easing.ease), useNativeDriver: NATIVE }),
    ]));
    loop.start();
    return () => loop.stop();
  }, [pulse, reduced]);
  const opacity = pulse.interpolate({ inputRange: [0, 1], outputRange: [0.55, 1] });
  return <Animated.View style={[{ backgroundColor: c.surfaceMuted, borderRadius: radius.md }, style, { opacity }]} />;
}

/** Animates a number from its previous value to `value` (e.g. a price in sen), formatting each frame. */
export function CountUp({ value, format, style, duration = 700 }: {
  value: number;
  format: (n: number) => string;
  style?: StyleProp<import('react-native').TextStyle>;
  duration?: number;
}) {
  const reduced = useReducedMotion();
  const anim = useState(() => new Animated.Value(value))[0];
  const [shown, setShown] = useState(value);
  useEffect(() => {
    const id = anim.addListener(({ value: v }) => setShown(Math.round(v)));
    Animated.timing(anim, { toValue: value, duration: reduced ? 0 : duration, easing: Easing.out(Easing.cubic),
      useNativeDriver: false }).start(() => setShown(value));
    return () => anim.removeListener(id);
  }, [anim, value, duration, reduced]);
  return <Text style={style} accessibilityLabel={format(value)}>{format(shown)}</Text>;
}

/** Brief scale pulse whenever `trigger` changes (the Best deal card when a cheaper deal arrives). */
export function Pulse({ trigger, children, style }: { trigger: unknown; children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const reduced = useReducedMotion();
  const scale = useState(() => new Animated.Value(1))[0];
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (reduced) return;
    Animated.sequence([
      Animated.timing(scale, { toValue: 1.025, duration: 140, useNativeDriver: NATIVE }),
      Animated.spring(scale, { toValue: 1, friction: 5, useNativeDriver: NATIVE }),
    ]).start();
  }, [trigger, reduced, scale]);
  return <Animated.View style={[style, { transform: [{ scale }] }]}>{children}</Animated.View>;
}

/** Expanding question/answer row with a rotating chevron. */
export function Accordion({ title, children, initiallyOpen = false }: {
  title: string;
  children: ReactNode;
  initiallyOpen?: boolean;
}) {
  const c = useColors();
  const reduced = useReducedMotion();
  const [open, setOpen] = useState(initiallyOpen);
  const [contentHeight, setContentHeight] = useState(0);
  const progress = useState(() => new Animated.Value(initiallyOpen ? 1 : 0))[0];
  useEffect(() => {
    Animated.timing(progress, { toValue: open ? 1 : 0, duration: reduced ? 0 : 240,
      easing: Easing.out(Easing.cubic), useNativeDriver: false }).start();
  }, [open, progress, reduced]);
  const height = progress.interpolate({ inputRange: [0, 1], outputRange: [0, contentHeight] });
  const rotate = progress.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '180deg'] });
  return (
    <View style={[styles.accordion, { borderColor: c.border, backgroundColor: c.surface }]}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={styles.accordionHeader}>
        <Text style={[styles.accordionTitle, { color: c.text }]}>{title}</Text>
        <Animated.View style={{ transform: [{ rotate }] }}>
          <Ionicons name="chevron-down" size={20} color={c.primary} />
        </Animated.View>
      </Pressable>
      <Animated.View style={{ height, overflow: 'hidden' }}>
        <View
          style={styles.accordionBody}
          onLayout={(e) => setContentHeight(e.nativeEvent.layout.height)}>
          {children}
        </View>
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  accordion: { borderWidth: 1, borderRadius: radius.md, overflow: 'hidden' },
  accordionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.md,
    paddingHorizontal: space.lg,
    paddingVertical: space.md + 2,
  },
  accordionTitle: { flex: 1, fontSize: 15, fontWeight: '600' },
  accordionBody: { position: 'absolute', left: 0, right: 0, paddingHorizontal: space.lg, paddingBottom: space.lg },
});
