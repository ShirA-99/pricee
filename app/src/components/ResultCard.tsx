import { Pressable, StyleSheet, Text, View } from 'react-native';

import { formatRM } from '@/lib/money';
import { openListing } from '@/lib/openListing';
import { PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import { space, useColors } from '@/theme';

import { CostBreakdown } from './CostBreakdown';
import { MatchBadge } from './MatchBadge';
import { PlatformLogo } from './PlatformLogo';
import { rankLabel } from './ResultsTable';
import { Button, Card } from './ui';

/** Narrow-screen result: summary card that expands into its cost breakdown. */
export function ResultCard({ view, expanded, onToggle }: {
  view: ResultView;
  expanded: boolean;
  onToggle: () => void;
}) {
  const c = useColors();
  const name = PLATFORMS[view.listing.platform].name;
  return (
    <Card style={[view.isBestDeal && { borderColor: c.success }, view.match.low_confidence && styles.dimmed]}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded }}
        accessibilityLabel={`Rank ${view.rank}, ${name}, true total ${formatRM(view.cost.totalSen)}`}
        accessibilityHint={expanded ? 'Hides the cost breakdown' : 'Shows the cost breakdown'}
        onPress={onToggle}
        style={styles.summary}>
        <Text style={[styles.rank, { color: c.text }]}>{rankLabel(view.rank)}</Text>
        <View style={styles.middle}>
          <PlatformLogo platform={view.listing.platform} size={18} />
          <Text style={[styles.title, { color: c.textMuted }]} numberOfLines={2}>
            {view.listing.title}
          </Text>
          <MatchBadge match={view.match} isSource={view.isSource} />
        </View>
        <View style={styles.right}>
          <Text style={[styles.total, { color: view.isBestDeal ? c.success : c.text }]}>{formatRM(view.cost.totalSen)}</Text>
          <Text style={[styles.small, { color: c.textMuted }]}>true total</Text>
          <Text style={[styles.small, { color: c.primary }]}>{expanded ? 'Hide ▲' : 'Details ▼'}</Text>
        </View>
      </Pressable>
      {expanded && (
        <View style={styles.details}>
          <CostBreakdown view={view} showTitle={false} />
          <Button
            variant={view.isBestDeal ? 'success' : 'outline'}
            label={`Buy on ${name}`}
            icon="open-outline"
            onPress={() => openListing(view.listing.platform, view.listing.product_url)}
          />
        </View>
      )}
    </Card>
  );
}

const styles = StyleSheet.create({
  summary: { flexDirection: 'row', gap: space.md, alignItems: 'flex-start' },
  rank: { fontSize: 22, width: 32, textAlign: 'center' },
  middle: { flex: 1, gap: space.xs },
  title: { fontSize: 13 },
  right: { alignItems: 'flex-end', gap: 2 },
  total: { fontSize: 18, fontWeight: '800', fontVariant: ['tabular-nums'] },
  small: { fontSize: 12 },
  details: { gap: space.md, paddingTop: space.sm },
  dimmed: { opacity: 0.8 },
});
