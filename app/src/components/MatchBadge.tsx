import type { MatchScore } from '@/api/types';
import { matchTier } from '@/lib/ranking';

import { Tag } from './ui';
import { t } from '@/i18n';

/** Strong (can be the Best Deal), possible (check it's the same model) or low match, always with a word label. */
export function MatchBadge({ match, isSource }: { match: MatchScore; isSource?: boolean }) {
  if (isSource) return <Tag label={t('Your link')} />;
  const percent = `${Math.round(match.confidence * 100)}%`;
  switch (matchTier(match)) {
    case 'strong':
      return <Tag tone="success" label={`${t('Strong match')} · ${percent}`} />;
    case 'possible':
      return <Tag tone="warning" label={`${t('Possible match')} · ${percent}`} />;
    case 'low':
      return <Tag label={`${t('Low match')} · ${percent}`} />;
  }
}
