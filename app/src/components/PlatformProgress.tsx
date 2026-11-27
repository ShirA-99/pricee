import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';

import type { ComparisonJob, PlatformStatus } from '@/api/types';
import { PLATFORM_ORDER } from '@/lib/platforms';
import { radius, space, useColors } from '@/theme';

import { useReducedMotion } from './motion';
import { PlatformLogo } from './PlatformLogo';
import type { IconName } from './ui';
import { t } from '@/i18n';

function describe(status: PlatformStatus): { icon: IconName; text: string; tone: 'ok' | 'bad' | 'idle' } {
  switch (status.state) {
    case 'pending':
      return { icon: 'ellipsis-horizontal', text: t('Waiting'), tone: 'idle' };
    case 'running':
      return { icon: 'sync', text: t('Searching…'), tone: 'idle' };
    case 'done':
      if (status.saved_at) return { icon: 'archive-outline', text: t('{n} saved', { n: status.result_count }), tone: 'idle' };
      return status.result_count
        ? { icon: 'checkmark-circle', text: t('{n} found', { n: status.result_count }), tone: 'ok' }
        : { icon: 'remove-circle-outline', text: t('No listings'), tone: 'idle' };
    case 'timeout':
      return { icon: 'time-outline', text: t('Timed out'), tone: 'bad' };
    case 'failed':
      return status.needs_check
        ? { icon: 'shield-checkmark-outline', text: t('Needs a check'), tone: 'bad' }
        : { icon: 'alert-circle', text: t('Unavailable'), tone: 'bad' };
    case 'unsupported':
      return { icon: 'remove-circle-outline', text: status.message ?? t('Not connected'), tone: 'idle' };
  }
}

/** One animated bar per platform: fills while searching, solid when done; text and icon as well as colour. */
function Bar({ status }: { status: PlatformStatus }) {
  const c = useColors();
  const reduced = useReducedMotion();
  const [fill] = useState(() => new Animated.Value(0));
  const finished = !['pending', 'running'].includes(status.state);
  useEffect(() => {
    Animated.timing(fill, {
      toValue: finished ? 1 : status.state === 'running' ? 0.75 : 0.08,
      duration: reduced ? 0 : finished ? 350 : 6000,
      easing: finished ? Easing.out(Easing.cubic) : Easing.out(Easing.quad),
      useNativeDriver: false,
    }).start();
  }, [finished, status.state, fill, reduced]);
  const { tone } = describe(status);
  const color = tone === 'bad' ? c.warning : status.state === 'unsupported' ? c.border : c.primary;
  return (
    <View style={[styles.track, { backgroundColor: c.surfaceMuted }]}>
      <Animated.View style={[styles.fill, { backgroundColor: color,
        width: fill.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }]} />
    </View>
  );
}

export function PlatformProgress({ job }: { job: ComparisonJob }) {
  const c = useColors();
  const entries = PLATFORM_ORDER.filter((p) => job.platforms[p]).map((p) => [p, job.platforms[p]!] as const);
  const active = entries.filter(([, s]) => s.state !== 'unsupported');
  const finished = active.filter(([, s]) => !['pending', 'running'].includes(s.state)).length;
  const searching = job.state === 'running' || job.state === 'pending';

  return (
    <View style={styles.wrap} accessibilityLiveRegion="polite">
      <Text style={[styles.summary, { color: c.textMuted }]}>
        {searching ? t('Searching {n} platforms… {done} of {n} done', { n: active.length, done: finished })
          : t('Compared {n} platforms', { n: active.length })}
      </Text>
      {entries.map(([platform, status]) => {
        const { icon, text, tone } = describe(status);
        const color = tone === 'ok' ? c.success : tone === 'bad' ? c.warning : c.textMuted;
        return (
          <View key={platform} style={styles.row}>
            <View style={styles.logo}><PlatformLogo platform={platform} size={16} /></View>
            <Bar status={status} />
            <View style={styles.state}>
              <Ionicons name={icon} size={14} color={color} aria-hidden />
              <Text style={[styles.stateText, { color }]} numberOfLines={1}>{text}</Text>
            </View>
          </View>
        );
      })}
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
  summary: { fontSize: 13, fontWeight: '600' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  logo: { width: 76 },
  track: { flex: 1, height: 8, borderRadius: radius.pill, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: radius.pill },
  state: { width: 120, flexDirection: 'row', alignItems: 'center', gap: 4 },
  stateText: { fontSize: 12, fontWeight: '700' },
  savedNote: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  savedText: { fontSize: 12, lineHeight: 16, flex: 1 },
});
