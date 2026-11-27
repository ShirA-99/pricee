import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { ResultView } from '@/lib/ranking';
import { REFINEMENTS, SORTS, type Refinement, type SortOrder } from '@/lib/refine';
import { radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

/** Filter chips (only those that would keep at least one result) and the sort order. */
export function RefineBar({ results, active, onToggle, sort, onSort }: {
  results: ResultView[];
  active: Set<Refinement>;
  onToggle: (id: Refinement) => void;
  sort: SortOrder;
  onSort: (sort: SortOrder) => void;
}) {
  const c = useColors();
  const available = REFINEMENTS.filter((f) => active.has(f.id) || results.some(f.test));
  return (
    <View style={styles.wrap}>
      <View style={styles.chips}>
        {available.map((f) => {
          const on = active.has(f.id);
          const count = results.filter(f.test).length;
          return (
            <Pressable key={f.id} onPress={() => onToggle(f.id)} accessibilityRole="checkbox"
              accessibilityState={{ checked: on }} accessibilityLabel={`${t(f.label)}, ${count}`}
              style={({ pressed }) => [styles.chip, {
                borderColor: on ? c.primary : c.border,
                backgroundColor: on ? c.primarySoft : pressed ? c.surfaceMuted : c.surface }]}>
              <Ionicons name={on ? 'checkmark-circle' : 'ellipse-outline'} size={14} color={on ? c.primary : c.textMuted}
                aria-hidden />
              <Text style={[styles.chipText, { color: on ? c.primary : c.text }]}>{t(f.label)}</Text>
              <Text style={[styles.count, { color: c.textMuted }]}>{count}</Text>
            </Pressable>
          );
        })}
      </View>
      <View style={styles.sort} accessibilityRole="radiogroup" accessibilityLabel={t('Sort by')}>
        <Ionicons name="swap-vertical" size={14} color={c.textMuted} aria-hidden />
        {SORTS.map((s) => {
          const on = sort === s.id;
          return (
            <Pressable key={s.id} onPress={() => onSort(s.id)} accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              style={[styles.sortItem, on && { backgroundColor: c.primarySoft }]}>
              <Text style={[styles.sortText, { color: on ? c.primary : c.textMuted }]}>{t(s.label)}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center',
    gap: space.sm },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs, flexShrink: 1 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 5, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: 10, paddingVertical: 5, minHeight: 32 },
  chipText: { fontSize: 12, fontWeight: '700' },
  count: { fontSize: 11, fontWeight: '600' },
  sort: { flexDirection: 'row', alignItems: 'center', gap: 2, flexWrap: 'wrap' },
  sortItem: { paddingHorizontal: 8, paddingVertical: 5, borderRadius: radius.pill, minHeight: 30, justifyContent: 'center' },
  sortText: { fontSize: 12, fontWeight: '700' },
});
