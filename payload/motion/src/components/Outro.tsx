import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PAD, SAFE_CENTER_X, SAFE_WIDTH, clampY, fitText, clampScale} from '../safe';
import {Base, FontChoice, SHADOW, exitOpacity, faces} from '../style';

export type OutroProps = Base & {
  scale?: number;
  font?: FontChoice;
  lines: string[];
  accentLine?: number;
  thanks?: string;
  color?: string;
  accent?: string;
  y?: number;
};

export const Outro: React.FC<OutroProps> = ({scale, font, lines, accentLine, thanks, color = '#FFFFFF', accent = '#FFD84D', y = 0.4}) => {
  const face = faces(font);
  const frame = useCurrentFrame();
  const {fps, durationInFrames, height} = useVideoConfig();
  const maxWidth = SAFE_WIDTH - PAD * 3;
  const longest = lines.reduce((a, b) => (b.length > a.length ? b : a), '');
  const size = fitText(longest, maxWidth, 170 * clampScale(scale));
  const blockHeight = lines.length * size * 1.05 + (thanks ? 120 : 0);
  const top = clampY(y * height, blockHeight) - blockHeight / 2;
  const thanksIn = spring({frame: frame - 8 - lines.length * 7, fps, config: {damping: 16}});

  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames, 10)}}>
      <div style={{position: 'absolute', left: SAFE_CENTER_X - maxWidth / 2, width: maxWidth, top, textAlign: 'center', fontFamily: face.main, fontWeight: face.weight}}>
        {lines.map((line, i) => {
          const s = spring({frame: frame - i * 7, fps, config: {damping: 10, stiffness: 150, mass: 0.7}});
          const isAccent = i === accentLine;
          return (
            <div
              key={i}
              style={{
                fontSize: size,
                lineHeight: 1.15,
                color: isAccent ? accent : color,
                textShadow: SHADOW,
                letterSpacing: face.tracking,
                opacity: Math.min(1, s * 1.4),
                transform: `translateY(${interpolate(s, [0, 1], [size * 0.5, 0])}px) scale(${interpolate(s, [0, 1], [0.85, 1])}) rotate(${isAccent ? -3 : 0}deg)`,
                whiteSpace: 'pre',
              }}
            >
              {line}
            </div>
          );
        })}
        {thanks ? (
          <div style={{marginTop: 34, fontSize: fitText(thanks, maxWidth, 46 * face.smallBoost), fontFamily: face.small, fontWeight: face.weight === 400 ? 700 : 800, color, textShadow: SHADOW, opacity: thanksIn * 0.95, transform: `translateY(${interpolate(thanksIn, [0, 1], [20, 0])}px)`, whiteSpace: 'pre'}}>
            {thanks}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
