import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PAD, SAFE_WIDTH, clampX, clampY, fitText, lineEm, clampScale} from '../safe';
import {Base, FONT, INK, exitOpacity} from '../style';

export type LabelProps = Base & {
  scale?: number;
  text: string;
  icon?: 'star' | 'pin' | 'none';
  x?: number;
  y?: number;
  color?: string;
};

const ICONS = {star: '★', pin: '●', none: ''};

export const Label: React.FC<LabelProps> = ({scale, text, icon = 'star', x = 0.3, y = 0.1, color = '#FFFFFF'}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames, width, height} = useVideoConfig();
  const glyph = ICONS[icon] ?? '';
  const full = glyph ? `${glyph} ${text}` : text;
  const size = fitText(full, (SAFE_WIDTH - PAD * 2) * 0.8, 46 * clampScale(scale));
  const boxWidth = Math.min(SAFE_WIDTH - PAD * 2, lineEm(full) * size + size * 1.3);
  const boxHeight = size * 1.9;
  const cx = clampX(x * width, boxWidth);
  const cy = clampY(y * height, boxHeight);
  const enter = spring({frame, fps, config: {damping: 13, stiffness: 150}});

  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames)}}>
      <div
        style={{
          position: 'absolute',
          left: cx - boxWidth / 2,
          top: cy - boxHeight / 2,
          width: boxWidth,
          height: boxHeight,
          borderRadius: boxHeight / 2,
          background: color,
          color: INK,
          fontFamily: FONT,
          fontWeight: 800,
          fontSize: size,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: '0 6px 20px rgba(0,0,0,0.35)',
          opacity: enter,
          transform: `translateY(${interpolate(enter, [0, 1], [-30, 0])}px) rotate(${interpolate(enter, [0, 1], [-6, -2])}deg)`,
          whiteSpace: 'pre',
        }}
      >
        {full}
      </div>
    </AbsoluteFill>
  );
};
