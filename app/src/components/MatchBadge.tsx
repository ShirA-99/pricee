import type { MatchScore } from '@/api/types';

import { Tag } from './ui';

export function MatchBadge({ match, isSource }: { match: MatchScore; isSource?: boolean }) {
  if (isSource) return <Tag label="Your link" />;
  const percent = `${Math.round(match.confidence * 100)}%`;
  return match.low_confidence ? (
    <Tag tone="warning" label={`Low match · ${percent}`} />
  ) : (
    <Tag tone="success" label={`${percent} match`} />
  );
}
