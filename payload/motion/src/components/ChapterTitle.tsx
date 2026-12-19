import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PAD, SAFE_WIDTH, clampScale, clampX, clampY, fitText, lineEm} from '../safe';
import {Base, DISPLAY, HAND, exitOpacity, sec} from '../style';

export type ChapterTitleProps = Base & {
  word: string;
  note?: string;
  index?: number;
  total?: number;
  icon?: 'wave' | 'leaf' | 'sun' | 'moon' | 'none';
  hops: {at: number; x: number; y: number}[];
  color?: string;
  accent?: string;
  scale?: number;
};

const Doodle: React.FC<{icon: string; color: string; size: number}> = ({icon, color, size}) => {
  const common = {fill: 'none', stroke: color, strokeWidth: 7, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const};
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" style={{filter: 'drop-shadow(0 4px 8px rgba(0,0,0,0.45))', overflow: 'visible'}}>
      {icon === 'wave' ? (
        <>
          <path d="M6 40 q11 -22 22 0 t22 0 t22 0 t22 0" {...common} />
          <path d="M6 66 q11 -22 22 0 t22 0 t22 0 t22 0" {...common} />
        </>
      ) : null}
      {icon === 'leaf' ? (
        <>
          <path d="M14 86 C 10 40, 46 10, 90 12 C 90 58, 60 90, 14 86 Z" {...common} />
          <path d="M14 86 C 36 62, 58 40, 82 20" {...common} />
        </>
      ) : null}
      {icon === 'sun' ? (
        <>
          <circle cx="50" cy="50" r="19" {...common} fill={color} />
          {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
            <line key={a} x1="50" y1="12" x2="50" y2="2" transform={`rotate(${a} 50 50)`} {...common} />
          ))}
        </>
      ) : null}
      {icon === 'moon' ? (
        <>
          <path d="M64 12 A 40 40 0 1 0 88 62 A 31 31 0 1 1 64 12 Z" {...common} fill={color} />
          <path d="M80 14 l3 8 l8 3 l-8 3 l-3 8 l-3 -8 l-8 -3 l8 -3 Z" fill={color} stroke="none" />
        </>
      ) : null}
    </svg>
  );
};

// A chapter heading that hops to a new spot on each shot, so it can stay clear of the subject.
export const ChapterTitle: React.FC<ChapterTitleProps> = ({word, note, index = 0, total = 0, icon = 'none', hops, color = '#FFFFFF', accent = '#FFD84D', scale}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames, width, height} = useVideoConfig();
  const k = clampScale(scale);
  const maxWidth = Math.min(740, SAFE_WIDTH - PAD * 2);
  const size = fitText(word, maxWidth * 0.86, 168 * k);
  const noteSize = note ? fitText(note, maxWidth * 0.86, 78 * k) : 0;
  const iconSize = icon === 'none' ? 0 : 100 * k;
  const blockWidth = Math.min(maxWidth, Math.max(lineEm(word) * size, note ? lineEm(note) * noteSize * 0.8 : 0) + 70);
  const blockHeight = iconSize + size * 1.2 + (note ? noteSize * 1.1 : 0) + (total ? 56 : 0) + 20;

  const sorted = [...hops].sort((a, b) => a.at - b.at);
  let current = 0;
  sorted.forEach((h, i) => {
    if (sec(h.at, fps) <= frame) current = i;
  });
  const hop = sorted[current];
  const since = frame - sec(hop.at, fps);
  const pop = spring({frame: since, fps, config: {damping: 11, stiffness: 210, mass: 0.6}});
  const tilt = current % 2 === 0 ? -4 : 3;
  const cx = clampX(hop.x * width, blockWidth * 1.08);
  const cy = clampY(hop.y * height, blockHeight * 1.08);
  const wiggle = Math.sin(frame / 5) * 7;

  let seen = 0;
  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames)}}>
      <div
        style={{
          position: 'absolute',
          left: cx - blockWidth / 2,
          top: cy - blockHeight / 2,
          width: blockWidth,
          height: blockHeight,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-start',
          justifyContent: 'center',
          transform: `scale(${interpolate(pop, [0, 1], [0.86, 1])}) rotate(${tilt}deg)`,
          opacity: Math.min(1, 0.35 + pop),
        }}
      >
        {iconSize ? (
          <div style={{height: iconSize, marginLeft: 6, transform: `rotate(${wiggle}deg)`}}>
            <Doodle icon={icon} color={accent} size={iconSize} />
          </div>
        ) : null}
        <div
          style={{
            fontFamily: DISPLAY,
            fontSize: size,
            lineHeight: 1.2,
            color,
            whiteSpace: 'pre',
            // hard accent offset for a sign-painted look, then a soft dark shadow for legibility
            textShadow: `${Math.max(3, size * 0.045)}px ${Math.max(3, size * 0.045)}px 0 ${accent}, 0 8px 26px rgba(0,0,0,0.55), 0 0 3px rgba(0,0,0,0.5)`,
          }}
        >
          {word.split('').map((ch, i) => {
            const n = seen++;
            const s = current === 0 ? spring({frame: frame - n * 1.4, fps, config: {damping: 11, stiffness: 180}}) : 1;
            return (
              <span key={i} style={{display: 'inline-block', transform: `translateY(${interpolate(s, [0, 1], [size * 0.5, 0])}px)`, opacity: Math.min(1, s * 1.6)}}>
                {ch}
              </span>
            );
          })}
        </div>
        {note ? (
          <div
            style={{
              fontFamily: HAND,
              fontWeight: 700,
              fontSize: noteSize,
              lineHeight: 1.1,
              color: accent,
              marginLeft: 8,
              marginTop: -size * 0.06,
              transform: 'rotate(-3deg)',
              textShadow: '0 3px 12px rgba(0,0,0,0.75), 0 0 3px rgba(0,0,0,0.6)',
              whiteSpace: 'pre',
            }}
          >
            {note}
          </div>
        ) : null}
        {total ? (
          <div style={{display: 'flex', gap: 12, marginTop: 16, marginLeft: 10}}>
            {Array.from({length: total}).map((_, i) => (
              <div
                key={i}
                style={{
                  width: i === index ? 58 : 20,
                  height: 20,
                  borderRadius: 10,
                  background: i === index ? accent : i < index ? color : 'rgba(255,255,255,0.45)',
                  boxShadow: '0 3px 8px rgba(0,0,0,0.5)',
                }}
              />
            ))}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
