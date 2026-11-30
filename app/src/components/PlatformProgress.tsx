import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Animated, Easing, StyleSheet, Text, View } from 'react-native';

import type { ComparisonJob, PlatformId, PlatformStatus } from '@/api/types';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import { radius, space, useColors } from '@/theme';

import { useReducedMotion } from './motion';
import { PlatformLogo } from './PlatformLogo';
import type { IconName } from './ui';
import { t } from '@/i18n';

type Tone = 'busy' | 'ok' | 'empty' | 'bad' | 'off';

function describe(status: PlatformStatus): { icon: IconName | null; text: string; tone: Tone } {
  switch (status.state) {
    case 'pending':
      return { icon: null, text: t('Waiting'), tone: 'busy' };
    case 'running':
      return { icon: null, text: t('Searching…'), tone: 'busy' };
    case 'done':
      if (status.saved_at) return { icon: 'archive-outline', text: t('{n} saved', { n: status.result_count }), tone: 'ok' };
      return status.result_count
        ? { icon: 'checkmark-circle', text: t('{n} found', { n: status.result_count }), tone: 'ok' }
        : { icon: 'remove-circle-outline', text: t('No listings'), tone: 'empty' };
    case 'timeout':
      return { icon: 'time-outline', text: t('Timed out'), tone: 'bad' };
    case 'failed':
      return status.needs_check
        ? { icon: 'shield-checkmark-outline', text: t('Needs a check'), tone: 'bad' }
        : { icon: 'alert-circle', text: t('Unavailable'), tone: 'bad' };
    case 'unsupported':
      return { icon: 'remove-circle-outline', text: status.message ?? t('Not connected'), tone: 'off' };
  }
}

/** One marketplace: its logo and what it is doing now (spinner, listings found, or the problem) by icon and text as
 * well as colour. */
function Chip({ platform, status }: { platform: PlatformId; status: PlatformStatus }) {
  const c = useColors();
  const { icon, text, tone } = describe(status);
  const fg = tone === 'ok' ? c.success : tone === 'bad' ? c.warning : c.textMuted;
  const bg = tone === 'ok' ? c.successSoft : tone === 'bad' ? c.warningSoft : c.surfaceMuted;
  return (
    <View style={[styles.chip, { backgroundColor: bg, borderColor: tone === 'bad' ? c.warning : 'transparent',
      opacity: tone === 'off' ? 0.6 : 1 }]}
      accessible accessibilityLabel={`${PLATFORMS[platform].name}: ${text}`}>
      <PlatformLogo platform={platform} size={14} />
      <View style={styles.chipState}>
        {icon ? <Ionicons name={icon} size={14} color={fg} aria-hidden />
          : <ActivityIndicator size="small" color={c.primary} style={styles.spinner} />}
        {/* compact on screen (spinner alone, or the count); screen readers get the full words above */}
        {tone !== 'busy' && (
          <Text style={[styles.chipText, { color: fg }]} numberOfLines={1}>
            {tone === 'ok' && !status.saved_at ? String(status.result_count) : tone === 'empty' ? '0' : text}
          </Text>
        )}
      </View>
    </View>
  );
}

/** The real share of marketplaces that have answered: moves only when one finishes, never on a timer. */
function OverallBar({ share }: { share: number }) {
  const c = useColors();
  const reduced = useReducedMotion();
  const [fill] = useState(() => new Animated.Value(0));
  useEffect(() => {
    Animated.timing(fill, { toValue: share, duration: reduced ? 0 : 400, easing: Easing.out(Easing.cubic),
      useNativeDriver: false }).start();
  }, [share, fill, reduced]);
  return (
    <View style={[styles.track, { backgroundColor: c.surfaceMuted }]} accessibilityElementsHidden>
      <Animated.View style={[styles.fill, { backgroundColor: c.primary,
        width: fill.interpolate({ inputRange: [0, 1], outputRange: ['4%', '100%'] }) }]} />
    </View>
  );
}

export function PlatformProgress({ job }: { job: ComparisonJob }) {
  const c = useColors();
  const entries = PLATFORM_ORDER.filter((p) => job.platforms[p]).map((p) => [p, job.platforms[p]!] as const);
  const active = entries.filter(([, s]) => s.state !== 'unsupported');
  const finished = active.filter(([, s]) => !['pending', 'running'].includes(s.state)).length;
  const listings = active.reduce((n, [, s]) => n + s.result_count, 0);
  const searching = job.state === 'running' || job.state === 'pending';

  return (
    <View style={styles.wrap} accessibilityLiveRegion="polite">
      <View style={styles.head}>
        {searching ? <ActivityIndicator size="small" color={c.primary} style={styles.spinner} />
          : <Ionicons name="checkmark-circle" size={16} color={c.success} aria-hidden />}
        <Text style={[styles.summary, { color: c.text }]}>
          {searching ? t('{done} of {n} marketplaces done', { done: finished, n: active.length })
            : t('Compared {n} platforms', { n: active.length })}
          {!searching && <Text style={{ color: c.textMuted }}> · {t('{n} listings checked', { n: listings })}</Text>}
        </Text>
      </View>
      {searching && <OverallBar share={active.length ? finished / active.length : 0} />}
      <View style={styles.chips}>
        {entries.map(([platform, status]) => <Chip key={platform} platform={platform} status={status} />)}
      </View>
      {entries.filter(([, s]) => s.saved_at && s.message).map(([platform, s]) => (
        <View key={`saved-${platform}`} style={styles.savedNote}>
          <Ionicons name="archive-outline" size={13} color={c.textMuted} aria-hidden />
          <Text style={[styles.savedText, { color: c.textMuted }]}>{s.message}</Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  head: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  summary: { flex: 1, fontSize: 13, fontWeight: '700' },
  spinner: { transform: [{ scale: 0.75 }], width: 16, height: 16 },
  track: { height: 4, borderRadius: radius.pill, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: radius.pill },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  chip: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: space.md, paddingVertical: 6 },
  chipState: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  chipText: { fontSize: 12, fontWeight: '700' },
  savedNote: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  savedText: { fontSize: 12, lineHeight: 16, flex: 1 },
});
