/**
 * Deep links reaching the app natively. Sharing into Pricee arrives as an internal link from expo-share-intent
 * (handled by ShareIntentHandler), which is not a page: send it to the home screen instead of "not found".
 */
export function redirectSystemPath({ path }: { path: string; initial: boolean }): string {
  try {
    if (path.includes('dataUrl=') || path.includes('expo-share-intent')) return '/';
    return path;
  } catch {
    return '/';
  }
}
