import { StyleSheet, Text, View } from 'react-native';

// Placeholder home screen; the link/image search UI is built in week 2.
export default function HomeScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>Pricee</Text>
      <Text style={styles.subtitle}>
        Find the same product across platforms and compare the true total cost in MYR.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 8 },
  title: { fontSize: 32, fontWeight: '700', color: '#5B4BE8' },
  subtitle: { fontSize: 16, textAlign: 'center', color: '#666' },
});
