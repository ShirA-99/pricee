// Android 11+ hides other apps unless the manifest declares them in <queries>. Pricee opens product
// links straight in the marketplace apps (src/lib/openListing.ts), so it declares those packages.
// Keep the list in step with androidPackages in src/lib/platforms.ts.
const { withAndroidManifest } = require('expo/config-plugins');

module.exports = function withMarketplaceQueries(config, { packages = [] } = {}) {
  return withAndroidManifest(config, (cfg) => {
    const manifest = cfg.modResults.manifest;
    const queries = manifest.queries?.[0] ?? {};
    const declared = new Set((queries.package ?? []).map((p) => p.$['android:name']));
    queries.package = [
      ...(queries.package ?? []),
      ...packages.filter((name) => !declared.has(name)).map((name) => ({ $: { 'android:name': name } })),
    ];
    manifest.queries = [queries, ...(manifest.queries ?? []).slice(1)];
    return cfg;
  });
};
