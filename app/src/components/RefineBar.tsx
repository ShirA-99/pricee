import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Modal, Pressable, StyleSheet, Switch, Text, TextInput, View } from 'react-native';

import { formatRM } from '@/lib/money';
import { PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import {
  activeChips, EMPTY_FILTERS, flagLabel, removeChip, SORTS, WITHIN, type ActiveChip, type Filters, type SortOrder,
} from '@/lib/refine';
import { radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

import { FilterSheet } from './FilterSheet';

/** The words on an active filter's chip. */
export function chipLabel(chip: ActiveChip): string {
  switch (chip.kind) {
    case 'platform': return PLATFORMS[chip.platform].name;
    case 'min': return t('From {amount}', { amount: formatRM(chip.sen) });
    case 'max': return t('Up to {amount}', { amount: formatRM(chip.sen) });
    case 'within': return t(WITHIN.find((w) => w.days === chip.days)!.label);
    case 'flag': return t(flagLabel(chip.flag));
    case 'text': return `“${chip.text}”`;
    case 'one': return t('One per marketplace');
  }
}

/** Search in results, the Filters panel, the sort menu, one-per-marketplace, and the active filters as chips. */
export function RefineBar({ results, filters, onChange, sort, onSort, strongFirst, onStrongFirst, onCompareTop }: {
  results: ResultView[]; // the match tier's results, before these filters
  filters: Filters;
  onChange: (filters: Filters) => void;
  sort: SortOrder;
  onSort: (sort: SortOrder) => void;
  strongFirst: boolean;
  onStrongFirst: (on: boolean) => void;
  onCompareTop?: () => void; // one per marketplace: open the first three side by side
}) {
  const c = useColors();
  const [sheet, setSheet] = useState(false);
  const [sorting, setSorting] = useState(false);
  const chips = activeChips(filters);
  const panelCount = chips.filter((chip) => chip.kind !== 'text' && chip.kind !== 'one').length;
  const sortLabel = t(SORTS.find((s) => s.id === sort)!.label);

  return (
    <View style={styles.wrap}>
      <View style={[styles.search, { borderColor: c.border, backgroundColor: c.surface }]}>
        <Ionicons name="search" size={16} color={c.textMuted} aria-hidden />
        <TextInput value={filters.text} onChangeText={(text) => onChange({ ...filters, text })}
          placeholder={t('Search in results, e.g. 100ml, black')} placeholderTextColor={c.textMuted}
          accessibilityLabel={t('Search in results')} returnKeyType="search" autoCorrect={false}
          style={[styles.searchInput, { color: c.text }]} />
        {filters.text.length > 0 && (
          <Pressable onPress={() => onChange({ ...filters, text: '' })} accessibilityRole="button" hitSlop={8}
            accessibilityLabel={t('Clear search')}>
            <Ionicons name="close-circle" size={18} color={c.textMuted} />
          </Pressable>
        )}
      </View>

      <View style={styles.row}>
        <ToolButton icon="options-outline" label={t('Filters')} badge={panelCount || undefined} active={panelCount > 0}
          onPress={() => setSheet(true)} />
        <ToolButton icon="swap-vertical" label={sortLabel} trailing="chevron-down" active={sort !== 'total' || !strongFirst}
          accessibilityLabel={`${t('Sort by')}: ${sortLabel}`} onPress={() => setSorting(true)} />
        <ToolButton icon="storefront-outline" label={t('One per marketplace')} active={filters.onePerMarketplace}
          checkbox onPress={() => onChange({ ...filters, onePerMarketplace: !filters.onePerMarketplace })} />
        {onCompareTop && (
          <ToolButton icon="git-compare-outline" label={t('Compare top 3')} onPress={onCompareTop} />
        )}
      </View>

      {chips.length > 0 && (
        <View style={styles.row}>
          {chips.map((chip) => (
            <Pressable key={chip.key} onPress={() => onChange(removeChip(filters, chip))} accessibilityRole="button"
              accessibilityLabel={t('Remove filter: {filter}', { filter: chipLabel(chip) })}
              style={[styles.activeChip, { backgroundColor: c.primarySoft, borderColor: c.primary }]}>
              <Text style={[styles.activeText, { color: c.primary }]} numberOfLines={1}>{chipLabel(chip)}</Text>
              <Ionicons name="close" size={14} color={c.primary} aria-hidden />
            </Pressable>
          ))}
          <Pressable onPress={() => onChange({ ...EMPTY_FILTERS })} accessibilityRole="button" hitSlop={6}>
            <Text style={[styles.clear, { color: c.primary }]}>{t('Clear all')}</Text>
          </Pressable>
        </View>
      )}

      <FilterSheet visible={sheet} onClose={() => setSheet(false)} results={results} filters={filters}
        onChange={onChange} sort={sort} onSort={onSort} />
      <SortMenu visible={sorting} onClose={() => setSorting(false)} sort={sort}
        onSort={(s) => { onSort(s); setSorting(false); }} strongFirst={strongFirst} onStrongFirst={onStrongFirst} />
    </View>
  );
}

function ToolButton({ icon, label, onPress, active = false, badge, trailing, checkbox = false, accessibilityLabel }: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  onPress: () => void;
  active?: boolean;
  badge?: number;
  trailing?: keyof typeof Ionicons.glyphMap;
  checkbox?: boolean;
  accessibilityLabel?: string;
}) {
  const c = useColors();
  return (
    <Pressable onPress={onPress} accessibilityRole={checkbox ? 'checkbox' : 'button'}
      accessibilityState={checkbox ? { checked: active } : undefined}
      accessibilityLabel={accessibilityLabel ?? (badge ? `${label}, ${badge}` : label)}
      style={({ pressed }) => [styles.tool, {
        borderColor: active ? c.primary : c.border,
        backgroundColor: active ? c.primarySoft : pressed ? c.surfaceMuted : c.surface }]}>
      <Ionicons name={checkbox ? (active ? 'checkbox' : 'square-outline') : icon} size={15}
        color={active ? c.primary : c.textMuted} aria-hidden />
      <Text style={[styles.toolText, { color: active ? c.primary : c.text }]} numberOfLines={1}>{label}</Text>
      {badge !== undefined && (
        <View style={[styles.badge, { backgroundColor: c.primary }]}>
          <Text style={[styles.badgeText, { color: c.onPrimary }]}>{badge}</Text>
        </View>
      )}
      {trailing && <Ionicons name={trailing} size={14} color={c.textMuted} aria-hidden />}
    </Pressable>
  );
}

function SortMenu({ visible, onClose, sort, onSort, strongFirst, onStrongFirst }: {
  visible: boolean;
  onClose: () => void;
  sort: SortOrder;
  onSort: (sort: SortOrder) => void;
  strongFirst: boolean;
  onStrongFirst: (on: boolean) => void;
}) {
  const c = useColors();
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessibilityLabel={t('Close')} />
        <View style={[styles.menu, { backgroundColor: c.surface }]} accessibilityViewIsModal>
          <Text role="heading" style={[styles.menuTitle, { color: c.text }]}>{t('Sort by')}</Text>
          <View accessibilityRole="radiogroup">
            {SORTS.map((s) => {
              const on = s.id === sort;
              return (
                <Pressable key={s.id} onPress={() => onSort(s.id)} accessibilityRole="radio"
                  accessibilityState={{ checked: on }}
                  style={({ pressed }) => [styles.menuItem, (on || pressed) && { backgroundColor: c.primarySoft }]}>
                  <Ionicons name={on ? 'radio-button-on' : 'radio-button-off'} size={18}
                    color={on ? c.primary : c.textMuted} aria-hidden />
                  <View style={styles.flex}>
                    <Text style={[styles.menuText, { color: on ? c.primary : c.text }]}>{t(s.label)}</Text>
                    {s.id === 'value' && (
                      <Text style={[styles.menuHint, { color: c.textMuted }]}>
                        {t('Weighs the true total with match, rating and delivery time')}
                      </Text>
                    )}
                  </View>
                </Pressable>
              );
            })}
          </View>
          <View style={[styles.switchRow, { borderColor: c.border }]}>
            <View style={styles.flex}>
              <Text style={[styles.menuText, { color: c.text }]}>{t('Strong matches first')}</Text>
              <Text style={[styles.menuHint, { color: c.textMuted }]}>
                {t('Keeps possible and low matches below the strong ones in every order')}
              </Text>
            </View>
            <Switch value={strongFirst} onValueChange={onStrongFirst} accessibilityLabel={t('Strong matches first')}
              trackColor={{ true: c.primary, false: c.border }} />
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  flex: { flex: 1, minWidth: 0 },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.xs },
  search: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: space.md, minHeight: 40 },
  searchInput: { flex: 1, minWidth: 0, fontSize: 14, paddingVertical: 8 },
  tool: { flexDirection: 'row', alignItems: 'center', gap: 5, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: 10, paddingVertical: 5, minHeight: 34, maxWidth: '100%' },
  toolText: { fontSize: 12, fontWeight: '700', flexShrink: 1 },
  badge: { minWidth: 18, height: 18, borderRadius: 9, paddingHorizontal: 5, alignItems: 'center', justifyContent: 'center' },
  badgeText: { fontSize: 11, fontWeight: '800' },
  activeChip: { flexDirection: 'row', alignItems: 'center', gap: 4, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: 10, paddingVertical: 4, minHeight: 30, maxWidth: '100%' },
  activeText: { fontSize: 12, fontWeight: '700', flexShrink: 1 },
  clear: { fontSize: 12, fontWeight: '700', textDecorationLine: 'underline', paddingHorizontal: 4 },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center',
    padding: space.lg },
  menu: { width: '100%', maxWidth: 380, borderRadius: radius.xl, padding: space.md, gap: space.xs },
  menuTitle: { fontSize: 17, fontWeight: '800', paddingHorizontal: space.sm, paddingVertical: space.xs },
  menuItem: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingHorizontal: space.sm,
    paddingVertical: 9, borderRadius: radius.md },
  menuText: { fontSize: 14, fontWeight: '700' },
  menuHint: { fontSize: 12, lineHeight: 16 },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: space.md, borderTopWidth: 1, marginTop: space.xs,
    paddingTop: space.md, paddingHorizontal: space.sm },
});
