// Render vide motion graphics as transparent ProRes 4444 clips.
//
//   node motion/render.mjs <instances.json> <outDir>
//
// Writes <id>.mov and <id>.png (mid-point still) per instance, plus manifest.json.
import {bundle} from '@remotion/bundler';
import {renderMedia, renderStill, selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FPS = 30;

const REQUIRED = {
  TitleCard: ['text'],
  RunningList: ['items', 'highlights'],
  Label: ['text'],
  Kinetic: ['words', 'hits'],
  Outro: ['lines'],
  ChapterTitle: ['word', 'hops'],
  PaperWipe: ['cutAt'],
};

// Custom graphics live in motion/src/custom/<Name>.tsx and are registered by file name.
const CUSTOM_DIR = path.join(HERE, 'src', 'custom');
const CUSTOM = fs.existsSync(CUSTOM_DIR)
  ? fs.readdirSync(CUSTOM_DIR).filter((f) => /^[A-Z][A-Za-z0-9]*\.tsx$/.test(f)).map((f) => f.slice(0, -4))
  : [];
for (const name of CUSTOM) if (!REQUIRED[name]) REQUIRED[name] = [];

const fail = (message) => {
  console.error(`render: ${message}`);
  process.exit(1);
};

const [, , instancesPath, outDir] = process.argv;
if (!instancesPath || !outDir) fail('usage: node motion/render.mjs <instances.json> <outDir>');

let spec;
try {
  spec = JSON.parse(fs.readFileSync(instancesPath, 'utf8'));
} catch (err) {
  fail(`cannot read ${instancesPath}: ${err.message}`);
}
if (spec === null || typeof spec !== 'object') fail(`${instancesPath} must contain a JSON object`);
if (!Array.isArray(spec.instances) || spec.instances.length === 0) fail('no instances to render');
if (typeof spec.reelDuration !== 'number' || spec.reelDuration <= 0) fail('reelDuration must be a positive number');

// Canvas size: upright 1080x1920 unless the instances file says otherwise (landscape is 1920x1080).
const WIDTH = spec.width ?? 1080;
const HEIGHT = spec.height ?? 1920;
if (!((WIDTH === 1080 && HEIGHT === 1920) || (WIDTH === 1920 && HEIGHT === 1080))) fail(`width x height must be 1080x1920 or 1920x1080, not ${WIDTH}x${HEIGHT}`);
const CANVAS_PROPS = WIDTH === 1080 ? {} : {canvasWidth: WIDTH, canvasHeight: HEIGHT};

const seen = new Set();
for (const inst of spec.instances) {
  const where = `instance "${inst.id}"`;
  if (!inst.id || !/^[a-z0-9][a-z0-9-]*$/.test(inst.id)) fail(`instance id "${inst.id}" must be lower-case letters, digits and dashes`);
  if (seen.has(inst.id)) fail(`${where}: duplicate id`);
  seen.add(inst.id);
  if (!REQUIRED[inst.component]) fail(`${where}: unknown component "${inst.component}". Known: ${Object.keys(REQUIRED).join(', ')}. A custom graphic needs a file motion/src/custom/${inst.component}.tsx`);
  if (typeof inst.start !== 'number' || inst.start < 0) fail(`${where}: start must be a number >= 0`);
  if (typeof inst.duration !== 'number' || inst.duration <= 0) fail(`${where}: duration must be a number > 0`);
  if (inst.start + inst.duration > spec.reelDuration + 1e-6) {
    fail(`${where}: ends at ${(inst.start + inst.duration).toFixed(3)} s, after the reel ends (${spec.reelDuration} s)`);
  }
  const props = inst.props ?? {};
  for (const key of REQUIRED[inst.component]) {
    if (props[key] === undefined || props[key] === null || props[key].length === 0) fail(`${where}: ${inst.component} needs props.${key}`);
  }
  for (const key of ['text', 'sub', 'header', 'thanks', 'word', 'note']) {
    if (props[key] !== undefined && typeof props[key] !== 'string') fail(`${where}: props.${key} must be a string`);
  }
  for (const key of ['items', 'words', 'lines']) {
    if (props[key] !== undefined && !(Array.isArray(props[key]) && props[key].every((v) => typeof v === 'string'))) {
      fail(`${where}: props.${key} must be a list of strings`);
    }
  }
  const inside = (t) => typeof t === 'number' && t >= 0 && t < inst.duration;
  if (inst.component === 'Kinetic') {
    if (!Array.isArray(props.hits) || !props.hits.every(inside)) {
      fail(`${where}: props.hits must be seconds from the instance start, each from 0 to below its duration (${inst.duration} s). Reel times do not work here`);
    }
  }
  if (inst.component === 'RunningList') {
    if (!Array.isArray(props.highlights) || !props.highlights.every((h) => h && Number.isInteger(h.index) && inside(h.at))) {
      fail(`${where}: each of props.highlights needs an integer index and an "at" in seconds from the instance start, below its duration (${inst.duration} s)`);
    }
  }
  if (inst.component === 'ChapterTitle') {
    if (!Array.isArray(props.hops) || !props.hops.every((h) => h && inside(h.at) && typeof h.x === 'number' && typeof h.y === 'number')) {
      fail(`${where}: each of props.hops needs x, y and an "at" in seconds from the instance start, below its duration (${inst.duration} s)`);
    }
  }
  if (inst.component === 'PaperWipe' && !inside(props.cutAt)) fail(`${where}: props.cutAt must be seconds from the instance start, below its duration (${inst.duration} s)`);
  if (inst.fullFrame !== undefined && typeof inst.fullFrame !== 'boolean') fail(`${where}: fullFrame must be true or false`);
  if (inst.stillAt !== undefined && !inside(inst.stillAt)) fail(`${where}: stillAt must be from 0 to below the duration (${inst.duration} s)`);
  if (inst.component === 'Kinetic' && props.words.length !== props.hits.length) fail(`${where}: Kinetic needs one hit per word`);
  if (inst.component === 'RunningList' && props.highlights.some((h) => h.index < 0 || h.index >= props.items.length)) {
    fail(`${where}: a highlight index is outside the items list`);
  }
}

fs.mkdirSync(outDir, {recursive: true});
const browserExecutable = process.env.REMOTION_CHROME || undefined;
// WebGL (Three.js graphics) needs a GPU-backed GL in headless Chrome.
const chromiumOptions = {gl: process.env.REMOTION_GL || 'angle'};
const serveUrl = await bundle({entryPoint: path.join(HERE, 'src', 'index.ts')});
const items = [];

for (const inst of spec.instances) {
  const inputProps = {...inst.props, durationSeconds: inst.duration, ...CANVAS_PROPS};
  const composition = await selectComposition({serveUrl, id: inst.component, inputProps, browserExecutable, chromiumOptions});
  const file = path.resolve(outDir, `${inst.id}.mov`);
  const still = path.resolve(outDir, `${inst.id}.png`);
  await renderMedia({
    composition,
    serveUrl,
    inputProps,
    codec: 'prores',
    proResProfile: '4444',
    pixelFormat: 'yuva444p10le',
    imageFormat: 'png',
    outputLocation: file,
    browserExecutable,
    chromiumOptions,
    logLevel: 'error',
  });
  const stillFrame = inst.stillAt !== undefined ? Math.round(inst.stillAt * FPS) : Math.floor(composition.durationInFrames / 2);
  await renderStill({
    composition,
    serveUrl,
    inputProps,
    frame: Math.min(composition.durationInFrames - 1, Math.max(0, stillFrame)),
    imageFormat: 'png',
    output: still,
    browserExecutable,
    chromiumOptions,
    logLevel: 'error',
  });
  items.push({id: inst.id, component: inst.component, fullFrame: inst.component === 'PaperWipe' || inst.fullFrame === true, custom: CUSTOM.includes(inst.component), file, still, start: inst.start, duration: inst.duration});
  console.log(`rendered ${inst.id} (${inst.component}, ${inst.duration} s)`);
}

fs.writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(WIDTH === 1080 ? {items} : {width: WIDTH, height: HEIGHT, items}, null, 2) + '\n');
console.log(`manifest: ${path.resolve(outDir, 'manifest.json')}`);
