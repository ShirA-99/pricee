/** Money helpers working in integer sen, so client-side voucher maths matches the backend to RM0.01. */

export function toSen(value: string | number): number {
  const n = typeof value === 'number' ? value : Number.parseFloat(value);
  return Number.isFinite(n) ? Math.round(n * 100) : 0;
}

export function formatRM(sen: number): string {
  const sign = sen < 0 ? '−' : '';
  const abs = Math.abs(sen);
  const ringgit = Math.floor(abs / 100).toLocaleString('en-MY');
  return `${sign}RM${ringgit}.${String(abs % 100).padStart(2, '0')}`;
}

export function formatAmount(value: string | number, currency: string): string {
  const n = typeof value === 'number' ? value : Number.parseFloat(value);
  return `${currency} ${n.toFixed(2)}`;
}

/** Round half up to whole sen, like the backend's ROUND_HALF_UP. */
export function percentOfSen(sen: number, rate: string): number {
  const basisPoints = Math.round(Number.parseFloat(rate) * 10000);
  return Math.floor((sen * basisPoints + 5000) / 10000);
}
