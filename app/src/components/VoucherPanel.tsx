import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import type { PlatformId } from '@/api/types';
import { toSen } from '@/lib/money';
import { PLATFORMS } from '@/lib/platforms';
import type { MyVouchers } from '@/lib/ranking';
import { radius, space, useColors } from '@/theme';

import { PlatformLogo } from './PlatformLogo';
import { Card } from './ui';
import { t } from '@/i18n';

/** Optional vouchers only the shopper can see (account vouchers, coins, bank promos), kept on-device. */
export function VoucherPanel({ platforms, vouchers, onChange }: {
  platforms: PlatformId[];
  vouchers: MyVouchers;
  onChange: (platform: PlatformId, sen: number) => void;
}) {
  const c = useColors();
  const active = Object.keys(vouchers).length;
  const [open, setOpen] = useState(active > 0);

  return (
    <Card>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={styles.header}>
        <View style={styles.titleRow}>
          <Ionicons name="ticket-outline" size={18} color={c.primary} aria-hidden />
          <Text role="heading" style={[styles.title, { color: c.text }]}>
            {t('My vouchers')}{active ? ` (${active})` : ''}
          </Text>
        </View>
        <View style={styles.titleRow}>
          <Text style={{ color: c.primary, fontWeight: '700' }}>{open ? t('Hide') : t('Add')}</Text>
          <Ionicons name={open ? 'chevron-up' : 'chevron-down'} size={16} color={c.primary} aria-hidden />
        </View>
      </Pressable>
      {open && (
        <View style={styles.body}>
          <Text style={[styles.help, { color: c.textMuted }]}>
            Have a voucher in your own account? Enter the amount in RM and the ranking updates. Saved on this device
            only.
          </Text>
          {platforms.map((platform) => (
            <VoucherInput
              key={platform}
              platform={platform}
              sen={vouchers[platform] ?? 0}
              onChange={(sen) => onChange(platform, sen)}
            />
          ))}
        </View>
      )}
    </Card>
  );
}

function VoucherInput({ platform, sen, onChange }: { platform: PlatformId; sen: number; onChange: (sen: number) => void }) {
  const c = useColors();
  const [text, setText] = useState(sen ? (sen / 100).toFixed(2) : '');
  return (
    <View style={styles.inputRow}>
      <PlatformLogo platform={platform} size={18} />
      <View style={[styles.inputBox, { borderColor: c.border, backgroundColor: c.surfaceMuted }]}>
        <Text style={{ color: c.textMuted }}>{t('RM')}</Text>
        <TextInput
          value={text}
          onChangeText={(value) => {
            const cleaned = value.replace(/[^0-9.]/g, '');
            setText(cleaned);
            onChange(Math.max(0, toSen(cleaned || '0')));
          }}
          inputMode="decimal"
          keyboardType="decimal-pad"
          placeholder="0.00"
          placeholderTextColor={c.textMuted}
          accessibilityLabel={`Your voucher amount for ${PLATFORMS[platform].name}`}
          style={[styles.input, { color: c.text }]}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  title: { fontSize: 16, fontWeight: '700' },
  body: { gap: space.md },
  help: { fontSize: 13, lineHeight: 18 },
  inputRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.md },
  inputBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingHorizontal: space.sm,
    width: 120,
    minHeight: 40,
  },
  input: { flex: 1, minWidth: 0, width: '100%', fontSize: 15, paddingVertical: space.xs },
});
