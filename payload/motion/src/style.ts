import {loadFont} from '@remotion/google-fonts/Baloo2';
import {loadFont as loadCaveat} from '@remotion/google-fonts/Caveat';
import {loadFont as loadShrikhand} from '@remotion/google-fonts/Shrikhand';
import {interpolate} from 'remotion';

const loaded = loadFont('normal', {weights: ['800'], subsets: ['latin']});

export const FONT = `${loaded.fontFamily}, "Arial Rounded MT Bold", "Helvetica Neue", sans-serif`;
const shrikhand = loadShrikhand('normal', {weights: ['400'], subsets: ['latin']});
const caveat = loadCaveat('normal', {weights: ['700'], subsets: ['latin']});

export const DISPLAY = `${shrikhand.fontFamily}, ${loaded.fontFamily}, Georgia, serif`;
export const HAND = `${caveat.fontFamily}, "Bradley Hand", cursive`;

export type FontChoice = 'rounded' | 'display';
/** Main face and the face for small secondary lines. */
export const faces = (font: FontChoice | undefined) =>
  font === 'display'
    ? {main: DISPLAY, small: HAND, weight: 400, tracking: 0, smallBoost: 1.35}
    : {main: FONT, small: FONT, weight: 800, tracking: -2, smallBoost: 1};

export const INK = '#1B1B1B';
export const SHADOW = '0 3px 0 rgba(0,0,0,0.18), 0 6px 22px rgba(0,0,0,0.45)';

export type Base = {durationSeconds: number};

/** Opacity that fades out over the last `frames` of the instance. */
export const exitOpacity = (frame: number, durationInFrames: number, frames = 6): number =>
  interpolate(frame, [durationInFrames - frames, durationInFrames - 1], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

export const sec = (seconds: number, fps: number): number => Math.round(seconds * fps);
