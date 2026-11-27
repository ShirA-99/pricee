import { Ionicons } from '@expo/vector-icons';
import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Grid } from '@/components/Grid';
import { StepCard } from '@/components/home/Cards';
import { Accordion, FadeInUp } from '@/components/motion';
import { PlatformLogo } from '@/components/PlatformLogo';
import { Page } from '@/components/shell/Page';
import { Card, SectionTitle, Tag, type IconName } from '@/components/ui';
import { FAQ } from '@/lib/faq';
import { PLATFORM_ORDER, type PlatformInfo } from '@/lib/platforms';
import { useHealth } from '@/lib/useHealth';
import { fillHeight, radius, space, useColors } from '@/theme';
import { t } from '@/i18n';

const SOURCES: Record<PlatformInfo['id'], string> = {
  shopee: 'Links and search. Read live from Shopee\'s own product and search data, through Pricee\'s signed-in browser.',
  lazada: 'Links and search. Read live from Lazada\'s catalogue and product pages.',
  taobao: 'Search. Prices in yuan, converted live; shipping via a forwarder is estimated.',
  aliexpress: 'Search. Malaysia prices in ringgit; "Free shipping" listings counted as RM0.',
  tiktok: 'Links and search. Read live from the TikTok Shop Malaysia storefront (shop.tiktok.com), through Pricee\'s '
    + 'signed-in browser.',
};

const WORKED: [string, string, boolean?][] = [
  ['Item price (MYR)', 'RM368.12'],
  ['Discount', '−RM19.56'],
  ['After discount', 'RM348.56'],
  ['SST (8%)', 'RM27.88'],
  ['Shipping to Malaysia', 'RM45.00'],
  ['True total', 'RM421.44', true],
];

export default function AboutScreen() {
  const c = useColors();
  const { health } = useHealth();
  return (
    <Page>
      <FadeInUp>
        <View style={[styles.band, { backgroundColor: c.forest }]}>
          <Tag tone="success" icon="sparkles" label={t('HOW IT WORKS')} />
          <Text role="heading" style={styles.bandTitle}>{t('What you see is what you pay.')}</Text>
          <Text style={styles.bandText}>
            {t('Pricee finds the same product on Shopee, Lazada, TikTok Shop, Taobao and AliExpress and ranks it by the true total in ringgit: not just the price tag.')}
          </Text>
        </View>
      </FadeInUp>

      <Grid minItemWidth={220} maxColumns={4}>
        <StepCard step={1} icon="link" title={t('Start with a link or photo')}
          text={t('A product name, a Shopee, Lazada or TikTok Shop link, or a photo. Photos are identified for you.')} />
        <StepCard step={2} icon="globe-outline" title={t('Search five marketplaces')}
          text={t('Live prices from every platform at once; results appear as each one answers.')} />
        <StepCard step={3} icon="sparkles" title={t('Match the same product')}
          text={t('AI compares photos, titles, specifications and model codes.')} />
        <StepCard step={4} icon="wallet" title={t('Rank by true total')}
          text={t('Item, discounts, vouchers, shipping, SST and currency, all in ringgit.')} />
      </Grid>

      <Section icon="calculator-outline" title={t('The true total')}>
        <Text style={[styles.body, { color: c.textMuted }]}>
          {t('True total = item price − public discount − shop voucher + SST (8%) + shipping. Foreign prices are converted to ringgit at a live exchange rate, shown with the time it was updated. Shipping shown by the seller is used as is; otherwise it is estimated from courier and forwarder rate tables and marked "estimated".')}
        </Text>
        <View style={[styles.worked, { borderColor: c.border }]}>
          <Text style={[styles.workedTitle, { color: c.text }]}>{t('Example: a Taobao listing')}</Text>
          {WORKED.map(([label, value, total]) => (
            <View key={label} style={[styles.workedRow, total && { borderTopWidth: 1, borderColor: c.border, paddingTop: space.sm }]}>
              <Text style={[styles.workedLabel, { color: total ? c.text : c.textMuted }, total && styles.bold]}>{t(label)}</Text>
              <Text style={[styles.workedValue, { color: total ? c.success : c.text }, total && styles.bold]}>{value}</Text>
            </View>
          ))}
        </View>
      </Section>

      <Section icon="git-compare-outline" title={t('Match strength')}>
        <Grid minItemWidth={220} maxColumns={3}>
          <Tier tone="success" label={t('Strong match')} text={t('Same product, or the same model code (e.g. A1688). Only strong matches can be the Best deal.')} />
          <Tier tone="warning" label={t('Possible match')} text={t('Looks similar. Shown so you can check it is the same model before buying.')} />
          <Tier tone="neutral" label={t('Low match')} text={t('Probably a different product, such as a different size or model; ranked last.')} />
        </Grid>
        <Text style={[styles.body, { color: c.textMuted }]}>
          {t('Accuracy, measured on 173 product pairs labelled by hand and cross-validated: precision 0.73, recall 0.75, F1 0.74. Different sizes or model codes (10,000 vs 20,000 mAh, A1688 vs A1685) are never treated as the same product.')}
        </Text>
      </Section>

      <Section icon="storefront-outline" title={t('Where prices come from')}>
        {PLATFORM_ORDER.map((p) => {
          const s = health?.platforms?.[p];
          return (
            <View key={p} style={[styles.sourceRow, { borderColor: c.border }]}>
              <View style={styles.sourceLogo}><PlatformLogo platform={p} size={18} /></View>
              <Text style={[styles.sourceText, { color: c.textMuted }]}>{t(SOURCES[p])}</Text>
              {s && <Tag tone={s.connected ? 'success' : 'neutral'} label={s.connected ? t('Connected') : t('Not connected')} />}
            </View>
          );
        })}
        <Text style={[styles.body, { color: c.textMuted }]}>
          {t('Each platform\'s results are reused for up to an hour so repeat searches are fast; "Refresh prices" fetches them again.')}
        </Text>
      </Section>

      <Section icon="camera-outline" title={t('Photo search and privacy')}>
        <Text style={[styles.body, { color: c.textMuted }]}>
          {health?.photo_identifier === 'google'
            ? t('Your photo is identified with Google Cloud Vision (the technology behind Google Lens).')
            : t('Your photo is identified with Pricee\'s image index and the CLIP model.')}
          {' '}{t('Every listing found is then compared with your photo by CLIP. The photo is used for that one search only: it is not stored by Pricee, and no account is needed. Recent searches stay on your device.')}
        </Text>
      </Section>

      <Section icon="alert-circle-outline" title={t('Limitations')}>
        {[
          'Marketplaces sometimes ask for a verification check; that platform is then skipped and the others still compared.',
          'Vouchers in your own account are not visible to Pricee; add them under "My vouchers".',
          'Prices and delivery fees change often. Always check the seller\'s page before you buy.',
        ].map((text) => (
          <View key={text} style={styles.bullet}>
            <Ionicons name="ellipse" size={6} color={c.primary} style={styles.bulletDot} aria-hidden />
            <Text style={[styles.body, styles.flex, { color: c.textMuted }]}>{t(text)}</Text>
          </View>
        ))}
      </Section>

      <View style={styles.faq}>
        <SectionTitle>{t('Frequently asked questions')}</SectionTitle>
        {FAQ.map((item) => (
          <Accordion key={item.q} title={t(item.q)}>
            <Text style={[styles.body, { color: c.textMuted }]}>{t(item.a)}</Text>
          </Accordion>
        ))}
      </View>
    </Page>
  );
}

function Section({ icon, title, children }: { icon: IconName; title: string; children: ReactNode }) {
  const c = useColors();
  return (
    <FadeInUp>
      <Card style={styles.section}>
        <View style={styles.sectionHead}>
          <View style={[styles.sectionIcon, { backgroundColor: c.primarySoft }]}>
            <Ionicons name={icon} size={20} color={c.primary} />
          </View>
          <Text role="heading" style={[styles.sectionTitle, { color: c.text }]}>{title}</Text>
        </View>
        {children}
      </Card>
    </FadeInUp>
  );
}

function Tier({ tone, label, text }: { tone: 'success' | 'warning' | 'neutral'; label: string; text: string }) {
  const c = useColors();
  return (
    <View style={[styles.tier, { borderColor: c.border }]}>
      <Tag tone={tone} label={label} />
      <Text style={[styles.tierText, { color: c.textMuted }]}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  bold: { fontWeight: '800' },
  band: { borderRadius: radius.xl, padding: space.xxl, gap: space.md },
  bandTitle: { color: '#FFFFFF', fontSize: 32, lineHeight: 38, fontWeight: '900', letterSpacing: -0.6 },
  bandText: { color: 'rgba(255,255,255,0.85)', fontSize: 16, lineHeight: 24, maxWidth: 640 },
  section: { gap: space.md },
  sectionHead: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  sectionIcon: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  sectionTitle: { fontSize: 20, fontWeight: '800' },
  body: { fontSize: 14, lineHeight: 22 },
  worked: { borderWidth: 1, borderRadius: radius.md, padding: space.lg, gap: space.sm, maxWidth: 420 },
  workedTitle: { fontSize: 14, fontWeight: '800', marginBottom: space.xs },
  workedRow: { flexDirection: 'row', justifyContent: 'space-between' },
  workedLabel: { fontSize: 14 },
  workedValue: { fontSize: 14, fontVariant: ['tabular-nums'] },
  tier: { borderWidth: 1, borderRadius: radius.md, padding: space.md, gap: space.sm, ...fillHeight },
  tierText: { fontSize: 13, lineHeight: 19 },
  sourceRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.md, paddingVertical: space.sm,
    borderBottomWidth: 1 },
  sourceLogo: { width: 90 },
  sourceText: { flex: 1, minWidth: 200, fontSize: 14, lineHeight: 20 },
  bullet: { flexDirection: 'row', gap: space.sm, alignItems: 'flex-start' },
  bulletDot: { marginTop: 8 },
  faq: { gap: space.md, maxWidth: 860, width: '100%', alignSelf: 'center' },
});
