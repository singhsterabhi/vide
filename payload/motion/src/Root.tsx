import React from 'react';
import {Composition} from 'remotion';
import {ChapterTitle} from './components/ChapterTitle';
import {Kinetic} from './components/Kinetic';
import {Label} from './components/Label';
import {Outro} from './components/Outro';
import {PaperWipe} from './components/PaperWipe';
import {RunningList} from './components/RunningList';
import {TitleCard} from './components/TitleCard';
import {CANVAS} from './safe';

// One composition per component. Length comes from the instance's durationSeconds.
const COMPONENTS: Record<string, {component: React.FC<any>; defaults: Record<string, unknown>}> = {
  TitleCard: {component: TitleCard, defaults: {text: 'gokarna', sub: 'oct 2026'}},
  RunningList: {component: RunningList, defaults: {header: 'vlog', items: ['beaches', 'jungle', 'sunsets'], highlights: [{index: 0, at: 0.5}, {index: 1, at: 1.4}]}},
  Label: {component: Label, defaults: {text: 'gokarna'}},
  Kinetic: {component: Kinetic, defaults: {words: ['four', 'days'], hits: [0, 0.9]}},
  ChapterTitle: {component: ChapterTitle, defaults: {word: 'beaches', note: 'salt & sand', index: 0, total: 4, icon: 'wave', hops: [{at: 0, x: 0.36, y: 0.2}, {at: 1.5, x: 0.6, y: 0.55}]}},
  PaperWipe: {component: PaperWipe, defaults: {durationSeconds: 0.7, direction: 'left', cutAt: 0.3, word: 'jungle'}},
  Outro: {component: Outro, defaults: {lines: ['see you', 'soon'], accentLine: 1, thanks: 'thanks for watching'}},
};

// Custom graphics: every motion/src/custom/<Name>.tsx that exports a component called <Name>
// is registered under that name. It may also export `defaults` (props for the Studio preview).
declare const require: {context: (dir: string, deep: boolean, match: RegExp) => {keys: () => string[]; (key: string): Record<string, unknown>}};
const customFiles = require.context('./custom', false, /\.tsx$/);
for (const key of customFiles.keys()) {
  const name = key.replace(/^\.\//, '').replace(/\.tsx$/, '');
  const mod = customFiles(key);
  if (COMPONENTS[name]) throw new Error(`custom component "${name}" has the same name as a catalogue component`);
  if (typeof mod[name] !== 'function') throw new Error(`motion/src/custom/${name}.tsx must export a component called ${name}`);
  COMPONENTS[name] = {component: mod[name] as React.FC<any>, defaults: (mod.defaults as Record<string, unknown>) ?? {}};
}

export const Root: React.FC = () => (
  <>
    {Object.entries(COMPONENTS).map(([id, {component, defaults}]) => (
      <Composition
        key={id}
        id={id}
        component={component}
        width={CANVAS.width}
        height={CANVAS.height}
        fps={CANVAS.fps}
        durationInFrames={90}
        defaultProps={{durationSeconds: 3, ...defaults}}
        calculateMetadata={({props}) => ({
          durationInFrames: Math.max(1, Math.round(Number(props.durationSeconds) * CANVAS.fps)),
          // The canvas is upright 1080x1920 unless the instances file asks for another size (render.mjs passes it).
          width: Number(props.canvasWidth) > 0 ? Number(props.canvasWidth) : CANVAS.width,
          height: Number(props.canvasHeight) > 0 ? Number(props.canvasHeight) : CANVAS.height,
        })}
      />
    ))}
  </>
);
