# Motion graphics catalogue

Remotion components in `motion/src/components/` (seven so far), plus one-off custom graphics in `motion/src/custom/`. Each is rendered as a transparent 1080x1920, 30 fps ProRes 4444 clip and added in Edits with `addOverlay` at `x 0.5, y 0.5, scale 1`.

Render: `node motion/render.mjs <motion-instances.json> <outDir>` (from the project root). It writes `<id>.mov`, `<id>.png` (a still) and `manifest.json`. A five-graphic file takes about two minutes.

Preview while designing: `cd motion && npx remotion studio src/index.ts`.

## Rules for every instance

- `start` and `duration` are in reel seconds. Times inside `props` (`hits`, `highlights[].at`) are seconds **from the instance start**, not reel time.
- Snap those inner times to the song's beats: `beat time - instance start`.
- `start + duration` must not pass `reelDuration`; the render rejects it.
- Every component fades out over its last 6 frames (Outro: 10). Make the instance end where the text should be gone.
- Colours are hex strings. Defaults: `color "#FFFFFF"`, `accent "#FFD84D"`.
- Positions `x` and `y` are 0 to 1 of the canvas. Components clamp themselves into the safe area (x 64 to 972, y 96 to 1536) and shrink long text, so a bad position moves the graphic rather than breaking the safe zone.
- Every component takes `scale` (0.5 to 1.5, default 1): a size multiplier for its text. Text still shrinks to fit the safe width, so a long title at `scale 1.5` may not grow. To make a graphic bigger, change `scale`; never scale the overlay in Edits above 1, which would push it into the safe zones.
- The still is taken at the instance midpoint. Add `"stillAt": <seconds from instance start>` to an instance to pick another moment.
- After rendering, run `uv run python -m tools.safezone <outDir>/*.png` and look at each still.

## Components

### TitleCard
Hook title or place name. Big word, accent underline, optional small line beneath.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `text` | string | required | Wraps at 16 characters per line |
| `sub` | string | none | Small accent line under the title |
| `entrance` | `"stamp"` \| `"rise"` \| `"type"` | `"stamp"` | stamp: slams in tilted. rise: letters rise one by one. type: letters appear in turn |
| `y` | number | 0.38 | Vertical centre |
| `color`, `accent` | hex | | |

```json
{"id": "title", "component": "TitleCard", "start": 0, "duration": 2.07, "props": {"text": "gokarna", "sub": "oct 2026", "entrance": "stamp"}}
```

### RunningList
A header and a list. One item at a time gets a filled accent pill; earlier items dim.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `items` | string[] | required | Three to five short words read best |
| `highlights` | `{index, at}[]` | required | `at` = seconds from instance start when that item lights up |
| `header` | string | none | Accent-coloured word above the list |
| `x`, `y` | number | 0.09, 0.3 | Top-left of the list |
| `color`, `accent` | hex | | |

```json
{"id": "list", "component": "RunningList", "start": 3.83, "duration": 19.73, "props": {"header": "vlog", "items": ["beaches", "jungle", "sunsets", "nights"], "highlights": [{"index": 0, "at": 0}, {"index": 1, "at": 6.33}, {"index": 2, "at": 9.03}, {"index": 3, "at": 15.17}]}}
```

### Label
A small white pill, for a persistent place tag or lower third.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `text` | string | required | |
| `icon` | `"star"` \| `"pin"` \| `"none"` | `"star"` | |
| `x`, `y` | number | 0.3, 0.1 | Centre of the pill |
| `color` | hex | `"#FFFFFF"` | Pill fill; text is dark |

```json
{"id": "label", "component": "Label", "start": 3.83, "duration": 19.73, "props": {"text": "gokarna", "icon": "star"}}
```

### Kinetic
One big word at a time, each replacing the last on its beat. Words alternate between `color` and `accent`.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `words` | string[] | required | |
| `hits` | number[] | required | One per word, seconds from instance start |
| `y` | number | 0.42 | |
| `color`, `accent` | hex | | |

```json
{"id": "count", "component": "Kinetic", "start": 8, "duration": 1.76, "props": {"words": ["four", "days"], "hits": [0, 0.88]}}
```

### Outro
Stacked closing lines that rise in one after another, with an optional small thanks line.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `lines` | string[] | required | |
| `accentLine` | number | none | Index of the line drawn in the accent colour, tilted |
| `thanks` | string | none | Small line that fades in last |
| `y` | number | 0.4 | |
| `color`, `accent` | hex | | |

```json
{"id": "outro", "component": "Outro", "start": 26.27, "duration": 4.56, "props": {"lines": ["see you", "soon"], "accentLine": 1, "thanks": "thanks for watching"}}
```

### ChapterTitle
A chapter heading that hops to a new position on each shot, so it can stay clear of the subject. Display word, optional handwritten note, doodle and progress dots. Always uses the display and handwriting fonts.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `word` | string | required | The chapter name |
| `note` | string | none | Small handwritten line under the word |
| `hops` | `{at, x, y}[]` | required | Position (block centre, 0 to 1) from each `at` (seconds from instance start). First hop at 0. One per shot |
| `index`, `total` | number | 0, 0 | Progress dots: `total` dots, `index` filled. Omit `total` for none |
| `icon` | `"wave"` \| `"leaf"` \| `"sun"` \| `"moon"` \| `"none"` | `"none"` | Doodle above the word |
| `color`, `accent`, `scale` | | | |

Choose each hop from a frame of that shot: put the block over sky, water or a plain area. Check every shot on captured frames after adding the overlay.

```json
{"id": "ch-nights", "component": "ChapterTitle", "start": 21.87, "duration": 4.0, "props": {"word": "nights", "note": "after dark", "index": 3, "total": 4, "icon": "moon", "hops": [{"at": 0, "x": 0.46, "y": 0.2}, {"at": 0.63, "x": 0.5, "y": 0.19}]}}
```

### PaperWipe
A torn sheet of paper sweeps across the whole frame and fully covers it for two or three frames at `cutAt`, hiding a hard cut underneath. A transition, not text: it crosses the safe zones by design, so leave it out of the `tools.safezone` check (its manifest entry has `fullFrame: true`). Do not put an Edits transition on the same cut.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `cutAt` | number | required | Seconds from instance start when the frame is covered. Instance duration should be a little over twice this |
| `direction` | `"left"` \| `"right"` \| `"up"` | `"left"` | Where the sheet travels to |
| `word` | string | none | Written on the paper; on screen for about 0.2 s |
| `paper`, `ink`, `accent` | hex | cream, near-black, yellow | |

Start the instance at `cut - cutAt`. Add it after the text overlays so it sits above them.

```json
{"id": "wipe-jungle", "component": "PaperWipe", "start": 10.37, "duration": 0.7, "props": {"direction": "right", "cutAt": 0.3, "word": "jungle"}}
```

### Fonts

`TitleCard`, `Kinetic` and `Outro` take `font`: `"rounded"` (default, Baloo 2) or `"display"` (Shrikhand, with Caveat handwriting for `sub` and `thanks`). Use one choice across a reel.

## Custom graphics

When no catalogue component can make what the plan describes (a route map, a 3D object, a shape that morphs, a new transition), write a one-off component. No registration is needed: every `motion/src/custom/<Name>.tsx` that exports a component called `<Name>` can be used as `"component": "<Name>"`.

Two working examples to copy from:

| File | Technique | What it shows |
|---|---|---|
| `custom/RouteDraw.tsx` | SVG with `@remotion/paths` | A dashed route draws itself through `points`, an arrowhead rides the tip, pins pop and place names fade in. Props: `points` (`{x, y}[]`, 0 to 1), `from`, `to`, `drawSeconds`, `color`, `accent`, `scale` |
| `custom/PaperPlane3D.tsx` | Three.js with `@remotion/three` | A shaded 3D paper plane flies a curve over a dashed trail. Props: `from`, `via`, `to` (`{x, y}`, may be off-canvas), `color`, `accent`, `scale` |

Installed and ready to import: `three`, `@react-three/fiber`, `@remotion/three`, `@remotion/paths` (draw-on lines, morphing, points along a path), `@remotion/shapes` (star, pie, polygon and other SVG shapes), `@remotion/noise` (organic wobble). Add other Remotion packages with `cd motion && npx remotion add <package>`.

How-to guides are in the official Remotion skill at `${CLAUDE_PLUGIN_ROOT}/skills/remotion-best-practices/`. Start from `remotion-markup/REFERENCE.md` and open only the guide you need (`3d.md`, `timing.md`, `transitions.md`, `text-highlights.md`, `measuring-text.md`, `effects.md`, `lottie.md`, `light-leaks.md`, and `../remotion-maps/REFERENCE.md` for maps). Where that skill and this project disagree, this project wins:

- Render only with `node motion/render.mjs`. Do not open Remotion Studio or run `npx remotion render`, and ignore the skill's "only render when asked" rule: here the render is the job.
- `Interactive.*` wrappers and Studio-editable structure are not needed.
- No service that needs an API key or account (Mapbox, MapTiler, Google tiles) unless the user has supplied the key for this run. No assets downloaded from the web other than Google Fonts.

Rules for a custom component:

1. The file exports `const <Name>: React.FC<Base & {...}>` (`Base` from `../style` gives `durationSeconds`) and optionally `defaults`.
2. All motion comes from `useCurrentFrame()`. No CSS animations, no `useFrame()` from React Three Fiber, no timers.
3. The background stays transparent. Keep everything opaque inside the safe area (`SAFE`, `clampX`, `clampY` from `../safe`); fade out with `exitOpacity`. A transition that crosses the whole frame on purpose sets `"fullFrame": true` on its instance and is left out of the safe-zone check.
4. 3D: wrap in `<ThreeCanvas width height>` and add lights. An orthographic camera at `zoom: 1` makes one world unit one pixel (origin at the centre, y up), which lets 3D and SVG share coordinates as in `PaperPlane3D`.
5. Text and times come in as props, so a revision is a prop change and not a code change.
6. Render it alone first and look at several frames, not one still: `ffmpeg -ss <t> -i <id>.mov -frames:v 1 f.png`, placed over a mid-tone background. A still at the midpoint does not show where a moving object ends up.
7. If the graphic is likely to be reused, move it to `components/` as below.

In the plan, a custom graphic is a normal `graphics` entry with `via: "remotion"`, a new `component` name, and a `content` field that describes the look, the motion and what happens at each time, in enough detail to build from.

## The gallery

The user browses these components as short clips in the companion page (`tools.companion`). `motion/gallery.json` holds one entry per preview: `id`, `component`, `title`, `use` (one plain sentence for the user), `duration` and example `props`. After adding or changing a component, add or update its entry and run `uv run python -m tools.gallery`. A custom graphic with no entry still appears, under its file name and with its own `defaults`.

## Promoting a custom graphic to the catalogue

For a graphic that later reels will reuse:

1. Move it to `motion/src/components/<Name>.tsx`. Use `fitText`, `clampX`, `clampY` from `../safe` and `FONT`, `SHADOW`, `exitOpacity` from `../style`.
2. Register it in `COMPONENTS` in `motion/src/Root.tsx`, and in `REQUIRED` in `motion/render.mjs` with its required props.
3. Add an instance to `motion/fixtures/sample-instances.json` and a long-text case in `tests/test_motion.py`; run `uv run pytest -m slow`.
4. Add a section to this file.

## Environment notes

- Remotion downloads its own headless Chrome on first render. If that is blocked, set `REMOTION_CHROME=/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`. Do the same if every render, even a one-graphic test, times out at "Waiting for root component to load" (bundled headless shell hung, run 16 v4).
- Renders use `--gl=angle` so Three.js graphics draw (override with `REMOTION_GL`). A blank 3D still usually means WebGL did not start.
- The font (Baloo 2 ExtraBold) is fetched from Google Fonts at render time. Without network the render falls back to Arial Rounded.
