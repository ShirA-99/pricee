import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router';
import { Platform, StyleSheet, useWindowDimensions, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { CheckBanner } from '@/components/CheckBanner';
import { ShareIntentHandler } from '@/components/ShareIntentHandler';
import { BottomNav } from '@/components/shell/BottomNav';
import { DropOverlay } from '@/components/shell/DropOverlay';
import { Header } from '@/components/shell/Header';
import { ThemePreferenceProvider, useColors, useScheme, WIDE_BREAKPOINT } from '@/theme';

/** Storefront shell: header and category nav on top, pages in a stack, bottom nav on phones. */
function Shell() {
  const scheme = useScheme();
  const c = useColors();
  const narrow = useWindowDimensions().width < WIDE_BREAKPOINT;
  return (
    <ThemeProvider value={scheme === 'dark' ? DarkTheme : DefaultTheme}>
      <SafeAreaView edges={['top']} style={[styles.root, { backgroundColor: c.surface }]}>
        <Header />
        <CheckBanner />
        <View style={[styles.body, { backgroundColor: c.background }]}>
          <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: c.background },
            animation: Platform.OS === 'web' ? 'none' : 'slide_from_right' }} />
        </View>
        {narrow && <BottomNav />}
        <DropOverlay />
        <ShareIntentHandler />
      </SafeAreaView>
    </ThemeProvider>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <ThemePreferenceProvider>
        <Shell />
      </ThemePreferenceProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  body: { flex: 1 },
});
