import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PAD, SAFE_CENTER_X, SAFE_WIDTH, clampY, fitText, clampScale} from '../safe';
import {Base, FontChoice, SHADOW, exitOpacity, faces, sec} from '../style';

export type KineticProps = Base & {
  scale?: number;
  font?: FontChoice;
  words: string[];
  hits: number[];
  color?: string;
  accent?: string;
  y?: number;
};

// One word at a time; each replaces the last on its hit.
export const Kinetic: React.FC<KineticProps> = ({scale, font, words, hits, color = '#FFFFFF', accent = '#FFD84D', y = 0.42}) => {
  const face = faces(font);
  const frame = useCurrentFrame();
  const {fps, durationInFrames, height} = useVideoConfig();
  const maxWidth = SAFE_WIDTH - PAD * 4;
  let current = -1;
  hits.forEach((h, i) => {
    if (sec(h, fps) <= frame) current = i;
  });
  if (current < 0) return <AbsoluteFill />;
  const word = words[current];
  // 0.85: the pop overshoots to about 1.14x.
  const size = fitText(word, maxWidth * 0.85, 210 * clampScale(scale));
  const since = frame - sec(hits[current], fps);
  const pop = spring({frame: since, fps, config: {damping: 8, stiffness: 220, mass: 0.6}});
  const tilt = current % 2 === 0 ? -4 : 3;

  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames)}}>
      <div
        style={{
          position: 'absolute',
          left: SAFE_CENTER_X - maxWidth / 2,
          width: maxWidth,
          top: clampY(y * height, size * 1.5) - size * 0.6,
          textAlign: 'center',
          fontFamily: face.main,
          fontWeight: face.weight,
          fontSize: size,
          lineHeight: 1.2,
          color: current % 2 === 1 ? accent : color,
          textShadow: SHADOW,
          letterSpacing: face.tracking,
          transform: `scale(${interpolate(pop, [0, 1], [0.55, 1])}) rotate(${tilt}deg)`,
          whiteSpace: 'pre',
        }}
      >
        {word}
      </div>
    </AbsoluteFill>
  );
};
