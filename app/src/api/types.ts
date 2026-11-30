// Mirrors backend/app/schemas.py. Money values arrive as decimal strings to avoid float rounding.

export type PlatformId = 'shopee' | 'lazada' | 'taobao' | 'aliexpress' | 'tiktok';
export type CurrencyCode = 'MYR' | 'CNY' | 'USD';
export type InputType = 'link' | 'image' | 'text';
export type JobState = 'pending' | 'running' | 'completed' | 'failed';
export type PlatformState = 'pending' | 'running' | 'done' | 'failed' | 'timeout' | 'unsupported';

export interface ShopVoucher {
  amount: string;
  min_spend: string;
  label: string | null;
}

export interface ProductListing {
  platform: PlatformId;
  product_id: string;
  title: string;
  product_url: string;
  price: string;
  currency: CurrencyCode;
  original_price: string | null;
  shop_vouchers: ShopVoucher[];
  shipping_fee: string | null;
  image_url: string | null;
  brand_model: string | null;
  specifications: Record<string, string>;
  category: string | null;
  seller: string | null;
  // Trust and delivery, when the marketplace shows them
  rating?: number | null;
  rating_count?: number | null;
  sold_count?: number | null;
  official_store?: string | null;
  ships_from?: string | null;
  ships_locally?: boolean | null;
  delivery_min_days?: number | null;
  delivery_max_days?: number | null;
  retrieved_at: string;
}

export interface SourceProduct {
  input_type: InputType;
  title: string;
  platform: PlatformId | null;
  product_id: string | null;
  product_url: string | null;
  image_url: string | null;
  brand_model: string | null;
  specifications: Record<string, string>;
  category: string | null;
  search_terms: string;
  note: string | null;
  alternatives: string[];
}

export interface CurrencyRate {
  from_currency: CurrencyCode;
  to_currency: CurrencyCode;
  rate: string;
  retrieved_at: string;
  is_stale: boolean;
}

export interface MatchScore {
  title: number | null;
  image: number | null;
  specification: number | null;
  brand_model: number | null;
  confidence: number;
  low_confidence: boolean;
  strong: boolean;
  /** Plain-language rule outcomes ("Same model code: A1638"). */
  reasons?: string[];
  /** Priced far below the other strong matches: possibly fake, used or a different variant (never the Best Deal). */
  price_warning?: string | null;
}

export interface LandedCost {
  currency_in: CurrencyCode;
  item_price_myr: string;
  discount_myr: string;
  voucher_myr: string;
  after_discount_myr: string;
  sst_rate: string;
  sst_myr: string;
  shipping_myr: string;
  shipping_estimated: boolean;
  total_myr: string;
  fx: CurrencyRate | null;
}

export interface RankedResult {
  rank: number;
  is_best_deal: boolean;
  is_source: boolean;
  listing: ProductListing;
  match: MatchScore;
  landed_cost: LandedCost;
  review_insight?: ReviewInsight | null;
}

export type InsightSource = 'claude' | 'local' | 'rules';

export interface ReviewInsight {
  source: InsightSource;
  rating: number | null;
  count: number;
  /** Stars (5 → 1) to number of reviews, when the marketplace shows it. */
  distribution: Partial<Record<number, number>>;
  summary: string;
  pros: string[];
  cons: string[];
  sample_size: number;
}

export interface Advice {
  source: InsightSource;
  headline: string;
  points: string[];
  pick_rank: number | null;
}

export interface PlatformStatus {
  state: PlatformState;
  result_count: number;
  message: string | null;
  /** Set when live results weren't possible and saved ones from this time were used. */
  saved_at?: string | null;
  /** The marketplace is waiting for a person to complete a verification check. */
  needs_check?: boolean;
}

export interface ComparisonJob {
  id: string;
  input_type: InputType;
  state: JobState;
  source: SourceProduct | null;
  platforms: Partial<Record<PlatformId, PlatformStatus>>;
  results: RankedResult[];
  warnings: string[];
  error: string | null;
  created_at: string;
  completed_at: string | null;
  language?: string;
  /** Review insights and buying advice arrive after the ranking. */
  enrichment?: 'none' | 'pending' | 'done' | 'skipped';
  advice?: Advice | null;
}

export interface PlatformHealth {
  connected: boolean;
  last_state: PlatformState | null;
  message: string | null;
  checked_at: string | null;
  needs_check?: boolean;
  check_until?: string | null;
}

export interface Health {
  status: string;
  demo_mode: boolean;
  image_search: boolean;
  photo_identifier: 'google' | 'local';
  platforms: Record<PlatformId, PlatformHealth>;
}

export interface FeaturedProduct {
  platform: PlatformId;
  product_id: string;
  title: string;
  image_url: string;
  product_url: string;
  category: string | null;
  brand_model: string | null;
  price: string | null;
  currency: CurrencyCode | null;
  query?: string | null; // well-known products: the card runs this name search; price is its lowest true total
}

export interface Deal {
  title: string;
  image_url: string | null;
  source_platform: PlatformId;
  source_total_myr: string;
  best_platform: PlatformId;
  best_title: string;
  best_url: string;
  best_total_myr: string;
  saving_myr: string;
  saving_percent: number;
  found_at: string;
}
