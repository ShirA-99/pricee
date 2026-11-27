import { router } from 'expo-router';
import { useShareIntent } from 'expo-share-intent';
import { useEffect } from 'react';
import { Alert } from 'react-native';

import { compareLink, compareText, looksLikeLink } from '@/api/client';
import { startPhotoComparison } from '@/lib/photos';

const LINK = /https?:\/\/\S+/i;

/**
 * Share to Pricee (Android): a product link or photo shared from the Shopee, Lazada or TikTok app (or any app)
 * starts a comparison straight away. Links compare the product, photos run a photo search, other text is searched
 * as a product name.
 */
export function ShareIntentHandler() {
  const { hasShareIntent, shareIntent, resetShareIntent } = useShareIntent();

  useEffect(() => {
    if (!hasShareIntent) return;
    const start = async () => {
      const text = (shareIntent.text ?? '').trim();
      const link = shareIntent.webUrl ?? text.match(LINK)?.[0] ?? null;
      const image = shareIntent.files?.find((f) => f.mimeType?.startsWith('image/'));
      try {
        if (link && looksLikeLink(link)) {
          const jobId = await compareLink(link);
          router.push({ pathname: '/results/[jobId]', params: { jobId, url: link } });
        } else if (image) {
          await startPhotoComparison({ uri: image.path, name: image.fileName ?? 'shared-photo.jpg',
            mimeType: image.mimeType });
        } else if (text.length >= 2) {
          const query = (shareIntent.meta?.title ?? text).slice(0, 150);
          const jobId = await compareText(query);
          router.push({ pathname: '/results/[jobId]', params: { jobId, q: query } });
        }
      } catch (e) {
        Alert.alert('Pricee', e instanceof Error ? e.message : String(e));
      } finally {
        resetShareIntent();
      }
    };
    start();
  }, [hasShareIntent, shareIntent, resetShareIntent]);

  return null;
}
