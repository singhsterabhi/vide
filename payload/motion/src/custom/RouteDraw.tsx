import {evolvePath, getLength, getPointAtLength, getTangentAtLength} from '@remotion/paths';
import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {CANVAS, PAD, SAFE, clampScale, clampX, clampY, lineEm} from '../safe';
import {Base, HAND, exitOpacity, sec} from '../style';

// SVG example of a custom graphic: a dashed travel route that draws itself between
// pins, with a small arrowhead riding the tip and handwritten place names.
export type RouteDrawProps = Base & {
  points: {x: number; y: number}[];
  from?: string;
  to?: string;
  drawSeconds?: number;
  color?: string;
  accent?: string;
  scale?: number;
};

export const defaults = {
  points: [{x: 0.18, y: 0.62}, {x: 0.42, y: 0.3}, {x: 0.74, y: 0.44}],
  from: 'bengaluru',
  to: 'gokarna',
};

const px = (p: {x: number; y: number}) => ({
  x: Math.min(SAFE.right - PAD, Math.max(SAFE.left + PAD, p.x * CANVAS.width)),
  y: Math.min(SAFE.bottom - PAD, Math.max(SAFE.top + PAD, p.y * CANVAS.height)),
});

/** Smooth curve through the points (Catmull-Rom converted to cubic Béziers). */
const smoothPath = (pts: {x: number; y: number}[]): string => {
  let d = `M ${pts[0].x} ${pts[0].y}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    const c1 = {x: p1.x + (p2.x - p0.x) / 6, y: p1.y + (p2.y - p0.y) / 6};
    const c2 = {x: p2.x - (p3.x - p1.x) / 6, y: p2.y - (p3.y - p1.y) / 6};
    d += ` C ${c1.x} ${c1.y} ${c2.x} ${c2.y} ${p2.x} ${p2.y}`;
  }
  return d;
};

const Pin: React.FC<{x: number; y: number; grow: number; fill: string}> = ({x, y, grow, fill}) => (
  <g transform={`translate(${x} ${y}) scale(${grow})`}>
    <circle r={22} fill={fill} stroke="#1B1B1B" strokeWidth={5} />
    <circle r={7} fill="#1B1B1B" />
  </g>
);

export const RouteDraw: React.FC<RouteDrawProps> = ({points, from, to, drawSeconds, color = '#FFFFFF', accent = '#FFD84D', scale, durationSeconds}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const k = clampScale(scale);
  const pts = points.map(px);
  const d = smoothPath(pts);
  const length = getLength(d);
  const drawFrames = sec(drawSeconds ?? durationSeconds * 0.6, fps);
  const progress = interpolate(frame, [4, 4 + drawFrames], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.bezier(0.45, 0, 0.2, 1),
  });
  const tip = getPointAtLength(d, length * progress) ?? {x: 0, y: 0};
  const tangent = getTangentAtLength(d, Math.max(1, length * progress)) ?? {x: 1, y: 0};
  const heading = (Math.atan2(tangent.y, tangent.x) * 180) / Math.PI;
  const reveal = evolvePath(progress, d);
  const pop = (at: number) =>
    interpolate(frame, [at, at + 5, at + 9], [0, 1.25, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const start = pts[0];
  const end = pts[pts.length - 1];
  const size = 64 * k;
  const label = (text: string, anchor: {x: number; y: number}, at: number) => {
    const width = lineEm(text) * size * 0.62;
    return (
      <div
        style={{
          position: 'absolute',
          left: clampX(anchor.x, width) - width / 2,
          top: clampY(anchor.y - 74 * k, size) - size / 2,
          width,
          textAlign: 'center',
          fontFamily: HAND,
          fontSize: size,
          lineHeight: 1,
          color,
          whiteSpace: 'nowrap',
          textShadow: '0 3px 0 rgba(0,0,0,0.25), 0 4px 18px rgba(0,0,0,0.55)',
          opacity: interpolate(frame, [at, at + 6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
        }}
      >
        {text}
      </div>
    );
  };

  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames)}}>
      <svg width={CANVAS.width} height={CANVAS.height} style={{filter: 'drop-shadow(0 4px 10px rgba(0,0,0,0.5))'}}>
        <defs>
          <mask id="route-reveal" maskUnits="userSpaceOnUse" x={0} y={0} width={CANVAS.width} height={CANVAS.height}>
            <path d={d} fill="none" stroke="#fff" strokeWidth={30} strokeLinecap="round" strokeDasharray={reveal.strokeDasharray} strokeDashoffset={reveal.strokeDashoffset} />
          </mask>
        </defs>
        <path d={d} fill="none" stroke={color} strokeWidth={10 * k} strokeLinecap="round" strokeDasharray={`${26 * k} ${22 * k}`} mask="url(#route-reveal)" />
        <Pin x={start.x} y={start.y} grow={pop(0)} fill={color} />
        <Pin x={end.x} y={end.y} grow={pop(4 + drawFrames)} fill={accent} />
        {progress > 0 && progress < 1 ? (
          <g transform={`translate(${tip.x} ${tip.y}) rotate(${heading}) scale(${k})`}>
            <path d="M 34 0 L -22 -22 L -10 0 L -22 22 Z" fill={accent} stroke="#1B1B1B" strokeWidth={5} strokeLinejoin="round" />
          </g>
        ) : null}
      </svg>
      {from ? label(from, start, 2) : null}
      {to ? label(to, end, 4 + drawFrames) : null}
    </AbsoluteFill>
  );
};
