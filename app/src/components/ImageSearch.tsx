import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';

import { compareImage, type PickedImage } from '@/api/client';
import { radius, space, useColors } from '@/theme';

import { Button, Notice } from './ui';

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

function validate(asset: ImagePicker.ImagePickerAsset): { image?: PickedImage; error?: string } {
  const size = asset.fileSize ?? asset.file?.size;
  const mimeType = asset.mimeType ?? asset.file?.type ?? 'image/jpeg';
  if (!ALLOWED_TYPES.includes(mimeType)) return { error: 'Choose a JPEG, PNG or WebP image.' };
  if (size !== undefined && size > MAX_BYTES) return { error: 'That image is larger than 5 MB. Choose a smaller one.' };
  const extension = mimeType.split('/')[1].replace('jpeg', 'jpg');
  return {
    image: { uri: asset.uri, mimeType, name: asset.fileName ?? `photo.${extension}`, file: asset.file },
  };
}

export function ImageSearch() {
  const c = useColors();
  const [image, setImage] = useState<PickedImage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const pick = async (useCamera: boolean) => {
    setError(null);
    if (useCamera) {
      const permission = await ImagePicker.requestCameraPermissionsAsync();
      if (!permission.granted) {
        setError('Camera permission is needed to take a photo. You can choose a photo from your gallery instead.');
        return;
      }
    }
    const options: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 0.9 };
    const result = useCamera
      ? await ImagePicker.launchCameraAsync(options)
      : await ImagePicker.launchImageLibraryAsync(options);
    if (result.canceled) return;
    const checked = validate(result.assets[0]);
    setImage(checked.image ?? null);
    setError(checked.error ?? null);
  };

  const submit = async () => {
    if (!image) return;
    setBusy(true);
    setError(null);
    try {
      const jobId = await compareImage(image);
      router.push({ pathname: '/results/[jobId]', params: { jobId } });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.wrap}>
      <View style={styles.row}>
        <View style={[styles.preview, { borderColor: c.border, backgroundColor: c.surfaceMuted }]}>
          {image ? (
            <Image source={image.uri} contentFit="contain" style={styles.previewImage} accessibilityLabel="Selected photo" />
          ) : (
            <Text style={[styles.placeholder, { color: c.textMuted }]}>No photo selected</Text>
          )}
        </View>
        <View style={styles.actions}>
          <Button variant="outline" label={image ? 'Choose another photo' : 'Choose photo'} icon="images-outline" onPress={() => pick(false)} />
          {Platform.OS !== 'web' && <Button variant="outline" label="Take photo" icon="camera-outline" onPress={() => pick(true)} />}
          <Button label="Compare" icon="search" onPress={submit} loading={busy} disabled={!image} />
        </View>
      </View>
      <Text style={[styles.hint, { color: c.textMuted }]}>
        Upload a clear photo of the product (JPEG, PNG or WebP, up to 5 MB). Results are visually similar products,
        so check the match score.
      </Text>
      {error && <Notice tone="danger">{error}</Notice>}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: space.md, alignItems: 'center' },
  preview: {
    width: 140,
    height: 140,
    borderWidth: 1,
    borderStyle: 'dashed',
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  previewImage: { width: 132, height: 132 },
  placeholder: { fontSize: 13, textAlign: 'center', padding: space.sm },
  actions: { gap: space.sm, flexGrow: 1, minWidth: 180 },
  hint: { fontSize: 13, lineHeight: 18 },
});
