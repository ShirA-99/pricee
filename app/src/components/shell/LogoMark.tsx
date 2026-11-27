import { useId } from 'react';
import Svg, { Circle, Defs, G, LinearGradient, Path, Rect, Stop } from 'react-native-svg';

// The "speed tag": a price tag with a P, tilted up and to the right, leaving two fading copies behind.
// Same paths as scripts/make_icons.py (app icon, splash, favicon); keep the two in step.
const TAG = 'M26 0 H196 Q206 0 213 7 L263 57 Q276 70 263 83 L213 133 Q206 140 196 140 H26 Q0 140 0 114 V26 Q0 0 26 0 Z';
const P = 'M60 26 H112 A27 27 0 0 1 112 80 H86 V112 H60 Z M86 46 H110 A7 7 0 0 1 110 60 H86 Z';
const PLACE = 'translate(298 225) rotate(-36) translate(-128 -70)'; // tag and trail centred in 512 x 512
const SOLO = 'translate(248 262) rotate(-36) translate(-128 -70)'; // the tag alone, centred
const STOPS = ['#86EFAC', '#16A34A', '#0B3B2E'];
const STOPS_ON_DARK = ['#BBF7D0', '#22C55E', '#15803D']; // the forest tip would vanish on a dark background

/** Pricee's mark. `tile` draws it on a rounded square; `onDark` lightens the gradient for dark backgrounds;
 * `trail={false}` drops the copies, which blur below about 24 px. */
export function LogoMark({ size = 36, tile, trail = true, onDark = false }:
  { size?: number; tile?: string; trail?: boolean; onDark?: boolean }) {
  const stops = onDark && !tile ? STOPS_ON_DARK : STOPS;
  const id = `pg${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const fill = `url(#${id})`;
  return (
    <Svg width={size} height={size} viewBox="0 0 512 512" aria-hidden>
      <Defs>
        <LinearGradient id={id} x1="0" y1="1" x2="1" y2="0">
          <Stop offset="0" stopColor={stops[0]} />
          <Stop offset="0.55" stopColor={stops[1]} />
          <Stop offset="1" stopColor={stops[2]} />
        </LinearGradient>
      </Defs>
      {tile && <Rect width={512} height={512} rx={116} fill={tile} />}
      <G transform={tile ? 'translate(256 256) scale(0.9) translate(-256 -256)' : undefined}>
        <G transform={trail ? PLACE : SOLO}>
          {trail && <Path d={TAG} fill={fill} opacity={0.22} transform="translate(-118 0)" />}
          {trail && <Path d={TAG} fill={fill} opacity={0.45} transform="translate(-60 0)" />}
          <Path d={TAG} fill={fill} />
          <Path d={P} fill="#FFFFFF" fillRule="evenodd" />
          <Circle cx={222} cy={70} r={12} fill="#FFFFFF" />
        </G>
      </G>
    </Svg>
  );
}
