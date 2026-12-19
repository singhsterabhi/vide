import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {CANVAS, SAFE, clampScale, fitText} from '../safe';
import {Base, FONT, exitOpacity} from '../style';

// A small phone-weather-widget card in the top-left. A dark frosted card (readable over white sky
// and over night), a line-drawn icon on the left that moves gently, and "DAY n", the date and one
// weather word on the right. At each day's `at` the card flips on its horizontal axis to the next
// day. The day whose icon is "clear" flips faster, pulses with a warm glow and turns warm.

type Icon = 'snow' | 'sun' | 'overcast' | 'lowcloud' | 'mist' | 'clear';
type Day = {at: number; day: number; date: string; icon: Icon; word: string};

export type WeatherCardProps = Base & {
  days: Day[];
  x?: number; // left edge, 0 to 1
  y?: number; // top edge, 0 to 1
  cool?: string;
  warm?: string;
  scale?: number;
  flipFrames?: number;
  fastFlipFrames?: number;
};

export const defaults = {
  durationSeconds: 8,
  days: [
    {at: 0, day: 1, date: '16 MAR', icon: 'snow', word: 'SNOW'},
    {at: 1.5, day: 2, date: '17 MAR', icon: 'sun', word: 'SUNNY'},
    {at: 3, day: 3, date: '18 MAR', icon: 'overcast', word: 'OVERCAST'},
    {at: 4.2, day: 4, date: '19 MAR', icon: 'lowcloud', word: 'LOW CLOUD'},
    {at: 5.4, day: 5, date: '20 MAR', icon: 'mist', word: 'MIST'},
    {at: 6.5, day: 6, date: '21 MAR', icon: 'clear', word: 'CLEAR'},
  ],
};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

// Cloud outline in a 100x100 box, flat base from x 18 to 82 at y 66.
const CLOUD = 'M24 66 H78 A14 14 0 0 0 76 38 A19 19 0 0 0 41 32 A15 15 0 0 0 22 46 A10 10 0 0 0 24 66 Z';

const IconArt: React.FC<{icon: Icon; t: number; stroke: string; size: number}> = ({icon, t, stroke, size}) => {
  const sw = 5;
  const common = {fill: 'none', stroke, strokeWidth: sw, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const};
  let body: React.ReactNode = null;
  if (icon === 'snow') {
    const arms = [0, 60, 120, 180, 240, 300];
    const flakes = [
      {x: 20, phase: 0},
      {x: 80, phase: 0.45},
      {x: 34, phase: 0.75},
      {x: 68, phase: 0.2},
    ];
    body = (
      <>
        <g transform={`rotate(${t * 18} 50 40)`}>
          {arms.map((a) => (
            <g key={a} transform={`rotate(${a} 50 40)`}>
              <line x1={50} y1={40} x2={50} y2={14} {...common} />
              <polyline points="42,20 50,27 58,20" {...common} strokeWidth={4} />
            </g>
          ))}
        </g>
        {flakes.map((f, i) => {
          const p = (t / 2.2 + f.phase) % 1;
          const yy = 62 + p * 34;
          const op = interpolate(p, [0, 0.15, 0.8, 1], [0, 1, 1, 0]);
          return <circle key={i} cx={f.x + Math.sin((t + i) * 2) * 2} cy={yy} r={3.4} fill={stroke} opacity={op} />;
        })}
      </>
    );
  } else if (icon === 'sun' || icon === 'clear') {
    const clear = icon === 'clear';
    const r = clear ? 17 : 14;
    const rays = clear ? 12 : 8;
    const pulse = clear ? 1 + 0.12 * Math.sin(t * 5) : 1;
    body = (
      <>
        <circle cx={50} cy={50} r={r} {...common} fill={clear ? stroke : 'none'} />
        <g transform={`rotate(${t * (clear ? 30 : 20)} 50 50)`}>
          {Array.from({length: rays}, (_, i) => {
            const long = !clear || i % 2 === 0;
            const r1 = r + 9;
            const r2 = r1 + (long ? 14 : 8) * pulse;
            const a = (i / rays) * Math.PI * 2;
            return <line key={i} x1={50 + Math.cos(a) * r1} y1={50 + Math.sin(a) * r1} x2={50 + Math.cos(a) * r2} y2={50 + Math.sin(a) * r2} {...common} />;
          })}
        </g>
      </>
    );
  } else if (icon === 'overcast') {
    const d = Math.sin(t * 0.9) * 3;
    body = (
      <>
        <g transform={`translate(${-d + 10} -14) scale(0.72) `} opacity={0.55}>
          <path d={CLOUD} {...common} strokeWidth={sw / 0.72} />
        </g>
        <g transform={`translate(${d - 2} 6)`}>
          <path d={CLOUD} {...common} />
        </g>
      </>
    );
  } else if (icon === 'lowcloud') {
    const d = Math.sin(t * 0.8) * 4;
    body = (
      <>
        <defs>
          <mask id="wc-hill-mask" maskUnits="userSpaceOnUse" x={-20} y={-20} width={140} height={140}>
            <rect x={-20} y={-20} width={140} height={140} fill="white" />
            <g transform={`translate(${d + 4} 8) scale(0.8)`}>
              <path d={CLOUD} fill="black" stroke="black" strokeWidth={22} strokeLinejoin="round" />
            </g>
          </mask>
        </defs>
        <polyline points="4,86 30,52 46,68 62,44 96,86" {...common} mask="url(#wc-hill-mask)" />
        <g transform={`translate(${d + 4} 8) scale(0.8)`}>
          <path d={CLOUD} {...common} strokeWidth={sw / 0.8} />
        </g>
      </>
    );
  } else if (icon === 'mist') {
    const lines = [
      {y: 32, len: 56, speed: 1.0, ph: 0},
      {y: 52, len: 70, speed: 0.8, ph: 2},
      {y: 72, len: 50, speed: 1.2, ph: 4},
    ];
    body = (
      <>
        {lines.map((l, i) => {
          const off = Math.sin(t * l.speed + l.ph) * 9;
          const x1 = 50 - l.len / 2 + off;
          return <line key={i} x1={x1} y1={l.y} x2={x1 + l.len} y2={l.y} {...common} opacity={0.75 + 0.25 * Math.sin(t * 1.3 + i)} />;
        })}
      </>
    );
  }
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" style={{overflow: 'visible'}}>
      {body}
    </svg>
  );
};

export const WeatherCard: React.FC<WeatherCardProps> = ({days, x = 0.08, y = 0.075, cool = '#EAF2FF', warm = '#FFD84D', scale, flipFrames = 6, fastFlipFrames = 4}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const k = clampScale(scale);
  const t = frame / fps;

  const W = Math.round(380 * k);
  const H = Math.round(158 * k);
  const glowPad = 34 * k;
  const left = Math.min(SAFE.right - glowPad - W, Math.max(SAFE.left + glowPad, x * CANVAS.width));
  const top = Math.min(SAFE.bottom - glowPad - H, Math.max(SAFE.top + glowPad, y * CANVAS.height));

  const sorted = [...days].sort((a, b) => a.at - b.at);
  // The face changes exactly at `at`; the flip is centred on it.
  let idx = 0;
  for (let i = 0; i < sorted.length; i++) if (t >= sorted[i].at - 1e-6) idx = i;
  const cur = sorted[idx];
  const isWarm = (d: Day) => d.icon === 'clear';

  // Flip angle: closing half before the change (old face 0 -> 90), opening half after (new face -90 -> 0).
  let angle = 0;
  for (let i = 0; i < sorted.length; i++) {
    const n = isWarm(sorted[i]) ? fastFlipFrames : flipFrames;
    const half = n / 2;
    const f = frame - sorted[i].at * fps;
    if (i > 0 && f >= -half && f < 0) angle = interpolate(f, [-half, 0], [0, 90], {...clamp, easing: Easing.in(Easing.quad)});
    if (f >= 0 && f < half * (i === 0 ? 2 : 1)) angle = interpolate(f, [0, half * (i === 0 ? 2 : 1)], [-90, 0], {...clamp, easing: Easing.out(Easing.quad)});
  }
  const enterOpacity = interpolate(frame - sorted[0].at * fps, [0, 4], [0, 1], clamp);

  // Warm glow pulse on the clear day.
  const warmDay = sorted.find(isWarm);
  const since = warmDay ? t - warmDay.at : -1;
  const glow = since >= 0 ? interpolate(since, [0, 0.12, 0.9], [0, 1, 0], {...clamp, easing: Easing.out(Easing.quad)}) : 0;
  const bump = 1 + 0.05 * glow;

  const tint = isWarm(cur) ? warm : cool;
  const hexA = (hex: string, a: number) => {
    const h = hex.replace('#', '');
    const v = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
    return `rgba(${(v >> 16) & 255},${(v >> 8) & 255},${v & 255},${a})`;
  };

  const pad = 20 * k;
  const iconSize = 104 * k;
  const textW = W - pad * 3 - iconSize;
  const daySize = fitText(`DAY ${cur.day}`, textW, 62 * k);
  const dateSize = 22 * k;
  const wordSize = fitText(cur.word, textW, 32 * k);

  return (
    <AbsoluteFill style={{opacity: exitOpacity(frame, durationInFrames) * enterOpacity}}>
      <div style={{position: 'absolute', left, top, width: W, height: H, perspective: 700 * k}}>
        <div
          style={{
            position: 'absolute',
            inset: 0,
            transform: `rotateX(${angle}deg) scale(${bump})`,
            transformOrigin: '50% 50%',
            borderRadius: 30 * k,
            overflow: 'hidden',
            background: isWarm(cur)
              ? 'linear-gradient(160deg, rgba(50,38,12,0.8) 0%, rgba(24,18,8,0.8) 100%)'
              : 'linear-gradient(160deg, rgba(36,46,62,0.72) 0%, rgba(14,20,30,0.76) 100%)',
            border: `${2.5 * k}px solid ${hexA(tint, 0.55)}`,
            boxShadow: `0 8px 24px rgba(0,0,0,0.30)${glow > 0 ? `, 0 0 ${30 * k * glow}px ${10 * k * glow}px ${hexA(warm, 0.75 * glow)}` : ''}`,
            display: 'flex',
            alignItems: 'center',
            padding: pad,
            gap: pad,
            boxSizing: 'border-box',
          }}
        >
          {/* Frosted sheen. */}
          <div style={{position: 'absolute', inset: 0, background: `linear-gradient(180deg, ${hexA(tint, 0.14)} 0%, rgba(255,255,255,0) 55%)`}} />
          {glow > 0 ? <div style={{position: 'absolute', inset: 0, background: hexA(warm, 0.35 * glow)}} /> : null}
          <div style={{position: 'relative', width: iconSize, height: iconSize, flexShrink: 0, filter: `drop-shadow(0 0 ${6 * k}px ${hexA(tint, isWarm(cur) ? 0.6 : 0.25)})`}}>
            <IconArt icon={cur.icon} t={t - cur.at} stroke={tint} size={iconSize} />
          </div>
          <div style={{position: 'relative', display: 'flex', flexDirection: 'column', justifyContent: 'center', fontFamily: FONT, fontWeight: 800, color: '#FFFFFF', lineHeight: 1}}>
            <div style={{fontSize: daySize, letterSpacing: -1, lineHeight: 0.92, textShadow: '0 2px 6px rgba(0,0,0,0.35)'}}>DAY {cur.day}</div>
            <div style={{fontSize: dateSize, letterSpacing: '0.12em', opacity: 0.8, marginTop: 6 * k}}>{cur.date}</div>
            <div style={{fontSize: wordSize, letterSpacing: '0.04em', color: tint, marginTop: 4 * k, whiteSpace: 'nowrap'}}>{cur.word}</div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
