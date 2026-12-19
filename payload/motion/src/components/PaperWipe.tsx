import React from 'react';
import {AbsoluteFill, random, useCurrentFrame, useVideoConfig} from 'remotion';
import {SAFE_CENTER_X, SAFE_WIDTH, fitText} from '../safe';
import {Base, DISPLAY, sec} from '../style';

export type PaperWipeProps = Base & {
  direction?: 'left' | 'right' | 'up';
  cutAt: number;
  word?: string;
  paper?: string;
  ink?: string;
  accent?: string;
};

// A torn sheet of paper that sweeps across the whole frame and fully covers it at `cutAt`,
// hiding the cut beneath. This is a transition, so it deliberately crosses the safe zones;
// only its word stays inside them.
const tornSheet = (w: number, h: number, seed: string, tooth: number): string => {
  const pts: string[] = [];
  const steps = 26;
  for (let i = 0; i <= steps; i++) pts.push(`${(random(`${seed}-l-${i}`) * tooth).toFixed(1)},${((h * i) / steps).toFixed(1)}`);
  for (let i = steps; i >= 0; i--) pts.push(`${(w - random(`${seed}-r-${i}`) * tooth).toFixed(1)},${((h * i) / steps).toFixed(1)}`);
  return pts.join(' ');
};

export const PaperWipe: React.FC<PaperWipeProps> = ({direction = 'left', cutAt, word = '', paper = '#F6EFE0', ink = '#1B1B1B', accent = '#FFD84D'}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const vertical = direction === 'up';
  const span = vertical ? height : width; // the axis the sheet travels along
  const cross = vertical ? width : height;
  const length = span * 1.25;
  const cut = sec(cutAt, fps);
  // Position of the sheet's leading edge along the travel axis: off one side -> covering -> off the other.
  // Constant speed, so the frame is fully covered for only two or three frames around the cut.
  const startPos = span + 60;
  const speed = (startPos + span * 0.125) / Math.max(1, cut);
  const pos = startPos - speed * frame;
  const sheetW = vertical ? cross + 80 : length;
  const sheetH = vertical ? length : cross + 80;
  // The torn edges are the leading and trailing edges, so for the vertical sheet draw it sideways and rotate.
  const poly = tornSheet(length, cross + 80, `${direction}-${word}`, 46);
  const backPoly = tornSheet(length, cross + 80, `${direction}-${word}-b`, 60);
  const mirrored = direction === 'right';
  const size = word ? fitText(word, SAFE_WIDTH * 0.74, 250) : 0;
  // While covering, the sheet's leading edge sits at about -0.3 span; keep the word centred in the safe area then.
  const wordAlong = span * 0.125 + (vertical ? height * 0.42 : SAFE_CENTER_X);

  const sheet = (
    <div style={{position: 'absolute', left: 0, top: 0, width: length, height: cross + 80}}>
      <svg width={length} height={cross + 80} style={{position: 'absolute', left: -34, top: 0, overflow: 'visible'}}>
        <polygon points={backPoly} fill={accent} />
      </svg>
      <svg width={length} height={cross + 80} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible', filter: 'drop-shadow(-14px 0 22px rgba(0,0,0,0.35))'}}>
        <polygon points={poly} fill={paper} />
        {Array.from({length: 9}).map((_, i) => (
          <line key={i} x1={0} x2={length} y1={((cross + 80) * (i + 1)) / 10} y2={((cross + 80) * (i + 1)) / 10 + 14} stroke="rgba(0,0,0,0.035)" strokeWidth={3} />
        ))}
      </svg>
    </div>
  );

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute',
          width: sheetW,
          height: sheetH,
          left: vertical ? -40 : mirrored ? undefined : pos,
          right: !vertical && mirrored ? pos : undefined,
          top: vertical ? pos : -40,
        }}
      >
        <div
          style={{
            position: 'absolute',
            left: 0,
            top: 0,
            width: length,
            height: cross + 80,
            transformOrigin: '0 0',
            transform: vertical ? `translateX(${cross + 80}px) rotate(90deg)` : mirrored ? `translateX(${length}px) scaleX(-1)` : undefined,
          }}
        >
          {sheet}
        </div>
        {word ? (
          <div
            style={{
              position: 'absolute',
              left: vertical ? 40 + SAFE_CENTER_X - 450 : (mirrored ? length - wordAlong : wordAlong) - 450,
              top: vertical ? wordAlong - size : 40 + height * 0.4 - size * 0.6,
              width: 900,
              textAlign: 'center',
              fontFamily: DISPLAY,
              fontSize: size,
              lineHeight: 1.2,
              color: ink,
              transform: 'rotate(-5deg)',
              textShadow: `5px 5px 0 ${accent}`,
              whiteSpace: 'pre',
            }}
          >
            {word}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
