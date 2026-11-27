import { Ionicons } from '@expo/vector-icons';
import type { ComponentProps, ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';

import { radius, shadow, space, useColors } from '@/theme';

export type IconName = ComponentProps<typeof Ionicons>['name'];

export function Icon({ name, size = 18, color }: { name: IconName; size?: number; color?: string }) {
  const c = useColors();
  return <Ionicons name={name} size={size} color={color ?? c.text} aria-hidden />;
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const c = useColors();
  return (
    <View style={[styles.card, { backgroundColor: c.surface, borderColor: c.border }, shadow(c), style]}>{children}</View>
  );
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  const c = useColors();
  return (
    <View style={styles.sectionRow}>
      <Text role="heading" style={[styles.sectionTitle, { color: c.text }]}>
        {children}
      </Text>
      {action}
    </View>
  );
}

type ButtonVariant = 'primary' | 'success' | 'outline' | 'ghost' | 'light';

export function Button({
  label,
  onPress,
  variant = 'primary',
  disabled,
  loading,
  icon,
  iconRight,
  size = 'md',
  accessibilityHint,
  accessibilityLabel,
}: {
  label: string;
  onPress: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  loading?: boolean;
  icon?: IconName;
  iconRight?: IconName;
  size?: 'sm' | 'md' | 'lg';
  accessibilityHint?: string;
  accessibilityLabel?: string; // when the visible label is shortened, e.g. "Buy" for "Buy on TikTok Shop"
}) {
  const c = useColors();
  const palette = {
    primary: [c.primary, c.primary, c.onPrimary],
    success: [c.success, c.success, c.onPrimary],
    outline: ['transparent', c.border, c.primary],
    ghost: ['transparent', 'transparent', c.primary],
    light: ['#FFFFFF', '#FFFFFF', '#0B3B2E'],
  }[variant];
  const [background, border, foreground] = palette;
  const height = { sm: 36, md: 44, lg: 52 }[size];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: disabled || loading, busy: loading }}
      disabled={disabled || loading}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        { minHeight: height, backgroundColor: background, borderColor: border, paddingHorizontal: size === 'sm' ? space.md : space.lg + 4 },
        (disabled || loading) && styles.disabled,
        pressed && styles.pressed,
      ]}>
      {loading ? (
        <ActivityIndicator color={foreground} />
      ) : (
        <View style={styles.buttonInner}>
          {icon && <Ionicons name={icon} size={size === 'sm' ? 15 : 18} color={foreground} aria-hidden />}
          <Text style={[styles.buttonLabel, { color: foreground, fontSize: size === 'sm' ? 13 : 15 }]}>{label}</Text>
          {iconRight && <Ionicons name={iconRight} size={size === 'sm' ? 15 : 18} color={foreground} aria-hidden />}
        </View>
      )}
    </Pressable>
  );
}

type Tone = 'info' | 'warning' | 'danger' | 'success';

const NOTICE_ICONS: Record<Tone, IconName> = {
  info: 'information-circle',
  warning: 'warning',
  danger: 'close-circle',
  success: 'checkmark-circle',
};

export function Notice({ tone = 'info', children }: { tone?: Tone; children: ReactNode }) {
  const c = useColors();
  const [bg, fg] = {
    info: [c.primarySoft, c.text],
    warning: [c.warningSoft, c.warning],
    danger: [c.dangerSoft, c.danger],
    success: [c.successSoft, c.success],
  }[tone];
  return (
    <View accessibilityRole={tone === 'danger' ? 'alert' : undefined} style={[styles.notice, { backgroundColor: bg }]}>
      <Ionicons name={NOTICE_ICONS[tone]} size={18} color={tone === 'info' ? c.primary : fg} aria-hidden />
      <Text style={[styles.noticeText, { color: fg }]}>{children}</Text>
    </View>
  );
}

export function Tag({ label, tone = 'neutral', icon }: {
  label: string;
  tone?: 'neutral' | 'warning' | 'success' | 'sale' | 'primary';
  icon?: IconName;
}) {
  const c = useColors();
  const [bg, fg] = {
    neutral: [c.surfaceMuted, c.textMuted],
    warning: [c.warningSoft, c.warning],
    success: [c.successSoft, c.success],
    sale: [c.sale, '#FFFFFF'],
    primary: [c.primarySoft, c.primary],
  }[tone];
  return (
    <View style={[styles.tag, { backgroundColor: bg }]}>
      {icon && <Ionicons name={icon} size={12} color={fg} aria-hidden />}
      <Text style={[styles.tagText, { color: fg }]}>{label}</Text>
    </View>
  );
}

/** Rank 1–3 as gold/silver/bronze discs, others plain; replaces medal emojis. */
export function RankBadge({ rank, size = 28 }: { rank: number; size?: number }) {
  const c = useColors();
  const fill = ['#F5B301', '#A7B1BA', '#C9814B'][rank - 1];
  return (
    <View
      accessibilityLabel={`Rank ${rank}`}
      style={[styles.rank, { width: size, height: size, borderRadius: size / 2,
        backgroundColor: fill ?? c.surfaceMuted }]}>
      <Text style={[styles.rankText, { color: fill ? '#FFFFFF' : c.textMuted, fontSize: size * 0.45 }]}>{rank}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderWidth: 1, borderRadius: radius.lg, padding: space.lg, gap: space.md },
  sectionRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.md },
  sectionTitle: { fontSize: 22, fontWeight: '800', letterSpacing: -0.3 },
  button: { borderRadius: radius.pill, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  buttonInner: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  buttonLabel: { fontWeight: '700' },
  disabled: { opacity: 0.5 },
  pressed: { opacity: 0.88, transform: [{ scale: 0.98 }] },
  notice: { flexDirection: 'row', gap: space.sm, padding: space.md, borderRadius: radius.md, alignItems: 'flex-start' },
  noticeText: { flex: 1, fontSize: 14, lineHeight: 20 },
  tag: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingHorizontal: space.sm, paddingVertical: 3,
    borderRadius: radius.pill, alignSelf: 'flex-start' },
  tagText: { fontSize: 12, fontWeight: '700' },
  rank: { alignItems: 'center', justifyContent: 'center' },
  rankText: { fontWeight: '800' },
});
