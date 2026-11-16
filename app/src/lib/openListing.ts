import * as IntentLauncher from 'expo-intent-launcher';
import * as WebBrowser from 'expo-web-browser';
import { Platform } from 'react-native';

import type { PlatformId } from '@/api/types';

import { PLATFORMS } from './platforms';

/**
 * Open a listing in the marketplace's own app when it is installed (Android), otherwise in an
 * in-app browser tab. On the web a new tab opens; mobile browsers hand it to the app via App Links.
 */
export async function openListing(platform: PlatformId, url: string): Promise<void> {
  if (Platform.OS === 'web') {
    window.open(url, '_blank', 'noopener,noreferrer');
    return;
  }
  if (Platform.OS === 'android') {
    for (const packageName of PLATFORMS[platform].androidPackages) {
      try {
        await IntentLauncher.startActivityAsync('android.intent.action.VIEW', { data: url, packageName });
        return;
      } catch {
        // app not installed (or refused the link): try the next package, then the browser
      }
    }
  }
  await WebBrowser.openBrowserAsync(url);
}
