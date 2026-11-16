import { StyleSheet, Text, View } from 'react-native';

import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import { space, useColors } from '@/theme';

import { PlatformLogo } from './PlatformLogo';
import { Button, Card, Tag } from './ui';

export function BestDealCard({ best, source, searching }: {
  best: ResultView | undefined;
  source: ResultView | undefined;
  searching: boolean;
}) {
  const c = useColors();

  if (!best) {
    return (
      <Card style={{ borderColor: c.border }}>
        <Text style={[styles.heading, { color: c.text }]}>🏆 Best deal</Text>
        <Text style={{ color: c.textMuted }}>
          {searching ? 'Looking for the lowest true total…' : 'No confident match was found on the other platforms.'}
        </Text>
      </Card>
    );
  }

  const saving = source && !best.isSource ? source.cost.totalSen - best.cost.totalSen : 0;
  const savingPercent = saving > 0 && source ? ((saving / source.cost.totalSen) * 100).toFixed(1) : null;
  const name = PLATFORMS[best.listing.platform].name;

  return (
    <Card style={{ borderColor: c.success, backgroundColor: c.successSoft }}>
      <Text role="heading" style={[styles.heading, { color: c.success }]}>
        🏆 {searching ? 'Cheapest so far' : 'Best deal'}
      </Text>
      <View style={styles.platformRow}>
        <PlatformLogo platform={best.listing.platform} size={24} />
        {searching && <Tag label="Still searching" />}
      </View>
      <Tag tone="success" label="Lowest true total cost" />
      <Text style={[styles.total, { color: c.success }]} accessibilityLabel={`True total ${formatRM(best.cost.totalSen)}`}>
        {formatRM(best.cost.totalSen)}
      </Text>
      {best.cost.myVoucherSen > 0 && <Text style={{ color: c.textMuted }}>Includes your voucher</Text>}
      {saving > 0 && source?.listing.platform && (
        <Text style={{ color: c.text }}>
          You save <Text style={{ color: c.success, fontWeight: '700' }}>{formatRM(saving)}</Text> ({savingPercent}%)
          vs your {PLATFORMS[source.listing.platform].name} link
        </Text>
      )}
      {best.isSource && !searching && (
        <Text style={{ color: c.text }}>Your link is already the cheapest option found.</Text>
      )}
      <Button
        variant="success"
        label={`Buy on ${name}`}
        icon="↗"
        onPress={() => openListing(best.listing.platform, best.listing.product_url)}
        accessibilityHint={`Opens this product in the ${name} app or website`}
      />
    </Card>
  );
}

const styles = StyleSheet.create({
  heading: { fontSize: 18, fontWeight: '800' },
  platformRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.sm },
  total: { fontSize: 32, fontWeight: '800', fontVariant: ['tabular-nums'] },
});
