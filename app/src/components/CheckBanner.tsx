import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { resumePlatform } from '@/api/client';
import type { PlatformId } from '@/api/types';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import { refreshHealth, useHealth } from '@/lib/useHealth';
import { MAX_WIDTH, space, useColors } from '@/theme';

import { Button } from './ui';
import { t } from '@/i18n';

type Outcome = 'idle' | 'checking' | 'resumed' | 'still';

/** "I've done it, check now": probes the marketplace after the check was solved in the Pricee Chrome. */
export function ResumeButton({ platform, onResumed, named = false }: {
  platform: PlatformId;
  onResumed?: () => void;
  named?: boolean; // say which marketplace, when several buttons are shown together
}) {
  const c = useColors();
  const [outcome, setOutcome] = useState<Outcome>('idle');
  const name = PLATFORMS[platform].name;

  const resume = async () => {
    setOutcome('checking');
    try {
      const ok = await resumePlatform(platform);
      setOutcome(ok ? 'resumed' : 'still');
      await refreshHealth();
      if (ok) onResumed?.();
    } catch {
      setOutcome('still');
    }
  };

  if (outcome === 'resumed') {
    return (
      <View style={styles.row}>
        <Ionicons name="checkmark-circle" size={16} color={c.success} />
        <Text style={[styles.note, { color: c.success }]}>{name} is back.</Text>
      </View>
    );
  }
  return (
    <View style={styles.stack}>
      <Button label={outcome === 'checking' ? t('Checking…') : named ? t('Done on {name}, check now', { name }) : t("I've done it, check now")}
        icon="refresh-outline"
        size="sm" variant="outline" onPress={resume} disabled={outcome === 'checking'} />
      {outcome === 'still' && (
        <Text style={[styles.note, { color: c.warning }]}>
          {name} still shows the check. Finish it in the Pricee Chrome window, then try again.
        </Text>
      )}
    </View>
  );
}

/** App-wide notice while a marketplace waits for a person to complete a verification check. */
export function CheckBanner() {
  const c = useColors();
  const { health } = useHealth();
  const waiting = PLATFORM_ORDER.filter((p) => health?.platforms?.[p]?.needs_check);
  if (!waiting.length) return null;
  const names = waiting.map((p) => PLATFORMS[p].name).join(' and ');
  return (
    <View style={[styles.banner, { backgroundColor: c.warningSoft, borderColor: c.warning }]}
      accessibilityRole="alert">
      <View style={styles.inner}>
        <Ionicons name="shield-checkmark-outline" size={20} color={c.warning} aria-hidden />
        <Text style={[styles.text, { color: c.text }]}>
          <Text style={styles.bold}>{names} {waiting.length > 1 ? 'need' : 'needs'} a quick check.</Text>
          {' '}Solve it in the Pricee Chrome window on the PC; Pricee resumes by itself. Saved {names} results
          are shown meanwhile.
        </Text>
        <View style={styles.actions}>
          {waiting.map((p) => <ResumeButton key={p} platform={p} named={waiting.length > 1} />)}
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: { borderBottomWidth: 1 },
  inner: { width: '100%', maxWidth: MAX_WIDTH, alignSelf: 'center', paddingHorizontal: space.lg,
    paddingVertical: space.sm, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.md },
  text: { flex: 1, minWidth: 220, fontSize: 13, lineHeight: 18 },
  bold: { fontWeight: '800' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, maxWidth: '100%', flexShrink: 1 },
  stack: { gap: 4, alignItems: 'flex-start' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  note: { fontSize: 12, lineHeight: 16, fontWeight: '600' },
});
