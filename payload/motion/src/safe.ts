// Reel canvas and the area graphics may draw in.
// Nothing opaque may reach the bottom fifth or the right 10% (Instagram UI sits there).
export const CANVAS = {width: 1080, height: 1920, fps: 30};
export const SAFE = {left: 64, top: 96, right: 972, bottom: 1536};
export const SAFE_WIDTH = SAFE.right - SAFE.left;
export const SAFE_CENTER_X = (SAFE.left + SAFE.right) / 2;

// Margin kept free inside the safe area for shadows and overshoot from spring animations.
export const PAD = 36;

// Glyph widths of the heavy rounded face as a share of font size. Deliberately generous:
// an over-estimate only makes text a little smaller, an under-estimate breaks the safe zone.
const glyphEm = (ch: string): number => {
  if (ch === ' ') return 0.32;
  if ('WM@%'.includes(ch)) return 1.02;
  if ('wm'.includes(ch)) return 0.92;
  if ("iIl1.,:;!'|".includes(ch)) return 0.4;
  if (ch >= 'A' && ch <= 'Z') return 0.78;
  if (ch.charCodeAt(0) > 0x2000) return 1.1; // symbols, emoji, CJK
  return 0.66;
};

/** Estimated width of one line of text, in em. */
export const lineEm = (line: string): number => Array.from(line).reduce((sum, ch) => sum + glyphEm(ch), 0);

/** Estimated width of the widest line, in em (never below one glyph). */
export const textEm = (text: string): number => Math.max(0.66, ...text.split('\n').map(lineEm));

/** Largest font size (px) at which `text` fits `maxWidthPx`, capped at `baseSizePx`. Shrinks as far as 12 px rather than overflow. */
export const fitText = (text: string, maxWidthPx: number, baseSizePx: number, minSizePx = 12): number => {
  const fitted = Math.floor(maxWidthPx / textEm(text));
  return Math.max(minSizePx, Math.min(baseSizePx, fitted));
};

/** Break `text` into lines of at most `maxChars`, at spaces where possible. */
export const wrapText = (text: string, maxChars: number): string => {
  const lines: string[] = [];
  let line = '';
  for (const word of text.split(/\s+/).filter(Boolean)) {
    if (line && (line + ' ' + word).length > maxChars) {
      lines.push(line);
      line = word;
    } else {
      line = line ? line + ' ' + word : word;
    }
    while (line.length > maxChars) {
      lines.push(line.slice(0, maxChars));
      line = line.slice(maxChars);
    }
  }
  if (line) lines.push(line);
  return lines.join('\n');
};

/** User size multiplier, limited so a graphic cannot be made unreadable or enormous. */
export const clampScale = (scale: number | undefined): number => Math.min(1.5, Math.max(0.5, scale ?? 1));

/** Clamp a centre x so a box of `width` stays inside the safe area. */
export const clampX = (centerX: number, width: number): number =>
  Math.min(SAFE.right - PAD - width / 2, Math.max(SAFE.left + PAD + width / 2, centerX));

export const clampY = (centerY: number, height: number): number =>
  Math.min(SAFE.bottom - PAD - height / 2, Math.max(SAFE.top + PAD + height / 2, centerY));
