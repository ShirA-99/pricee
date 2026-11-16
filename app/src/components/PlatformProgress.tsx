import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

import type { ComparisonJob, PlatformStatus } from '@/api/types';
import { PLATFORM_ORDER } from '@/lib/platforms';
import { radius, space, useColors } from '@/theme';

import { PlatformLogo } from './PlatformLogo';

function describe(status: PlatformStatus): { icon: string; text: string } {
  switch (status.state) {
    case 'pending':
      return { icon: '…', text: 'Waiting' };
    case 'running':
      return { icon: '', text: 'Searching' };
    case 'done':
      return status.result_count
        ? { icon: '✓', text: `${status.result_count} found` }
        : { icon: '–', text: 'No listings' };
    case 'timeout':
      return { icon: '⏱', text: 'Timed out' };
    case 'failed':
      return { icon: '✕', text: 'Unavailable' };
    case 'unsupported':
      return { icon: '–', text: status.message ?? 'Not connected' };
  }
}

/** Per-platform search status, with text and icons as well as colour (WCAG non-colour indicators). */
export function PlatformProgress({ job }: { job: ComparisonJob }) {
  const c = useColors();
  const entries = PLATFORM_ORDER.filter((p) => job.platforms[p]).map((p) => [p, job.platforms[p]!] as const);
  const active = entries.filter(([, s]) => s.state !== 'unsupported');
  const finished = active.filter(([, s]) => !['pending', 'running'].includes(s.state)).length;
  const searching = job.state === 'running' || job.state === 'pending';

  return (
    <View style={styles.wrap} accessibilityLiveRegion="polite">
      <Text style={[styles.summary, { color: c.textMuted }]}>
        {searching
          ? `Searching ${active.length} platforms… ${finished} of ${active.length} done`
          : `Compared ${active.length} platforms`}
      </Text>
      <View style={styles.chips}>
        {entries.map(([platform, status]) => {
          const { icon, text } = describe(status);
          const bad = status.state === 'failed' || status.state === 'timeout';
          const ok = status.state === 'done' && status.result_count > 0;
          return (
            <View
              key={platform}
              style={[
                styles.chip,
                {
                  backgroundColor: bad ? c.warningSoft : ok ? c.successSoft : c.surface,
                  borderColor: c.border,
                },
              ]}>
              <PlatformLogo platform={platform} size={16} />
              {status.state === 'running' ? (
                <ActivityIndicator size="small" color={c.primary} />
              ) : (
                <Text style={{ color: bad ? c.warning : ok ? c.success : c.textMuted }}>{icon}</Text>
              )}
              <Text style={[styles.chipText, { color: bad ? c.warning : ok ? c.success : c.textMuted }]}>{text}</Text>
            </View>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  summary: { fontSize: 13 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: space.md,
    paddingVertical: 6,
    borderRadius: radius.pill,
    borderWidth: 1,
  },
  chipText: { fontSize: 13, fontWeight: '600' },
});
