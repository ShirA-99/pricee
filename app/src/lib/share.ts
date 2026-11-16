import { Platform, Share } from 'react-native';

import { formatRM } from './money';
import { PLATFORMS } from './platforms';
import type { ResultView } from './ranking';

/** Share the best deal: the phone's share sheet, the browser's share, or a copy to the clipboard. */
export async function shareBestDeal(title: string, best: ResultView): Promise<'shared' | 'copied' | 'failed'> {
  const message = `Best deal for ${title}: ${formatRM(best.cost.totalSen)} true total on `
    + `${PLATFORMS[best.listing.platform].name} (item, shipping and SST included), found with Pricee.\n`
    + best.listing.product_url;
  try {
    if (Platform.OS === 'web') {
      const nav = typeof navigator !== 'undefined' ? navigator : undefined;
      if (nav?.share) {
        await nav.share({ title: 'Pricee best deal', text: message });
        return 'shared';
      }
      await nav?.clipboard?.writeText(message);
      return 'copied';
    }
    await Share.share({ message, title: 'Pricee best deal' });
    return 'shared';
  } catch {
    return 'failed';
  }
}
