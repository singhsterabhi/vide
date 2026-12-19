import {loadFont as loadAnton} from '@remotion/google-fonts/Anton';
import {loadFont as loadArchivoBlack} from '@remotion/google-fonts/ArchivoBlack';
import {loadFont as loadBaloo2} from '@remotion/google-fonts/Baloo2';
import {loadFont as loadBungee} from '@remotion/google-fonts/Bungee';
import {loadFont as loadPlayfair} from '@remotion/google-fonts/PlayfairDisplay';
import {loadFont as loadShrikhand} from '@remotion/google-fonts/Shrikhand';
import {loadFont as loadAlfaSlab} from '@remotion/google-fonts/AlfaSlabOne';
import {loadFont as loadAbril} from '@remotion/google-fonts/AbrilFatface';
import {loadFont as loadMarker} from '@remotion/google-fonts/PermanentMarker';
import {loadFont as loadRubikMono} from '@remotion/google-fonts/RubikMonoOne';
import {loadFont as loadCinzel} from '@remotion/google-fonts/Cinzel';
import {loadFont as loadRighteous} from '@remotion/google-fonts/Righteous';
import React, {useEffect, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, useCurrentFrame, useVideoConfig} from 'remotion';
import {Base} from '../style';

// A flat, single-colour title in capitals, centred exactly in the frame, on one line.
// With several `faces` and `swapEveryFrames` > 0 the typeface changes every that many frames,
// cycling through the list in order. No shadow, outline, box or animation: it is there on the
// first frame and gone after the last. Works on any canvas size.
export type SwapTitleProps = Base & {
  text: string;
  /** Typeface names; anything after the name (a description in brackets) is ignored. */
  faces?: string[];
  /** 0 keeps the first face for the whole clip. */
  swapEveryFrames?: number;
  /** Cap height as a share of the frame height. */
  capHeight?: number;
  /** Widest the line may be, as a share of the frame width; a face that would be wider shrinks. */
  maxWidth?: number;
  color?: string;
  scale?: number;
};

export const defaults = {
  durationSeconds: 3,
  text: 'THREE DAYS IN',
  swapEveryFrames: 5,
  faces: ['Shrikhand', 'Anton', 'Playfair Display Black Italic', 'Archivo Black', 'Bungee', 'Baloo 2 ExtraBold'],
};

type Face = {family: string; weight: number; style: 'normal' | 'italic'; ready: Promise<unknown>};

const latin = {subsets: ['latin' as const]};
const shrikhand = loadShrikhand('normal', {weights: ['400'], ...latin});
const anton = loadAnton('normal', {weights: ['400'], ...latin});
const playfair = loadPlayfair('italic', {weights: ['900'], ...latin});
const archivo = loadArchivoBlack('normal', {weights: ['400'], ...latin});
const bungee = loadBungee('normal', {weights: ['400'], ...latin});
const baloo = loadBaloo2('normal', {weights: ['800'], ...latin});
const alfa = loadAlfaSlab('normal', {weights: ['400'], ...latin});
const abril = loadAbril('normal', {weights: ['400'], ...latin});
const marker = loadMarker('normal', {weights: ['400'], ...latin});
const rubikmono = loadRubikMono('normal', {weights: ['400'], ...latin});
const cinzel = loadCinzel('normal', {weights: ['900'], ...latin});
const righteous = loadRighteous('normal', {weights: ['400'], ...latin});

const FACES: Record<string, Face> = {
  shrikhand: {family: shrikhand.fontFamily, weight: 400, style: 'normal', ready: shrikhand.waitUntilDone()},
  anton: {family: anton.fontFamily, weight: 400, style: 'normal', ready: anton.waitUntilDone()},
  playfairdisplay: {family: playfair.fontFamily, weight: 900, style: 'italic', ready: playfair.waitUntilDone()},
  archivoblack: {family: archivo.fontFamily, weight: 400, style: 'normal', ready: archivo.waitUntilDone()},
  bungee: {family: bungee.fontFamily, weight: 400, style: 'normal', ready: bungee.waitUntilDone()},
  baloo2: {family: baloo.fontFamily, weight: 800, style: 'normal', ready: baloo.waitUntilDone()},
  alfaslabone: {family: alfa.fontFamily, weight: 400, style: 'normal', ready: alfa.waitUntilDone()},
  abrilfatface: {family: abril.fontFamily, weight: 400, style: 'normal', ready: abril.waitUntilDone()},
  permanentmarker: {family: marker.fontFamily, weight: 400, style: 'normal', ready: marker.waitUntilDone()},
  rubikmonoone: {family: rubikmono.fontFamily, weight: 400, style: 'normal', ready: rubikmono.waitUntilDone()},
  cinzel: {family: cinzel.fontFamily, weight: 900, style: 'normal', ready: cinzel.waitUntilDone()},
  righteous: {family: righteous.fontFamily, weight: 400, style: 'normal', ready: righteous.waitUntilDone()},
};

/** "Playfair Display Black Italic (high-contrast serif)" -> the playfairdisplay face. Unknown names fall back to Archivo Black. */
const pickFace = (name: string): Face => {
  const key = name.replace(/\(.*$/, '').toLowerCase().replace(/[^a-z0-9]/g, '');
  const hit = Object.keys(FACES)
    .sort((a, b) => b.length - a.length)
    .find((k) => key.startsWith(k));
  return FACES[hit ?? 'archivoblack'];
};

type Metrics = {size: number; dx: number; baseline: number};

// Plain capitals only: no swash, contextual or ligature forms (Playfair Display Italic has them).
const PLAIN = '"liga" 0, "clig" 0, "calt" 0, "dlig" 0, "swsh" 0, "salt" 0';

const REF = 200; // font size (px) the glyphs are measured at

/** Font size for the wanted cap height, shrunk to the width limit; plus the offsets that centre the ink. */
const measure = (face: Face, text: string, capPx: number, maxWidthPx: number, width: number, height: number): Metrics => {
  const ctx = document.createElement('canvas').getContext('2d');
  if (!ctx) return {size: capPx / 0.7, dx: 0, baseline: height / 2 + capPx / 2};
  ctx.font = `${face.style} ${face.weight} ${REF}px ${face.family}`;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  const cap = ctx.measureText('H').actualBoundingBoxAscent || REF * 0.7;
  // Line width with the swashes and ligatures off, as it is drawn (the canvas cannot switch them off).
  const span = document.createElement('span');
  span.textContent = text;
  Object.assign(span.style, {position: 'absolute', left: '0', top: '0', visibility: 'hidden', whiteSpace: 'pre', fontFamily: face.family, fontWeight: String(face.weight), fontStyle: face.style, fontSize: `${REF}px`, fontFeatureSettings: PLAIN, fontVariantLigatures: 'none'});
  document.body.appendChild(span);
  const advance = span.getBoundingClientRect().width;
  span.remove();
  // Ink edges: the first and last glyphs' overhang past the advance box.
  const chars = Array.from(text);
  const first = ctx.measureText(chars[0] ?? 'H');
  const last = ctx.measureText(chars[chars.length - 1] ?? 'H');
  const inkLeft = -first.actualBoundingBoxLeft;
  const inkRight = advance + (last.actualBoundingBoxRight - last.width);
  const inkWidth = Math.max(1, inkRight - inkLeft);
  const k = Math.min(capPx / cap, maxWidthPx / inkWidth);
  return {
    size: REF * k,
    // x at which left-anchored text must start so its ink is centred
    dx: width / 2 - ((inkLeft + inkRight) / 2) * k,
    baseline: height / 2 + (cap * k) / 2,
  };
};

export const SwapTitle: React.FC<SwapTitleProps> = ({
  text,
  faces = ['Archivo Black'],
  swapEveryFrames = 0,
  capHeight = 0.14,
  maxWidth = 0.9,
  color = '#E0B23F',
  scale,
}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const line = String(text).toUpperCase().replace(/\s+/g, ' ').trim();
  const list = (faces.length > 0 ? faces : ['Archivo Black']).map(pickFace);
  const capPx = height * capHeight * Math.min(1.5, Math.max(0.5, scale ?? 1));

  const [metrics, setMetrics] = useState<Metrics[] | null>(null);
  const [handle] = useState(() => delayRender('SwapTitle fonts'));
  const key = `${faces.join('|')}|${line}|${capPx}|${maxWidth}|${width}x${height}`;
  useEffect(() => {
    let live = true;
    const done = () => {
      if (!live) return;
      setMetrics(list.map((f) => measure(f, line, capPx, width * maxWidth, width, height)));
      continueRender(handle);
    };
    // A face that fails to load must not hang the render: measure with whatever the browser falls back to.
    Promise.all(list.map((f) => f.ready)).then(done, done);
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, handle]);

  if (!metrics) return <AbsoluteFill />;
  const index = swapEveryFrames > 0 && list.length > 1 ? Math.floor(frame / swapEveryFrames) % list.length : 0;
  const face = list[index];
  const m = metrics[index] ?? metrics[0];

  return (
    <AbsoluteFill>
      <svg width={width} height={height} style={{position: 'absolute'}}>
        <text
          x={m.dx}
          y={m.baseline}
          fill={color}
          fontFamily={face.family}
          fontWeight={face.weight}
          fontStyle={face.style}
          fontSize={m.size}
          textAnchor="start"
          style={{whiteSpace: 'pre', fontFeatureSettings: PLAIN, fontVariantLigatures: 'none'}}
        >
          {line}
        </text>
      </svg>
    </AbsoluteFill>
  );
};
