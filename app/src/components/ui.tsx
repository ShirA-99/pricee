import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';

import { radius, space, useColors } from '@/theme';

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const c = useColors();
  return <View style={[styles.card, { backgroundColor: c.surface, borderColor: c.border }, style]}>{children}</View>;
}

export function SectionTitle({ children }: { children: ReactNode }) {
  const c = useColors();
  return (
    <Text role="heading" style={[styles.sectionTitle, { color: c.text }]}>
      {children}
    </Text>
  );
}

type ButtonVariant = 'primary' | 'success' | 'outline';

export function Button({
  label,
  onPress,
  variant = 'primary',
  disabled,
  loading,
  icon,
  accessibilityHint,
}: {
  label: string;
  onPress: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  loading?: boolean;
  icon?: string;
  accessibilityHint?: string;
}) {
  const c = useColors();
  const filled = variant !== 'outline';
  const background = variant === 'success' ? c.success : variant === 'primary' ? c.primary : 'transparent';
  const foreground = filled ? c.onPrimary : c.primary;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: disabled || loading, busy: loading }}
      disabled={disabled || loading}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        { backgroundColor: background, borderColor: filled ? background : c.border },
        (disabled || loading) && styles.disabled,
        pressed && styles.pressed,
      ]}>
      {loading ? (
        <ActivityIndicator color={foreground} />
      ) : (
        <Text style={[styles.buttonLabel, { color: foreground }]}>
          {icon ? `${icon} ` : ''}
          {label}
        </Text>
      )}
    </Pressable>
  );
}

type Tone = 'info' | 'warning' | 'danger' | 'success';

export function Notice({ tone = 'info', children }: { tone?: Tone; children: ReactNode }) {
  const c = useColors();
  const palette = {
    info: [c.primarySoft, c.text, 'ⓘ'],
    warning: [c.warningSoft, c.warning, '⚠'],
    danger: [c.dangerSoft, c.danger, '✕'],
    success: [c.successSoft, c.success, '✓'],
  }[tone];
  return (
    <View
      accessibilityRole={tone === 'danger' ? 'alert' : undefined}
      style={[styles.notice, { backgroundColor: palette[0] }]}>
      <Text style={[styles.noticeIcon, { color: palette[1] }]} aria-hidden>
        {palette[2]}
      </Text>
      <Text style={[styles.noticeText, { color: palette[1] }]}>{children}</Text>
    </View>
  );
}

export function Tag({ label, tone = 'neutral' }: { label: string; tone?: 'neutral' | 'warning' | 'success' }) {
  const c = useColors();
  const [bg, fg] =
    tone === 'warning' ? [c.warningSoft, c.warning] : tone === 'success' ? [c.successSoft, c.success] : [c.surfaceMuted, c.textMuted];
  return (
    <View style={[styles.tag, { backgroundColor: bg }]}>
      <Text style={[styles.tagText, { color: fg }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderWidth: 1, borderRadius: radius.lg, padding: space.lg, gap: space.md },
  sectionTitle: { fontSize: 17, fontWeight: '700' },
  button: {
    minHeight: 44,
    paddingHorizontal: space.lg,
    borderRadius: radius.md,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonLabel: { fontSize: 15, fontWeight: '600' },
  disabled: { opacity: 0.5 },
  pressed: { opacity: 0.85 },
  notice: { flexDirection: 'row', gap: space.sm, padding: space.md, borderRadius: radius.md, alignItems: 'flex-start' },
  noticeIcon: { fontSize: 14, fontWeight: '700', lineHeight: 20 },
  noticeText: { flex: 1, fontSize: 14, lineHeight: 20 },
  tag: { paddingHorizontal: space.sm, paddingVertical: 2, borderRadius: radius.pill, alignSelf: 'flex-start' },
  tagText: { fontSize: 12, fontWeight: '600' },
});
