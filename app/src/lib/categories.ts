import type { IconName } from '@/components/ui';

/** The four in-scope categories (Doc I §1.3.3), with an icon and a real photo for the storefront tiles. */
export interface Category {
  id: 'electronics' | 'fashion' | 'household' | 'beauty';
  label: string;
  icon: IconName;
  image: number;
  blurb: string;
}

export const CATEGORIES: Category[] = [
  { id: 'electronics', label: 'Electronics', icon: 'headset-outline', image: require('@/assets/hero/headphones.jpg'),
    blurb: 'Power banks, earbuds, chargers' },
  { id: 'fashion', label: 'Fashion', icon: 'shirt-outline', image: require('@/assets/hero/tshirt.jpg'),
    blurb: 'Tees, sneakers, bags' },
  { id: 'household', label: 'Household', icon: 'home-outline', image: require('@/assets/hero/kitchen.jpg'),
    blurb: 'Kitchen, storage, cleaning' },
  { id: 'beauty', label: 'Beauty', icon: 'sparkles-outline', image: require('@/assets/hero/skincare.jpg'),
    blurb: 'Skincare, sunscreen, care' },
];
