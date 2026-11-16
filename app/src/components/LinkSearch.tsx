import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { compareLink } from '@/api/client';
import { radius, space, useColors } from '@/theme';

import { Button, Notice } from './ui';

export function LinkSearch() {
  const c = useColors();
  const [url, setUrl] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    const trimmed = url.trim();
    if (!trimmed) {
      setError('Paste a Shopee or Lazada product link first.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const jobId = await compareLink(trimmed);
      router.push({ pathname: '/results/[jobId]', params: { jobId, url: trimmed } });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.wrap}>
      <View style={styles.row}>
        <TextInput
          value={url}
          onChangeText={(value) => {
            setUrl(value);
            setError(null);
          }}
          onSubmitEditing={submit}
          placeholder="Paste a Shopee or Lazada product link"
          placeholderTextColor={c.textMuted}
          autoCapitalize="none"
          autoCorrect={false}
          inputMode="url"
          keyboardType="url"
          returnKeyType="search"
          accessibilityLabel="Product link"
          accessibilityHint="Paste a Shopee Malaysia or Lazada Malaysia product link"
          style={[styles.input, { color: c.text, borderColor: error ? c.danger : c.border, backgroundColor: c.surfaceMuted }]}
        />
        <Button label="Compare" icon="search" onPress={submit} loading={busy} />
      </View>
      <Text style={[styles.hint, { color: c.textMuted }]}>
        Paste a product link from Shopee Malaysia or Lazada Malaysia. Share links (shp.ee, s.lazada.com.my) work too.
      </Text>
      {error && <Notice tone="danger">{error}</Notice>}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  input: {
    flex: 1,
    minWidth: 220,
    minHeight: 48,
    borderWidth: 1,
    borderRadius: radius.md,
    paddingHorizontal: space.md,
    fontSize: 15,
  },
  hint: { fontSize: 13, lineHeight: 18 },
});
