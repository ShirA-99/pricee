import { Children, useState, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { space } from '@/theme';

/**
 * Responsive grid: picks a column count from its own width (minimum item width), so it behaves the same inside
 * the wide two-column results layout and on a 360 px phone.
 */
export function Grid({ children, minItemWidth = 180, maxColumns = 6, gap = space.md }: {
  children: ReactNode;
  minItemWidth?: number;
  maxColumns?: number;
  gap?: number;
}) {
  const [width, setWidth] = useState(0);
  const columns = Math.max(1, Math.min(maxColumns, Math.floor((width + gap) / (minItemWidth + gap)) || 1));
  const itemWidth = width ? (width - gap * (columns - 1)) / columns : undefined;
  return (
    <View style={[styles.grid, { gap }]} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
      {Children.map(children, (child) => (child ? <View style={{ width: itemWidth }}>{child}</View> : null))}
    </View>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap' },
});
