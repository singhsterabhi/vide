import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PAD, SAFE, fitText, clampScale} from '../safe';
import {Base, FONT, INK, SHADOW, exitOpacity, sec} from '../style';

export type RunningListProps = Base & {
  scale?: number;
  items: string[];
  highlights: {index: number; at: number}[];
  color?: string;
  accent?: string;
  x?: number;
  y?: number;
  header?: string;
};

export const RunningList: React.FC<RunningListProps> = ({scale, items, highlights, color = '#FFFFFF', accent = '#FFD84D', x = 0.09, y = 0.3, header}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames, width, height} = useVideoConfig();
  // Keep at least MIN_WIDTH for the list, so a far-right x cannot push it into the right safe zone.
  const MIN_WIDTH = 520;
  const left = Math.min(SAFE.right - PAD - 44 - MIN_WIDTH, Math.max(SAFE.left + PAD, x * width));
  const maxWidth = SAFE.right - PAD - left - 44;
  const longest = [...items, header ?? ''].reduce((a, b) => (b.length > a.length ? b : a), '');
  // 0.82 leaves room for the highlight pill's padding, 22 px nudge and 1.06 pop.
  const size = fitText(longest, maxWidth * 0.82, 74 * clampScale(scale), 14);
  const row = size * 1.42;
  const totalHeight = (items.length + (header ? 1.2 : 0)) * row;
  const top = Math.min(SAFE.bottom - PAD - totalHeight, Math.max(SAFE.top + PAD, y * height));

  const sorted = [...highlights].sort((a, b) => a.at - b.at);
  const active = sorted.filter((h) => sec(h.at, fps) <= frame).at(-1);
  const headerIn = spring({frame, fps, config: {damping: 14}});

  return (
    <AbsoluteFill style={{fontFamily: FONT, fontWeight: 800, opacity: exitOpacity(frame, durationInFrames)}}>
      <div style={{position: 'absolute', left, top, width: maxWidth + 44}}>
        {header ? (
          <div style={{fontSize: size * 1.1, height: row * 1.2, color: accent, textShadow: SHADOW, opacity: headerIn, transform: `scale(${interpolate(headerIn, [0, 1], [0.6, 1])})`, transformOrigin: 'left center', whiteSpace: 'pre'}}>
            {header}
          </div>
        ) : null}
        {items.map((item, i) => {
          const enter = spring({frame: frame - 4 - i * 3, fps, config: {damping: 15, stiffness: 140}});
          const isActive = active?.index === i;
          const wasActive = sorted.some((h) => h.index === i && sec(h.at, fps) <= frame) && !isActive;
          const since = isActive ? frame - sec(active!.at, fps) : 0;
          const pop = isActive ? spring({frame: since, fps, config: {damping: 9, stiffness: 200, mass: 0.6}}) : 0;
          return (
            <div key={i} style={{height: row, display: 'flex', alignItems: 'center', opacity: enter * (wasActive ? 0.62 : 1), transform: `translateX(${interpolate(enter, [0, 1], [-40, 0])}px)`}}>
              <div
                style={{
                  fontSize: size,
                  lineHeight: 1,
                  padding: `${size * 0.14}px ${size * 0.3}px`,
                  marginLeft: -size * 0.3 + (isActive ? 22 : 0),
                  borderRadius: size * 0.42,
                  background: isActive ? accent : 'transparent',
                  color: isActive ? INK : color,
                  textShadow: isActive ? 'none' : SHADOW,
                  boxShadow: isActive ? '0 6px 20px rgba(0,0,0,0.35)' : 'none',
                  transform: `scale(${isActive ? interpolate(pop, [0, 1], [0.8, 1.06]) : 1}) rotate(${isActive ? -1.5 : 0}deg)`,
                  transformOrigin: 'left center',
                  whiteSpace: 'pre',
                }}
              >
                {item}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
