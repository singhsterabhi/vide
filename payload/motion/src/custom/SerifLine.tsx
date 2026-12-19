import {loadFont} from '@remotion/google-fonts/PlayfairDisplay';
import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {CANVAS, PAD, SAFE, SAFE_WIDTH, clampScale, clampY} from '../safe';
import {Base, exitOpacity} from '../style';

// One line of spaced serif capitals that is readable from frame 0: the tracking eases from
// wide to tight, a thin rule draws out from the centre beneath it, then dots appear one by one.
const playfair = loadFont('normal', {weights: ['500'], subsets: ['latin']});
const SERIF = `${playfair.fontFamily}, "Playfair Display", Didot, "Bodoni 72", Georgia, serif`;

export type SerifLineProps = Base & {
  text: string;
  dots?: number;
  dotTimes?: number[]; // seconds from instance start, one per dot
  settleSeconds?: number;
  x?: number; // centre, 0 to 1
  y?: number;
  widthFraction?: number; // settled width of the line as a share of the canvas width
  color?: string;
  scale?: number;
  hardOut?: boolean; // true: cut on the last frame, no fade
};

export const defaults = {text: 'THE NEXT STATION IS', dots: 3, dotTimes: [1.3, 1.6, 1.9], hardOut: true};

// Average advance of Playfair Display 500 capitals, in em (measured on a render; spaces included).
const CAP_EM = 0.605;
const SPACE_EM = 0.25;
const DOT_EM = 0.25;
const TIGHT = 0.07; // settled letter spacing, em
const WIDE = 0.26; // letter spacing on frame 0, em

const SHADOW = '0 2px 3px rgba(0,0,0,0.55), 0 0 14px rgba(0,0,0,0.5), 0 0 34px rgba(0,0,0,0.35)';

export const SerifLine: React.FC<SerifLineProps> = ({text, dots = 0, dotTimes = [], settleSeconds = 0.6, x = SAFE.left / CANVAS.width + SAFE_WIDTH / CANVAS.width / 2, y = 0.4, widthFraction = 0.54, color = '#F3EAD3', scale, hardOut = false}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const k = clampScale(scale);
  const chars = Array.from(text);
  // The words are centred and the rule sits under them; the dots hang to the right so nothing shifts as they appear.
  const wordsEm = (spacing: number) => chars.reduce((sum, ch) => sum + (ch === ' ' ? SPACE_EM : CAP_EM) + spacing, 0) - spacing;
  const dotsEm = (spacing: number) => dots * (DOT_EM + spacing);
  const emAt = (spacing: number) => wordsEm(spacing) + dotsEm(spacing);
  const maxWide = SAFE_WIDTH - 2 * PAD;
  // Width is budgeted as if the dots hung on both sides, which keeps the words centred and inside the safe area.
  const size = Math.min((widthFraction * CANVAS.width * k) / emAt(TIGHT), maxWide / (wordsEm(WIDE) + 2 * dotsEm(WIDE)));
  const settle = interpolate(frame, [0, Math.max(1, settleSeconds * fps)], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const spacing = WIDE + (TIGHT - WIDE) * settle;
  const ruleWidth = wordsEm(TIGHT) * size * settle;
  const blockHeight = size * 1.9;
  const half = ((wordsEm(WIDE) + 2 * dotsEm(WIDE)) * size) / 2;
  const cx = Math.min(SAFE.right - PAD - half, Math.max(SAFE.left + PAD + half, x * CANVAS.width));
  const cy = clampY(y * CANVAS.height, blockHeight);
  const dotOpacity = (i: number) => {
    const at = (dotTimes[i] ?? 0) * fps;
    return interpolate(frame, [at - 1, at + 1], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  };

  return (
    <AbsoluteFill style={{opacity: hardOut ? 1 : exitOpacity(frame, durationInFrames)}}>
      <div
        style={{
          position: 'absolute',
          left: cx - CANVAS.width / 2,
          top: cy - blockHeight / 2,
          width: CANVAS.width,
          height: blockHeight,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            fontFamily: SERIF,
            fontWeight: 500,
            fontSize: size,
            lineHeight: 1.15,
            letterSpacing: `${spacing}em`,
            marginRight: `${-spacing}em`,
            color,
            position: 'relative',
            whiteSpace: 'nowrap',
            textShadow: SHADOW,
          }}
        >
          {text}
          <span style={{position: 'absolute', left: '100%', top: 0}}>
            {Array.from({length: dots}, (_, i) => (
              <span key={i} style={{opacity: dotOpacity(i)}}>.</span>
            ))}
          </span>
        </div>
        <div
          style={{
            marginTop: size * 0.36,
            width: ruleWidth,
            height: Math.max(2, Math.round(size * 0.05)),
            background: color,
            boxShadow: '0 1px 3px rgba(0,0,0,0.55), 0 0 12px rgba(0,0,0,0.45)',
          }}
        />
      </div>
    </AbsoluteFill>
  );
};
