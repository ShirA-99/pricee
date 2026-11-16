import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';

import { compareImage, type PickedImage } from '@/api/client';

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

export function validatePhoto(asset: ImagePicker.ImagePickerAsset): { image?: PickedImage; error?: string } {
  const size = asset.fileSize ?? asset.file?.size;
  const mimeType = asset.mimeType ?? asset.file?.type ?? 'image/jpeg';
  if (!ALLOWED_TYPES.includes(mimeType)) return { error: 'Choose a JPEG, PNG or WebP image.' };
  if (size !== undefined && size > MAX_BYTES) return { error: 'That image is larger than 5 MB. Choose a smaller one.' };
  const extension = mimeType.split('/')[1].replace('jpeg', 'jpg');
  return { image: { uri: asset.uri, mimeType, name: asset.fileName ?? `photo.${extension}`, file: asset.file } };
}

/** Opens the gallery (or the camera) and validates the chosen photo. Resolves to nothing if cancelled. */
export async function pickPhoto(useCamera = false): Promise<{ image?: PickedImage; error?: string }> {
  if (useCamera) {
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) {
      return { error: 'Camera permission is needed to take a photo. You can choose one from your gallery instead.' };
    }
  }
  const options: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 0.9 };
  const result = useCamera ? await ImagePicker.launchCameraAsync(options) : await ImagePicker.launchImageLibraryAsync(options);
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
