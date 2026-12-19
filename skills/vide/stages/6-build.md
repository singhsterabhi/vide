# Stage 6: build

Build the approved plan: motion graphics rendered by a helper agent, the cut assembled in Edits by this session, then both combined and exported.

## Inputs

`vN/reel-plan.json` with `approved: true`, the song's beats file, `shortlist.md` (for the Edits project id). Read `reference/edits-quirks.md` in full before the first Edits call; it lists calls that silently misbehave.

## Do

### 0. Check where the build stands

- **If the version is 2 or higher, this is a revision: follow part 2 of `stages/revise.md` instead of this file,** unless `revise.md` sent you here for a full rebuild, in which case use `newProject` named `REEL <run-name> vN`. Never open or empty a project whose build log is complete: it is a finished version the user may want back.

- If `vN/build-log.json` exists with `complete: false`, an earlier build was interrupted. Do not continue in that project: its state is unknown. `closeProject`, then create a new project named `REEL <run-name> b` (then `c`, and so on) and start the cut again from step 2. Keep any graphics already rendered (step 1 is skipped if `vN/motion-manifest.json` exists and its files are on disk). Leave the abandoned project alone and mention it in the report.
- Otherwise (version 1, no build log yet) use the project made in the shortlist stage: `openProject` by the id in `shortlist.md`. Remove the placeholder clips and any leftover song so the timeline is empty.

### 1. Start the motion graphics (background)

If the plan has graphics with `via: "remotion"`, start the `motion-designer` agent in the background with:

- `planPath`: absolute path to `vN/reel-plan.json`
- `beatsFile`: absolute path to the beats file (with no song, say so and give `grid.intervalSeconds` instead)
- `outDir`: `~/Movies/vide/<run-name>/motion/vN` (absolute)

Carry on with the cut while it renders.

### 2. Start the build log

Write `vN/build-log.json` now with `projectId`, `projectName`, `complete: false`, `music: null`, empty lists, `exportPath: null`. Update it after every element you add, with the element id and the start and duration Edits returned. This log is what a revision patches from, so it must match the project.

### 3. Assemble the cut

In this order, because the main track ripples and overlays move with the clips beneath them:

1. `setFrameRate 30`.
2. **Shots**, in timeline order, using the "Placing shots" sequence in `reference/edits-quirks.md`. After each trim, compare the returned duration with the plan to within one frame (0.034 s). If it differs, re-issue once; if it still differs, add a line to `deviations` and continue.
3. **Music**: `seek 0` first (the song lands at the playhead), then `addSongToComposition`, `slipClip` to `music.startSeconds`, `trim` to `reelDuration`, `setFade` for the fade-out. Check the returned duration. If the plan's `music` is null, skip this step. If `clipAudio` is `keep`, do not set clip volume to 0 when placing shots.
4. **Photo moves** from `effects.photoMoves` (transform keyframes).
5. **Cut-outs** from `effects.cutouts`, with the recipes in the quirks file (make a 1080p copy first for 4K sources and photos).
6. **Transitions** from each shot's `transitionIn`, with `transitionSeconds` as the duration (0.4 if absent).
7. **Grade**: one adjustment layer with `effects.grade`.
8. `captureFrame` at the middle of every shot, in two or three calls. Confirm each shot is the planned one, filled to the frame.

### 4. Add graphics and text

When the motion-designer reports back, read `vN/motion-manifest.json` and its message. If it changed anything from the plan, note it in `deviations`.

- For each manifest item: `addOverlay(file, startSeconds=start, x=0.5, y=0.5, scale=1)`. Check the returned element's start and duration against the manifest; trim if Edits changed the length.
- Check layer order with `tracks`. Graphics go above the adjustment layer and above cut-outs, except where the plan wants text behind a subject. Fix with `moveToLayer`.
- Add each `via: "edits"` text with its `editsText` settings.
- `captureFrame` inside every graphic's time range (for a list, once per highlight). Confirm it is visible, readable, and in the right place.

### 5. Export

Follow the export recipe in the quirks file. Export to `~/Movies/vide/<run-name>/exports/<run-name>-vN.mp4`. Probe the file: 1080x1920, 30 fps, audio present, duration within a frame of `reelDuration`. If the first export ignored the path or settings, repeat as the quirks file says.

Set `exportPath` and `complete: true` in the build log.

## Outputs

- `vN/build-log.json`. Validate: `uv run python -m tools.validate build-log runs/<run-name>/vN/build-log.json`
- the export file
- `vN/motion-instances.json`, `vN/motion-manifest.json` (written by the motion-designer)

## Stop if

- A step would need `deleteProject`: ask first.
- The motion-designer fails: report its error; offer to build those graphics as Edits text instead, and wait for the answer.
- More than about a third of the shots end up in `deviations`: stop and tell the user, since the reel no longer matches the approved plan.
