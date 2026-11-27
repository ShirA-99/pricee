import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect, useRef, useState, type ComponentRef } from 'react';
import {
  ActivityIndicator,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from 'react-native';

import { compareLink, compareText, looksLikeLink, type PickedImage } from '@/api/client';
import { pickPhoto, startPhotoComparison } from '@/lib/photos';
import { onFocusSearch } from '@/lib/searchFocus';
import { radius, space, useColors } from '@/theme';

import { Notice } from '../ui';
import { t } from '@/i18n';

/**
 * The storefront's big search bar, used everywhere: paste a Shopee/Lazada link, or tap the camera to search by
 * photo (Lens-style). Pressing Compare starts the right kind of comparison.
 */
export function SearchBar({ size = 'md', autoFocus = false }: { size?: 'md' | 'lg'; autoFocus?: boolean }) {
  const c = useColors();
  const [url, setUrl] = useState('');
  const [photo, setPhoto] = useState<PickedImage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [focused, setFocused] = useState(false);
  const height = size === 'lg' ? 60 : 50;
  const width = useWindowDimensions().width;
  const iconOnly = width < 520; // keep the input usable on 360 px phones
  const showHint = Platform.OS === 'web' && width >= 960 && focused; // drag/paste only exist on the web
  const input = useRef<ComponentRef<typeof TextInput>>(null);
  useEffect(() => onFocusSearch(() => {
    setPhoto(null);
    setTimeout(() => input.current?.focus(), 50);
  }), []);

  const choosePhoto = async () => {
    setError(null);
    const picked = await pickPhoto();
    if (picked.error) setError(picked.error);
    if (picked.image) setPhoto(picked.image);
  };

  const submit = async () => {
    setError(null);
    const text = url.trim();
    if (!photo && text.length < 2) {
      setError('Type a product name, paste a Shopee, Lazada or TikTok Shop link, or tap the camera to search by photo.');
      return;
    }
    setBusy(true);
    try {
      if (photo) {
        await startPhotoComparison(photo);
        setPhoto(null);
      } else if (looksLikeLink(text)) {
        const jobId = await compareLink(text);
        router.push({ pathname: '/results/[jobId]', params: { jobId, url: text } });
        setUrl('');
      } else {
        const jobId = await compareText(text);
        router.push({ pathname: '/results/[jobId]', params: { jobId, q: text } });
        setUrl('');
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.wrap}>
      <View
        style={[styles.bar, { height, borderColor: focused ? c.primary : c.border, backgroundColor: c.surface }]}>
        <Ionicons name={photo ? 'image' : 'link'} size={20} color={c.textMuted} style={styles.leading} aria-hidden />
        {photo ? (
          <View style={styles.photoChip}>
            <Image source={photo.uri} style={styles.thumb} contentFit="cover" accessibilityLabel={t('Chosen photo')} />
            <Text style={[styles.photoText, { color: c.text }]} numberOfLines={1}>{t('Photo ready to search')}</Text>
            <Pressable accessibilityRole="button" accessibilityLabel={t('Remove photo')} onPress={() => setPhoto(null)}
              hitSlop={8}>
              <Ionicons name="close-circle" size={20} color={c.textMuted} />
            </Pressable>
          </View>
        ) : (
          <TextInput
            ref={input}
            value={url}
            onChangeText={(v) => { setUrl(v); setError(null); }}
            onSubmitEditing={submit}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            autoFocus={autoFocus}
            placeholder={iconOnly ? t('Product name or link…') : t('Type a product name or paste a Shopee / Lazada / TikTok link…')}
            placeholderTextColor={c.textMuted}
            autoCapitalize="none"
            autoCorrect={false}
            inputMode="search"
            returnKeyType="search"
            accessibilityLabel={t('Product name or link')}
            style={[styles.input, { color: c.text }, Platform.OS === 'web' && ({ outlineStyle: 'none' } as object)]}
          />
        )}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t('Search by photo')}
          accessibilityHint={t('Choose a product photo; Pricee identifies it and compares prices')}
          onPress={choosePhoto}
          style={({ pressed }) => [styles.camera, { backgroundColor: pressed ? c.primarySoft : 'transparent' }]}>
          <Ionicons name="camera-outline" size={22} color={c.primary} />
        </Pressable>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={photo ? t('Search photo') : t('Compare')}
          disabled={busy}
          onPress={submit}
          style={({ pressed }) => [styles.go, { backgroundColor: pressed ? c.primaryHover : c.primary,
            height: height - 10 }]}>
          {busy ? <ActivityIndicator color={c.onPrimary} /> : (
            <>
              <Ionicons name="search" size={18} color={c.onPrimary} aria-hidden />
              {!iconOnly && <Text style={[styles.goText, { color: c.onPrimary }]}>{photo ? t('Search photo') : t('Compare')}</Text>}
            </>
          )}
        </Pressable>
      </View>
      {error && <Notice tone="danger">{error}</Notice>}
      {showHint && !error && (
        <Text style={[styles.hint, { color: c.textMuted }]}>
          {t('Tip: drag a photo or link anywhere on the page, or paste a photo with Ctrl+V.')}
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  // No flex: 1 here: in the phone header's column it collapses to zero height on Android (the desktop header's
  // wrapper already gives it the row's free width).
  wrap: { gap: space.sm, alignSelf: 'stretch' },
  bar: { flexDirection: 'row', alignItems: 'center', borderWidth: 2, borderRadius: radius.pill, paddingLeft: space.md,
    paddingRight: 5, gap: space.xs },
  leading: { marginRight: 2 },
  hint: { fontSize: 12, paddingLeft: space.lg },
  input: { flex: 1, minWidth: 0, fontSize: 15, height: '100%' },
  photoChip: { flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'center', gap: space.sm },
  thumb: { width: 32, height: 32, borderRadius: 8 },
  photoText: { flex: 1, fontSize: 14, fontWeight: '600' },
  camera: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  go: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: space.lg, borderRadius: radius.pill },
  goText: { fontSize: 15, fontWeight: '800' },
});
