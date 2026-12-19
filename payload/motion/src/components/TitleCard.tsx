import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PAD, SAFE, SAFE_CENTER_X, SAFE_WIDTH, clampY, fitText, textEm, wrapText, clampScale} from '../safe';
import {Base, FontChoice, SHADOW, exitOpacity, faces} from '../style';

export type TitleCardProps = Base & {
  scale?: number;
  font?: FontChoice;
  text: string;
  sub?: string;
  color?: string;
  accent?: string;
  entrance?: 'stamp' | 'rise' | 'type';
  y?: number;
};

export const TitleCard: React.FC<TitleCardProps> = ({scale, font, text, sub, color = '#FFFFFF', accent = '#FFD84D', entrance = 'stamp', y = 0.38}) => {
  const face = faces(font);
  const frame = useCurrentFrame();
  const {fps, durationInFrames, height} = useVideoConfig();
  const maxWidth = SAFE_WIDTH - PAD * 2;
  const wrapped = text.length > 16 ? wrapText(text, 16) : text;
  const lines = wrapped.split('\n');
  // 0.9: headroom for the tilt and the last 4% of the stamp.
  const size = fitText(wrapped, maxWidth * 0.9, 190 * clampScale(scale));
  const blockHeight = lines.length * size * 1.02 + (sub ? 90 : 0) + 40;
  const centerY = clampY(y * height, blockHeight);

  const pop = spring({frame, fps, config: {damping: 11, stiffness: 170, mass: 0.7}});
  const stamp = entrance === 'stamp';
  const stampScale = stamp ? interpolate(pop, [0, 1], [1.9, 1]) : 1;
  const rotate = stamp ? interpolate(pop, [0, 1], [-7, -2.5]) : 0;
  // Invisible while still oversized: the stamp starts at 1.9x, which would spill into the safe zones.
  const blockOpacity = stamp ? interpolate(stampScale, [1.04, 1.12], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 1;
  const barWidth = interpolate(spring({frame: frame - 6, fps, config: {damping: 16}}), [0, 1], [0, Math.min(maxWidth, size * textEm(wrapped) * 0.92)]);
  const subIn = spring({frame: frame - 10, fps, config: {damping: 14}});

  let seen = 0;
  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames)}}>
      <div
        style={{
          position: 'absolute',
          left: SAFE_CENTER_X - maxWidth / 2,
          width: maxWidth,
          top: centerY - blockHeight / 2,
          height: blockHeight,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          fontFamily: face.main,
          opacity: blockOpacity,
          transform: `scale(${stampScale}) rotate(${rotate}deg)`,
        }}
      >
        {lines.map((line, li) => (
          <div key={li} style={{fontSize: size, lineHeight: 1.12, fontWeight: face.weight, color, textShadow: SHADOW, whiteSpace: 'pre', letterSpacing: face.tracking}}>
            {line.split('').map((ch, ci) => {
              const i = seen++;
              if (entrance === 'rise') {
                const s = spring({frame: frame - i * 1.5, fps, config: {damping: 12, stiffness: 160}});
                return (
                  <span key={ci} style={{display: 'inline-block', transform: `translateY(${interpolate(s, [0, 1], [size * 0.6, 0])}px)`, opacity: Math.min(1, s * 1.5)}}>
                    {ch}
                  </span>
                );
              }
              if (entrance === 'type') {
                return (
                  <span key={ci} style={{opacity: frame >= i * 2 ? 1 : 0}}>
                    {ch}
                  </span>
                );
              }
              return <span key={ci}>{ch}</span>;
            })}
          </div>
        ))}
        <div style={{height: 14, width: barWidth, background: accent, borderRadius: 7, marginTop: 6, boxShadow: '0 4px 14px rgba(0,0,0,0.3)'}} />
        {sub ? (
          <div
            style={{
              marginTop: 18,
              fontSize: fitText(sub, maxWidth, 54 * face.smallBoost),
              fontFamily: face.small,
              fontWeight: face.weight === 400 ? 700 : 800,
              color: accent,
              textShadow: SHADOW,
              opacity: subIn,
              transform: `translateY(${interpolate(subIn, [0, 1], [24, 0])}px)`,
              whiteSpace: 'pre',
            }}
          >
            {sub}
          </div>
        ) : null}
      </div>
      {/* keeps the unused constant referenced so safe-area changes are made in one place */}
      <div style={{display: 'none'}} data-safe-bottom={SAFE.bottom} />
    </AbsoluteFill>
  );
};
