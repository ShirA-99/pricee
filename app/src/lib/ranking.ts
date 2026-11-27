import type { CurrencyRate, MatchScore, PlatformId, ProductListing, RankedResult, ReviewInsight } from '@/api/types';

import { percentOfSen, toSen } from './money';

export type ListingKey = string;
export type MyVouchers = Partial<Record<PlatformId, number>>; // sen per platform

export interface CostView {
  itemSen: number;
  discountSen: number;
  shopVoucherSen: number;
  myVoucherSen: number;
  afterDiscountSen: number;
  sstRate: string;
  sstSen: number;
  shippingSen: number;
  shippingEstimated: boolean;
  totalSen: number;
  fx: CurrencyRate | null;
}

export interface ResultView {
  key: ListingKey;
  rank: number;
  isBestDeal: boolean;
  isSource: boolean;
  listing: ProductListing;
  match: MatchScore;
  cost: CostView;
  insight: ReviewInsight | null;
}

export const listingKey = (listing: ProductListing): ListingKey => `${listing.platform}:${listing.product_id}`;

/**
 * Apply the shopper's own vouchers (entered on this device) and re-rank. A voucher lowers the price
 * before SST, exactly as the backend treats public shop vouchers, so SST is recomputed.
 */
export function rankWithMyVouchers(results: RankedResult[], vouchers: MyVouchers): ResultView[] {
  const views = results.map((r): Omit<ResultView, 'rank' | 'isBestDeal'> => {
    const c = r.landed_cost;
    const backendAfter = toSen(c.after_discount_myr);
    const shipping = toSen(c.shipping_myr);
    const myVoucher = Math.min(vouchers[r.listing.platform] ?? 0, backendAfter);
    const after = backendAfter - myVoucher;
    const sst = myVoucher ? percentOfSen(after, c.sst_rate) : toSen(c.sst_myr);
    return {
      key: listingKey(r.listing),
      isSource: r.is_source,
      listing: r.listing,
      match: r.match,
      insight: r.review_insight ?? null,
      cost: {
        itemSen: toSen(c.item_price_myr),
        discountSen: toSen(c.discount_myr),
        shopVoucherSen: toSen(c.voucher_myr),
        myVoucherSen: myVoucher,
        afterDiscountSen: after,
        sstRate: c.sst_rate,
        sstSen: sst,
        shippingSen: shipping,
        shippingEstimated: c.shipping_estimated,
        totalSen: myVoucher ? after + sst + shipping : toSen(c.total_myr),
        fx: c.fx,
      },
    };
  });

  views.sort((a, b) => tier(a.match) - tier(b.match) || a.cost.totalSen - b.cost.totalSen);
  // Only a strong match is ever headlined as the Best Deal, as on the server.
  return views.map((v, i) => ({ ...v, rank: i + 1, isBestDeal: i === 0 && v.match.strong }));
}

export type MatchTier = 'strong' | 'possible' | 'low';

export function matchTier(match: MatchScore): MatchTier {
  return match.strong ? 'strong' : match.low_confidence ? 'low' : 'possible';
}

function tier(match: MatchScore): number {
  return { strong: 0, possible: 1, low: 2 }[matchTier(match)];
}
