import type { PlatformId } from '@/api/types';

export interface PlatformInfo {
  id: PlatformId;
  name: string;
  logo: number; // require()'d asset
  /** Wide wordmark logos are shown alone; square icons get the name beside them. */
  wordmark: boolean;
  /** Android apps that open this platform's product links, tried in order. Verify on a device. */
  androidPackages: string[];
}

export const PLATFORMS: Record<PlatformId, PlatformInfo> = {
  shopee: {
    id: 'shopee',
    name: 'Shopee',
    logo: require('@/assets/platforms/shopee.png'),
    wordmark: true,
    androidPackages: ['com.shopee.my'],
  },
  lazada: {
    id: 'lazada',
    name: 'Lazada',
    logo: require('@/assets/platforms/lazada.png'),
    wordmark: true,
    androidPackages: ['com.lazada.android'],
  },
  taobao: {
    id: 'taobao',
    name: 'Taobao',
    logo: require('@/assets/platforms/taobao.png'),
    wordmark: true,
    androidPackages: ['com.taobao.taobao'],
  },
  aliexpress: {
    id: 'aliexpress',
    name: 'AliExpress',
    logo: require('@/assets/platforms/aliexpress.png'),
    wordmark: true,
    androidPackages: ['com.alibaba.aliexpresshd'],
  },
  tiktok: {
    id: 'tiktok',
    name: 'TikTok Shop',
    logo: require('@/assets/platforms/tiktok.png'),
    wordmark: false,
    // TikTok's Asia build is the one installed in Malaysia; the global build is the fallback.
    androidPackages: ['com.ss.android.ugc.trill', 'com.zhiliaoapp.musically'],
  },
};

export const PLATFORM_ORDER: PlatformId[] = ['shopee', 'lazada', 'tiktok', 'taobao', 'aliexpress'];
