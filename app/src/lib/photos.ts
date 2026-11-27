import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { Alert, Platform } from 'react-native';

import { compareImage, type PickedImage } from '@/api/client';
import { t } from '@/i18n';

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

export function validatePhoto(asset: ImagePicker.ImagePickerAsset): { image?: PickedImage; error?: string } {
  const size = asset.fileSize ?? asset.file?.size;
  const mimeType = asset.mimeType ?? asset.file?.type ?? 'image/jpeg';
  if (!ALLOWED_TYPES.includes(mimeType)) return { error: t('Choose a JPEG, PNG or WebP image.') };
  if (size !== undefined && size > MAX_BYTES) return { error: t('That image is larger than 5 MB. Choose a smaller one.') };
  const extension = mimeType.split('/')[1].replace('jpeg', 'jpg');
  return { image: { uri: asset.uri, mimeType, name: asset.fileName ?? `photo.${extension}`, file: asset.file } };
}

/** A dropped or pasted image file (web), checked with the same rules as a picked photo. */
export function photoFromFile(file: File): { image?: PickedImage; error?: string } {
  return validatePhoto({
    uri: URL.createObjectURL(file),
    fileName: file.name || undefined,
    mimeType: file.type,
    fileSize: file.size,
    file,
    width: 0,
    height: 0,
  } as ImagePicker.ImagePickerAsset);
}

type Source = 'camera' | 'gallery';

/** On a phone, ask whether to take a photo or pick one; the web always opens the file picker. */
function askSource(): Promise<Source | null> {
  if (Platform.OS === 'web') return Promise.resolve('gallery');
  return new Promise((resolve) => {
    Alert.alert(t('Search by photo'), t('Take a photo of the product, or choose one you already have.'), [
      { text: t('Cancel'), style: 'cancel', onPress: () => resolve(null) },
      { text: t('Gallery'), onPress: () => resolve('gallery') },
      { text: t('Take photo'), onPress: () => resolve('camera') },
    ], { cancelable: true, onDismiss: () => resolve(null) });
  });
}

/**
 * Opens the camera or gallery (asking which on a phone, unless `source` is given) and validates the chosen
 * photo. Resolves to nothing if cancelled.
 */
export async function pickPhoto(source?: Source): Promise<{ image?: PickedImage; error?: string }> {
  const from = source ?? (await askSource());
  if (!from) return {};
  if (from === 'camera') {
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) {
      return { error: t('Camera permission is needed to take a photo. You can choose one from your gallery instead.') };
    }
  }
  // Phone cameras make large files; 0.7 keeps a 12 MP photo well under the 5 MB limit.
  const options: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: from === 'camera' ? 0.7 : 0.9 };
  const result = from === 'camera'
    ? await ImagePicker.launchCameraAsync(options)
    : await ImagePicker.launchImageLibraryAsync(options);
  if (result.canceled) return {};
  return validatePhoto(result.assets[0]);
}

// The photo behind each photo comparison, kept in memory only (never stored), so the results page can show it and
// re-run with another name ("Not right? Try: …").
const photos = new Map<string, PickedImage>();

export function photoFor(jobId: string): PickedImage | undefined {
  return photos.get(jobId);
}

export async function startPhotoComparison(image: PickedImage, name?: string, replace = false): Promise<void> {
  const jobId = await compareImage(image, name);
  photos.set(jobId, image);
  const target = { pathname: '/results/[jobId]' as const, params: { jobId } };
  if (replace) router.replace(target);
  else router.push(target);
}
