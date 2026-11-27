import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { getHealth } from '@/api/client';
import type { Health } from '@/api/types';
import { ResumeButton } from '@/components/CheckBanner';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Page } from '@/components/shell/Page';
import { Button, Card, Notice, SectionTitle, type IconName } from '@/components/ui';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import {
  DEFAULT_SERVER, getAccessKey, isValidServerUrl, normalizeServerUrl, setServer, useServerUrl, useServerVersion,
} from '@/lib/server';
import { radius, space, useColors, useThemePreference, type ThemePreference } from '@/theme';
import { LANGUAGES, setLanguage, t, useLanguage } from '@/i18n';

type Check = { state: 'idle' } | { state: 'checking' } | { state: 'ok'; url: string; health: Health }
  | { state: 'error'; message: string };

const THEMES: { id: ThemePreference; label: string; icon: IconName }[] = [
  { id: 'system', label: 'System', icon: 'phone-portrait-outline' },
  { id: 'light', label: 'Light', icon: 'sunny-outline' },
  { id: 'dark', label: 'Dark', icon: 'moon-outline' },
];

export default function SettingsScreen() {
  const c = useColors();
  const server = useServerUrl();
  useServerVersion(); // re-render when the saved key changes
  const savedKey = getAccessKey();
  const { preference, setPreference } = useThemePreference();
  const language = useLanguage();
  const [draft, setDraft] = useState(server);
  const [keyDraft, setKeyDraft] = useState(savedKey);
  const [showKey, setShowKey] = useState(false);
  const [check, setCheck] = useState<Check>({ state: 'idle' });
  const valid = isValidServerUrl(draft);
  const changed = valid && (normalizeServerUrl(draft) !== server || keyDraft.trim() !== savedKey);

  const test = async (): Promise<boolean> => {
    if (!valid) return false;
    const url = normalizeServerUrl(draft);
    setCheck({ state: 'checking' });
    try {
      const health = await getHealth(url, keyDraft.trim());
      setCheck({ state: 'ok', url, health });
      return true;
    } catch (e) {
      setCheck({ state: 'error', message: e instanceof Error ? e.message : String(e) });
      return false;
    }
  };

  const save = async () => {
    const saved = await setServer(normalizeServerUrl(draft) === DEFAULT_SERVER ? null : draft, keyDraft);
    setDraft(saved);
    if (check.state !== 'ok') await test();
  };

  const reset = async () => {
    setDraft(await setServer(null, ''));
    setKeyDraft('');
    setCheck({ state: 'idle' });
  };

  const edit = (setter: (v: string) => void) => (value: string) => {
    setter(value);
    setCheck({ state: 'idle' });
  };

  return (
    <Page>
      <SectionTitle>{t('Settings')}</SectionTitle>

      <Card style={styles.card}>
        <View style={styles.cardHead}>
          <View style={[styles.headIcon, { backgroundColor: c.primarySoft }]}>
            <Ionicons name="server-outline" size={20} color={c.primary} />
          </View>
          <View style={styles.flex}>
            <Text style={[styles.cardTitle, { color: c.text }]}>{t('Pricee server')}</Text>
            <Text style={[styles.muted, { color: c.textMuted }]}>
              {Platform.OS === 'web'
                ? t('The backend this site talks to.')
                : t('The PC running the Pricee backend: its tunnel address (https://….trycloudflare.com) or its Wi-Fi address, for example 192.168.0.22:8000.')}
            </Text>
          </View>
        </View>

        <Text style={[styles.label, { color: c.text }]}>{t('Server address')}</Text>
        <TextInput
          value={draft}
          onChangeText={edit(setDraft)}
          onSubmitEditing={test}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType={Platform.OS === 'web' ? 'default' : 'url'}
          placeholder={t('http://192.168.0.22:8000')}
          placeholderTextColor={c.textMuted}
          accessibilityLabel={t('Server address')}
          style={[styles.input, { color: c.text, borderColor: valid ? c.border : c.danger, backgroundColor: c.background }]}
        />
        {!valid && <Text style={[styles.muted, { color: c.danger }]}>{t('Enter an address like 192.168.0.22:8000.')}</Text>}
        <Text style={[styles.muted, { color: c.textMuted }]}>
          {t('In use:')} {server}{server === DEFAULT_SERVER ? ` (${t('default')})` : ''}
        </Text>

        <Text style={[styles.label, { color: c.text }]}>{t('Access key')}</Text>
        <View style={[styles.keyRow, { borderColor: c.border, backgroundColor: c.background }]}>
          <TextInput
            value={keyDraft}
            onChangeText={edit(setKeyDraft)}
            onSubmitEditing={test}
            secureTextEntry={!showKey}
            autoCapitalize="none"
            autoCorrect={false}
            placeholder={t('Only needed for a tunnel address')}
            placeholderTextColor={c.textMuted}
            accessibilityLabel={t('Access key')}
            style={[styles.keyInput, { color: c.text }]}
          />
          <Pressable onPress={() => setShowKey((s) => !s)} accessibilityRole="button"
            accessibilityLabel={showKey ? t('Hide access key') : t('Show access key')} style={styles.eye}>
            <Ionicons name={showKey ? 'eye-off-outline' : 'eye-outline'} size={20} color={c.textMuted} />
          </Pressable>
        </View>

        <View style={styles.row}>
          <Button label={t('Test connection')} icon="pulse-outline" variant="outline" size="sm" onPress={test}
            disabled={!valid || check.state === 'checking'} />
          <Button label={t('Save')} icon="checkmark" size="sm" onPress={save} disabled={!changed} />
          {(server !== DEFAULT_SERVER || savedKey !== '') && (
            <Button label={t('Use default')} icon="refresh-outline" variant="ghost" size="sm" onPress={reset} />
          )}
        </View>

        {check.state === 'checking' && <Notice tone="info">{t('Checking {url}…', { url: normalizeServerUrl(draft) })}</Notice>}
        {check.state === 'error' && <Notice tone="danger">{check.message}</Notice>}
        {check.state === 'ok' && (
          <View style={[styles.result, { borderColor: c.border }]}>
            <View style={styles.row}>
              <Ionicons name="checkmark-circle" size={20} color={c.success} />
              <Text style={[styles.ok, { color: c.text }]}>{t('Connected to {url}', { url: check.url })}</Text>
            </View>
            {check.health.demo_mode && <Notice tone="warning">{t('This server is in demo mode (sample data).')}</Notice>}
            {PLATFORM_ORDER.map((p) => {
              const status = check.health.platforms?.[p];
              const connected = status?.connected !== false;
              const ready = connected && !status?.needs_check;
              return (
                <View key={p} style={styles.platformRow}>
                  <View style={styles.logo}><PlatformLogo platform={p} size={18} /></View>
                  <View style={[styles.flex, styles.statusCol]}>
                    <Text style={[styles.muted, { color: ready ? c.success : c.warning }]}>
                      {ready ? t('Ready') : status?.needs_check ? t('Needs a quick check in the Pricee Chrome')
                        : status?.message ?? t('{platform} needs attention', { platform: PLATFORMS[p].name })}
                    </Text>
                    {status?.needs_check && <ResumeButton platform={p} onResumed={test} />}
                  </View>
                </View>
              );
            })}
          </View>
        )}
      </Card>

      <Card style={styles.card}>
        <View style={styles.cardHead}>
          <View style={[styles.headIcon, { backgroundColor: c.primarySoft }]}>
            <Ionicons name="contrast-outline" size={20} color={c.primary} />
          </View>
          <Text style={[styles.cardTitle, styles.flex, { color: c.text }]}>{t('Appearance')}</Text>
        </View>
        <View style={styles.segment} accessibilityRole="radiogroup">
          {THEMES.map((theme) => {
            const active = preference === theme.id;
            return (
              <Pressable key={theme.id} accessibilityRole="radio" accessibilityState={{ checked: active }}
                onPress={() => setPreference(theme.id)}
                style={[styles.segmentItem, { borderColor: active ? c.primary : c.border,
                  backgroundColor: active ? c.primarySoft : c.surface }]}>
                <Ionicons name={theme.icon} size={18} color={active ? c.primary : c.textMuted} />
                <Text style={[styles.segmentText, { color: active ? c.primary : c.text }]}>{t(theme.label)}</Text>
              </Pressable>
            );
          })}
        </View>
      </Card>

      <Card style={styles.card}>
        <View style={styles.cardHead}>
          <View style={[styles.headIcon, { backgroundColor: c.primarySoft }]}>
            <Ionicons name="language-outline" size={20} color={c.primary} />
          </View>
          <Text style={[styles.cardTitle, styles.flex, { color: c.text }]}>{t('Language')}</Text>
        </View>
        <View style={styles.segment} accessibilityRole="radiogroup">
          {LANGUAGES.map((lang) => {
            const active = language === lang.code;
            return (
              <Pressable key={lang.code} accessibilityRole="radio" accessibilityState={{ checked: active }}
                accessibilityLabel={lang.label} onPress={() => setLanguage(lang.code)}
                style={[styles.segmentItem, { borderColor: active ? c.primary : c.border,
                  backgroundColor: active ? c.primarySoft : c.surface }]}>
                <Text style={[styles.segmentText, { color: active ? c.primary : c.text }]}>{lang.label}</Text>
              </Pressable>
            );
          })}
        </View>
        <Text style={{ color: c.textMuted, fontSize: 13, lineHeight: 18 }}>
          {t('Buying advice and review summaries are also written in this language.')}
        </Text>
      </Card>
    </Page>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  card: { gap: space.md, maxWidth: 640, width: '100%' },
  cardHead: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  headIcon: { width: 40, height: 40, borderRadius: radius.md, alignItems: 'center', justifyContent: 'center' },
  cardTitle: { fontSize: 17, fontWeight: '800' },
  label: { fontSize: 14, fontWeight: '700' },
  muted: { fontSize: 13, lineHeight: 18 },
  input: { borderWidth: 1, borderRadius: radius.md, paddingHorizontal: space.md, paddingVertical: 12, fontSize: 16 },
  keyRow: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderRadius: radius.md },
  keyInput: { flex: 1, minWidth: 0, paddingHorizontal: space.md, paddingVertical: 12, fontSize: 16 },
  eye: { paddingHorizontal: space.md, paddingVertical: 10 },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.sm },
  result: { borderWidth: 1, borderRadius: radius.md, padding: space.md, gap: space.sm },
  ok: { fontSize: 14, fontWeight: '700' },
  platformRow: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  logo: { width: 96 },
  statusCol: { gap: 4 },
  segment: { flexDirection: 'row', gap: space.sm },
  segmentItem: { flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6,
    borderWidth: 1, borderRadius: radius.md, paddingVertical: 10 },
  segmentText: { fontSize: 14, fontWeight: '700' },
});
