import * as IntentLauncher from 'expo-intent-launcher';
import * as WebBrowser from 'expo-web-browser';
import { Platform } from 'react-native';

import type { PlatformId } from '@/api/types';

import { PLATFORMS } from './platforms';

const FLAG_ACTIVITY_NEW_TASK = 0x10000000;

/** True when one of the marketplace's apps is installed (the packages are declared in the manifest's <queries>). */
async function appInstalled(packages: string[]): Promise<boolean> {
  for (const packageName of packages) {
    try {
      await IntentLauncher.getApplicationIconAsync(packageName);
      return true;
    } catch {
      // not installed: try the next package
    }
  }
  return false;
}

/**
 * Open a listing in the marketplace's own app when it is installed (Android), otherwise in an
 * in-app browser tab. On the web a new tab opens; mobile browsers hand it to the app via App Links.
 *
 * Android: the link is opened as a new task, so the marketplace app comes to the front as itself rather than inside
 * Pricee's task. Shopee, Lazada, TikTok and AliExpress verify their web domains for their apps (App Links), so
 * Android sends the product link straight to the installed app. (expo-intent-launcher ignores `packageName` without
 * a `className`, so the app cannot be named directly.)
 */
export async function openListing(platform: PlatformId, url: string): Promise<void> {
  if (Platform.OS === 'web') {
    window.open(url, '_blank', 'noopener,noreferrer');
    return;
  }
  if (Platform.OS === 'android' && (await appInstalled(PLATFORMS[platform].androidPackages))) {
    try {
      await IntentLauncher.startActivityAsync('android.intent.action.VIEW', { data: url, flags: FLAG_ACTIVITY_NEW_TASK });
      return;
    } catch {
      // nothing could open the link: fall back to the in-app browser tab
    }
  }
  await WebBrowser.openBrowserAsync(url);
}
