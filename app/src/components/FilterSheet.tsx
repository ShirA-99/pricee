import { Ionicons } from '@expo/vector-icons';
import { useRef, type ReactNode } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View } from 'react-native';

import type { PlatformId } from '@/api/types';
import { formatRM } from '@/lib/money';
import { PLATFORM_ORDER, PLATFORMS } from '@/lib/platforms';
import type { ResultView } from '@/lib/ranking';
import {
  applyFilters, applyPreset, countFlag, countPlatform, countWithin, EMPTY_FILTERS, FLAGS, offersFlag, offersWithin,
  presetActive, PRESETS, setWithin, toggleFlag, togglePlatform, WITHIN, type FlagGroup, type Filters, type SortOrder,
} from '@/lib/refine';
import { radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

import { PlatformLogo } from './PlatformLogo';
import { Button } from './ui';

const GROUPS: { id: FlagGroup; title: string }[] = [
  { id: 'trust', title: 'Trust' },
  { id: 'deals', title: 'Deals' },
  { id: 'safety', title: 'Safety' },
];

/** "12.50" → 1250 sen; blank or not a number → no bound. */
function parseRM(text: string): number | null {
  const value = Number(text.replace(',', '.').replace(/[^\d.]/g, ''));
  return text.trim() && Number.isFinite(value) && value >= 0 ? Math.round(value * 100) : null;
}

const rmText = (sen: number | null) => (sen === null ? '' : (sen / 100).toFixed(sen % 100 ? 2 : 0));

/** All the filters, grouped, applied live; the footer shows how many results they leave. */
export function FilterSheet({ visible, onClose, results, filters, onChange, sort, onSort }: {
  visible: boolean;
  onClose: () => void;
  results: ResultView[]; // the match tier's results, before these filters
  filters: Filters;
  onChange: (filters: Filters) => void;
  sort: SortOrder;
  onSort: (sort: SortOrder) => void;
}) {
  const c = useColors();
  const { width } = useWindowDimensions();
  const centred = width >= 640;
  const count = applyFilters(results, filters).length;
  const platforms = PLATFORM_ORDER.filter((p) => results.some((r) => r.listing.platform === p));
  const totals = results.map((r) => r.cost.totalSen);
  const within = WITHIN.filter((w) => offersWithin(results, w.days));
  const flagsIn = (group: FlagGroup) => FLAGS.filter((f) => f.group === group && offersFlag(results, f.id));
  const delivery = flagsIn('delivery');

  const flagChip = (id: (typeof FLAGS)[number]['id'], label: string) => {
    const on = filters.flags.includes(id);
    return (
      <OptionChip key={id} label={t(label)} on={on} count={countFlag(results, filters, id)}
        onPress={() => onChange(toggleFlag(filters, id))} />
    );
  };

  return (
    <Modal visible={visible} transparent animationType={centred ? 'fade' : 'slide'} onRequestClose={onClose}>
      <View style={[styles.backdrop, centred ? styles.backdropCentred : styles.backdropBottom]}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessibilityLabel={t('Close')} />
        <View style={[styles.sheet, centred ? styles.sheetCentred : styles.sheetBottom, { backgroundColor: c.surface }]}
          accessibilityViewIsModal>
          <View style={[styles.head, { borderColor: c.border }]}>
            <Text role="heading" style={[styles.title, { color: c.text }]}>{t('Filters')}</Text>
            <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel={t('Close')} hitSlop={10}>
              <Ionicons name="close" size={24} color={c.text} />
            </Pressable>
          </View>

          <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
            <Section title={t('Quick picks')}>
              {PRESETS.map((p) => {
                const next = applyPreset(filters, p.id);
                const n = applyFilters(results, next).length;
                const on = presetActive(filters, sort, p.id);
                return (
                  <OptionChip key={p.id} label={t(p.label)} icon={p.icon} on={on} count={n} radio
                    onPress={() => {
                      onChange(next);
                      if (p.sort) onSort(p.sort);
                    }} />
                );
              })}
            </Section>

            {platforms.length > 1 && (
              <Section title={t('Marketplace')}>
                {platforms.map((p: PlatformId) => (
                  <OptionChip key={p} on={filters.platforms.includes(p)} count={countPlatform(results, filters, p)}
                    label={PLATFORMS[p].name} onPress={() => onChange(togglePlatform(filters, p))}>
                    <PlatformLogo platform={p} size={14} />
                  </OptionChip>
                ))}
              </Section>
            )}

            {totals.length > 1 && (
              <Section title={t('True total (RM)')}
                hint={t('In these results: {low} – {high}', { low: formatRM(Math.min(...totals)), high: formatRM(Math.max(...totals)) })}>
                {/* Uncontrolled and applied when you leave the box, so typing isn't interrupted; the key resets it on Clear all. */}
                <PriceInput key={`min${filters.minSen}`} label={t('Min')} placeholder={rmText(Math.min(...totals))}
                  value={filters.minSen} onCommit={(minSen) => onChange({ ...filters, minSen })} />
                <Text style={{ color: c.textMuted }}>–</Text>
                <PriceInput key={`max${filters.maxSen}`} label={t('Max')} placeholder={rmText(Math.max(...totals))}
                  value={filters.maxSen} onCommit={(maxSen) => onChange({ ...filters, maxSen })} />
              </Section>
            )}

            {(within.length > 0 || delivery.length > 0) && (
              <Section title={t('Delivery')}>
                {within.map((w) => (
                  <OptionChip key={w.days} label={t(w.label)} on={filters.within === w.days} radio
                    count={countWithin(results, filters, w.days)} onPress={() => onChange(setWithin(filters, w.days))} />
                ))}
                {delivery.map((f) => flagChip(f.id, f.label))}
              </Section>
            )}

            {GROUPS.map((g) => {
              const flags = flagsIn(g.id);
              return flags.length > 0 && (
                <Section key={g.id} title={t(g.title)}>{flags.map((f) => flagChip(f.id, f.label))}</Section>
              );
            })}
          </ScrollView>

          <View style={[styles.foot, { borderColor: c.border }]}>
            <Button variant="ghost" size="sm" label={t('Clear all')} onPress={() => onChange({ ...EMPTY_FILTERS })} />
            <Button label={count === 1 ? t('Show 1 result') : t('Show {count} results', { count })} onPress={onClose}
              icon="checkmark" />
          </View>
        </View>
      </View>
    </Modal>
  );
}

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  const c = useColors();
  return (
    <View style={styles.section}>
      <Text role="heading" style={[styles.sectionTitle, { color: c.text }]}>{title}</Text>
      {hint && <Text style={[styles.hint, { color: c.textMuted }]}>{hint}</Text>}
      <View style={styles.options}>{children}</View>
    </View>
  );
}

function PriceInput({ label, placeholder, value, onCommit }: {
  label: string;
  placeholder: string;
  value: number | null;
  onCommit: (sen: number | null) => void;
}) {
  const c = useColors();
  const text = useRef(rmText(value));
  const commit = () => {
    const sen = parseRM(text.current);
    if (sen !== value) onCommit(sen);
  };
  return (
    <View style={[styles.price, { borderColor: c.border, backgroundColor: c.surfaceMuted }]}>
      <Text style={[styles.priceLabel, { color: c.textMuted }]}>{label} RM</Text>
      <TextInput defaultValue={rmText(value)} placeholder={placeholder} placeholderTextColor={c.textMuted}
        keyboardType="decimal-pad" inputMode="decimal" accessibilityLabel={`${label} RM`} returnKeyType="done"
        onChangeText={(next) => { text.current = next; }} onSubmitEditing={commit} onBlur={commit}
        style={[styles.priceInput, { color: c.text }]} />
    </View>
  );
}

/** A selectable chip with what it would leave; a chip that would leave nothing is shown but can't be chosen. */
export function OptionChip({ label, on, count, onPress, radio = false, icon, children }: {
  label: string;
  on: boolean;
  count?: number;
  onPress: () => void;
  radio?: boolean;
  icon?: keyof typeof Ionicons.glyphMap;
  children?: ReactNode; // replaces the text label, e.g. a marketplace logo
}) {
  const c = useColors();
  const disabled = !on && count === 0;
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole={radio ? 'radio' : 'checkbox'}
      accessibilityState={{ checked: on, disabled }}
      accessibilityLabel={count === undefined ? label : `${label}, ${count}`}
      style={({ pressed }) => [styles.chip, {
        borderColor: on ? c.primary : c.border,
        backgroundColor: on ? c.primarySoft : pressed ? c.surfaceMuted : c.surface,
        opacity: disabled ? 0.45 : 1 }]}>
      <Ionicons name={icon ?? (on ? 'checkmark-circle' : radio ? 'radio-button-off' : 'ellipse-outline')} size={14}
        color={on ? c.primary : c.textMuted} aria-hidden />
      {children ?? <Text style={[styles.chipText, { color: on ? c.primary : c.text }]}>{label}</Text>}
      {count !== undefined && <Text style={[styles.count, { color: c.textMuted }]}>{count}</Text>}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.45)' },
  backdropCentred: { alignItems: 'center', justifyContent: 'center', padding: space.lg },
  backdropBottom: { justifyContent: 'flex-end' },
  sheet: { overflow: 'hidden' },
  sheetCentred: { width: '100%', maxWidth: 520, maxHeight: '88%', borderRadius: radius.xl },
  sheetBottom: { maxHeight: '88%', borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl },
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: space.lg,
    paddingVertical: space.md, borderBottomWidth: 1 },
  title: { fontSize: 18, fontWeight: '800' },
  body: { padding: space.lg, gap: space.lg },
  section: { gap: space.xs },
  sectionTitle: { fontSize: 14, fontWeight: '800' },
  hint: { fontSize: 12 },
  options: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.xs, marginTop: 2 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 5, borderWidth: 1, borderRadius: radius.pill,
    paddingHorizontal: 10, paddingVertical: 5, minHeight: 34 },
  chipText: { fontSize: 13, fontWeight: '700' },
  count: { fontSize: 11, fontWeight: '600' },
  price: { flexDirection: 'row', alignItems: 'center', gap: 6, borderWidth: 1, borderRadius: radius.md,
    paddingHorizontal: 10, minHeight: 40, flexGrow: 1, flexBasis: 120 },
  priceLabel: { fontSize: 12, fontWeight: '700' },
  priceInput: { flex: 1, minWidth: 0, fontSize: 15, paddingVertical: 8 },
  foot: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: space.sm,
    paddingHorizontal: space.lg, paddingVertical: space.md, borderTopWidth: 1 },
});
