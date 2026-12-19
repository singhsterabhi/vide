import {loadFont as loadAnton} from '@remotion/google-fonts/Anton';
import {loadFont as loadOswald} from '@remotion/google-fonts/Oswald';
import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {CANVAS, SAFE, SAFE_CENTER_X, clampScale, clampX, clampY} from '../safe';
import {Base, exitOpacity} from '../style';

// An Indian-railway style station name plate: flat mustard plate, thin black inner border,
// heavy condensed capitals. It drops in from above on its top edge, swings to rest like a
// hung sign, then sways very slightly.
// Tag mode (tagAt given): at tagAt it glides to (tagX, tagY) and shrinks to tagScale, then stays
// there level and still. The small line fades out during the glide and the name grows a little.
const anton = loadAnton('normal', {weights: ['400'], subsets: ['latin']});
const oswald = loadOswald('normal', {weights: ['500'], subsets: ['latin']});
const HEAVY = `${anton.fontFamily}, Impact, "Arial Narrow Bold", sans-serif`;
const SMALL = `${oswald.fontFamily}, "Arial Narrow", sans-serif`;

export type StationBoardProps = Base & {
  name: string;
  sub?: string;
  x?: number; // plate centre, 0 to 1
  y?: number;
  width?: number; // px
  height?: number;
  plate?: string;
  ink?: string;
  dropSeconds?: number; // time by which the plate has dropped and stopped swinging
  swayDegrees?: number;
  holdSeconds?: number; // still for this long at the end
  scale?: number;
  hardOut?: boolean; // true: stays to the last frame, no fade
  tagAt?: number; // seconds from instance start when the plate starts gliding to its tag position; absent: no tag mode
  tagSeconds?: number; // length of the glide
  tagScale?: number; // size of the tag as a share of the full plate
  tagX?: number; // tag centre, 0 to 1; moved the minimum needed to keep plate and shadow in the safe area
  tagY?: number;
};

export const defaults = {name: 'POOMBARAI', sub: 'KODAIKANAL · TAMIL NADU', hardOut: true};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export const StationBoard: React.FC<StationBoardProps> = ({name, sub, x = SAFE_CENTER_X / CANVAS.width, y = 0.3, width = 600, height = 210, plate = '#E3B23C', ink = '#1A1A1A', dropSeconds = 0.5, swayDegrees = 0.5, holdSeconds = 0.2, scale, hardOut = false, tagAt, tagSeconds = 0.35, tagScale = 0.4, tagX = 0.2, tagY = 0.09, durationSeconds}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const k = clampScale(scale);
  const w = width * k;
  const h = height * k;
  const cx = clampX(x * CANVAS.width, w);
  const cy = clampY(y * CANVAS.height, h);
  const t = frame / fps;

  // Drop: falls under gravity for the first half of dropSeconds, with a small bounce at the stop.
  const fall = dropSeconds * 0.5;
  const p = Math.min(1, t / fall);
  const startOffset = -(cy + h / 2) * 0.82; // bottom edge already inside the frame on frame 0
  const after = Math.max(0, t - fall);
  const bounce = t >= fall ? -10 * k * Math.exp(-after * 22) * Math.sin(after * 40) : 0;
  const dy = startOffset * (1 - p * p) + bounce;

  // Swing: two damped swings about the top edge, gone by dropSeconds.
  const decay = 4.2 / dropSeconds;
  const swing = 6 * Math.exp(-decay * t) * Math.cos((2 * Math.PI * 2 * t) / dropSeconds);
  // Sway: slow, starts as the swing dies, eases to nothing before the final hold.
  const swayIn = interpolate(t, [dropSeconds * 0.8, dropSeconds + 0.8], [0, 1], clamp);
  const swayOut = interpolate(t, [durationSeconds - holdSeconds - 0.7, durationSeconds - holdSeconds - 1 / fps], [1, 0], clamp);
  const sway = swayDegrees * swayIn * swayOut * Math.sin((2 * Math.PI * (t - dropSeconds)) / 3.4);
  // Tag mode: g runs 0 to 1 over the glide. Without tagAt it stays 0 and nothing below changes.
  const tagged = typeof tagAt === 'number';
  const g = tagged ? interpolate(t, [tagAt, tagAt + Math.max(1 / fps, tagSeconds)], [0, 1], {...clamp, easing: Easing.inOut(Easing.cubic)}) : 0;
  const tagK = Math.min(1, Math.max(0.2, tagScale));
  const s = 1 + (tagK - 1) * g;
  const shadowPad = 16 * tagK; // drop shadow: 6 px down, 10 px blur, scaled with the plate
  const tagCx = Math.min(SAFE.right - shadowPad - (w * tagK) / 2, Math.max(SAFE.left + shadowPad + (w * tagK) / 2, tagX * CANVAS.width));
  const tagCy = Math.min(SAFE.bottom - shadowPad - (h * tagK) / 2, Math.max(SAFE.top + shadowPad + (h * tagK) / 2, tagY * CANVAS.height));
  const tagDx = (tagCx - cx) * g;
  // The plate scales about its top edge, so move the top edge to keep the centre on the glide line.
  const tagDy = cy + (tagCy - cy) * g - (s * h) / 2 - (cy - h / 2);
  const angle = (swing + sway) * (1 - g);
  const nameGrow = 1 + 0.04 * g; // the name is already about 91% of the inner width, so there is little room

  const inset = Math.round(11 * k);
  const nameSize = 112 * k;
  const subSize = 23 * k;

  return (
    <AbsoluteFill style={{opacity: hardOut ? 1 : exitOpacity(frame, durationInFrames)}}>
      <div
        style={{
          position: 'absolute',
          left: cx - w / 2,
          top: cy - h / 2,
          width: w,
          height: h,
          transform: tagged ? `translate(${tagDx}px, ${dy * (1 - g) + tagDy}px) rotate(${angle}deg) scale(${s})` : `translateY(${dy}px) rotate(${angle}deg)`,
          transformOrigin: '50% 0%',
          filter: 'drop-shadow(0 6px 10px rgba(0,0,0,0.35))',
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: 0,
            overflow: 'hidden',
            background: plate,
            borderRadius: `${7 * k}px ${4 * k}px ${8 * k}px ${5 * k}px`,
          }}
        >
          {/* Fading: a pale wash, a little uneven. */}
          <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(168deg, rgba(255,246,220,0.16) 0%, rgba(255,246,220,0.05) 45%, rgba(120,80,10,0.07) 100%)'}} />
          {/* Paper grain. */}
          <svg width={w} height={h} style={{position: 'absolute', inset: 0, mixBlendMode: 'multiply', opacity: 0.22}}>
            <filter id="board-grain" x="0" y="0" width="100%" height="100%">
              <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves={2} seed={7} />
              <feColorMatrix type="matrix" values="0 0 0 0 0.45  0 0 0 0 0.32  0 0 0 0 0.1  0.9 0.9 0.9 0 -0.75" />
            </filter>
            <rect width={w} height={h} filter="url(#board-grain)" />
          </svg>
          {/* Worn edges. */}
          <div style={{position: 'absolute', inset: 0, boxShadow: 'inset 0 0 14px rgba(110,70,10,0.28), inset 0 0 2px rgba(90,55,5,0.5)'}} />
          {/* Thin inner border. */}
          <div style={{position: 'absolute', inset, border: `${Math.max(2, Math.round(3 * k))}px solid ${ink}`, borderRadius: 2 * k, opacity: 0.93}} />
          <div
            style={{
              position: 'absolute',
              inset: inset + 4 * k,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              color: ink,
              opacity: 0.95,
            }}
          >
            <div style={{fontFamily: HEAVY, fontSize: nameSize, lineHeight: 1, letterSpacing: `${0.035}em`, marginRight: '-0.035em', whiteSpace: 'nowrap', textTransform: 'uppercase', ...(tagged ? {transform: `scale(${nameGrow})`} : {})}}>{name}</div>
            {sub ? (
              <div style={{fontFamily: SMALL, fontWeight: 500, fontSize: subSize, lineHeight: 1, letterSpacing: '0.3em', marginRight: '-0.3em', marginTop: 8 * k * (1 - g), whiteSpace: 'nowrap', textTransform: 'uppercase', ...(tagged ? {height: subSize * (1 - g), opacity: 1 - g} : {})}}>{sub}</div>
            ) : null}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
