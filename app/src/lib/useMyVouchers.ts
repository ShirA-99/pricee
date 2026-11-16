import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import type { PlatformId } from '@/api/types';

import type { MyVouchers } from './ranking';

const STORAGE_KEY = 'pricee.myVouchers.v1';

/** The shopper's own voucher amounts per platform, kept only on this device. */
export function useMyVouchers() {
  const [vouchers, setVouchers] = useState<MyVouchers>({});

  useEffect(() => {
    AsyncStorage.getItem(STORAGE_KEY)
      .then((raw) => raw && setVouchers(JSON.parse(raw)))
      .catch(() => {
        // storage unavailable (e.g. private browsing): vouchers just won't persist
      });
  }, []);

  const setVoucher = useCallback((platform: PlatformId, sen: number) => {
    setVouchers((current) => {
      const next = { ...current };
      if (sen > 0) next[platform] = sen;
      else delete next[platform];
      AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);

  return { vouchers, setVoucher };
}
