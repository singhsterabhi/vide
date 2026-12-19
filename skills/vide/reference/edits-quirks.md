# Instagram Edits (MCP server `edits`): verified behaviour

Found by testing on 2026-11-21 and 2026-11-22 against Edits 456.0.0.34.107 (runs 01 to 10). The app updates weekly: when a call behaves differently from this file, trust what you observe, tell the user, and update this file.

**Check every result.** Some calls return `ok` without doing anything, or with a wrong duration. After every trim, move or music change, compare the returned start and duration with the plan. Re-issue once; if still wrong, record it under `deviations` in the build log.

## Session and project setup

- The tool set follows the screen: about 32 tools on home, about 285 in the editor. Editor tools are deferred: load them with ToolSearch `select:mcp__edits__<name>,...` before calling.
- `duplicateProject`, `exportMcomp` and `importMcomp` exist only on the home screen. Call `closeProject` first. A duplicate keeps every element id.
- An empty project is discarded when closed. Add one clip before closing or renaming.
- New projects are 1440x2560 at 60 fps. First step of every build: `setFrameRate 30`.
- Edits can only read and write under `~/Movies`.
- Never call `deleteProject` without asking the user. Never touch a project this run did not create or duplicate.

## Placing shots (empty project)

The main track is magnetic: clips sit end to end and every change ripples later clips. Work in timeline order.

For each shot, in order:

1. `seek` to the planned start of this shot (the current end of the timeline).
2. `addMedia(path)`. It inserts at the playhead; photos arrive 3 s long.
3. Videos: `trim` side `left` by the in-point. (A full-length clip cannot be slipped, so `slipClip` does not work here.)
4. `trim` side `right` by (clip length - in-point - planned duration); for photos by (3 - planned duration). Use the clip length Edits reports after the left trim: it is floored to a frame (24.4021 s shows as 24.4). Read the returned duration.

Calls sent in one block run in order, so one shot is one round trip: the two trims for shot N, then `seek` and `addMedia` for shot N+1. This placed 24 shots with every duration exact (run 12).

After all shots: `setTransforms` with `fitMode: "fill"` for every photo in one call (photos are letterboxed by default; `focusX`/`focusY` pick the crop), and `setVolume 0` on each video clip so only the music plays.

Photo zoom: `setTransformKeyframes(id, '[{"time":0,"scale":S,"x":0.5,"y":0.5},{"time":D,"scale":S*1.08,"x":0.5,"y":0.5}]')`, where S is the scale `setTransforms` returned and times are clip-relative.

Other ways to add a shot once a project has clips: `duplicate(placement=afterOriginal, rippleMainTrack=true)` on the previous clip, then `replaceElementMedia`. Replace keeps position and length but resets the source in-point to 0, so `slipClip` after it.

## Timing

- The timeline is on a 1/30 s grid. Round every planned time to a multiple of 0.0333 s first; other values snap (0.3833 became 0.4).
- Set main-track lengths with `trim right`, in timeline order.
- `seek` sent in the same block straight after a trim can fail with "playhead did not reach"; the next `addMedia` then inserts at the old playhead. Read the seek result before adding; seek again if it failed.
- A transform keyframe at exactly the clip length can be rejected as outside the clip; use a time slightly inside.
- One `trim` call once returned success with no change. Repeat it if the returned duration is unchanged.

## Music

- `addSongToComposition(audioAssetId)` adds a library song from its start at the playhead, sized to the video. `removeMusicTrack(id)` removes it.
- In run 15 the song landed at 0 s even with the playhead at 2.3 s. To start a song at time T on source point P: `slipClip` to P - T while it sits at 0, then `trim left` by T.
- `slipClip` moves the song to the wanted start point (for example the app's suggested highlight).
- Use the generic `trim` for music length. `trimMusicClip` reports success with a wrong duration. A long positive right-trim once gave the wrong length; check and trim again.
- Beat grid: `setBeatDensity extreme` then `beatMarkers` gives every beat with downbeat flags (medium gives one per bar). Use this grid, not librosa: librosa was half a beat off the Edits markers in run 09. Marker times are in timeline seconds for the song as placed, so place and slip the song first. The output is about 20 lines per beat and is only saved to a file when very large; a 40 s grid at `extreme` can land inline. Copy the saved file when there is one; otherwise record the first beat, the interval and the downbeat pattern.
- `setFade` sets the fade-out.
- The song shortens with the main track: after the last clip gets shorter, read the song's duration before trimming it, or the trim takes too much (run 16 v3).
- `replaceElementMedia` with a file shorter than the element shortens the element to the file length (spare frames included); trim right afterwards.
- The trending tab has not been useful (unrelated regional songs). Use `searchMusic` with words from the brief.

## Landscape and matching a song to a reference (run 16)

- `setCanvas(aspect="16:9", frameRate=30)` gives a landscape canvas; export with `resolution="1920x1080"`, `aspectRatio="sixteenByNine"` and the other settings as below.
- Edits' audio tools (`audioOnsets`, `audioLevels`) refuse licensed songs ("no readable source file"), but an export contains the song. To find where a reference's sound sits in a library song: place the song, `slipClip` through it in steps shorter than the timeline, export each window, and run `uv run python -m tools.audio_match <reference> <export>`. Treat flat scores (all windows alike) as no match; the reference may be pitch-shifted or edited, so confirm with a second window and check later sections separately. The first exports after adding a song can come out with no audio stream: probe and export again.
- Edits can drop one frame from a short clip on import. For frame-exact clips made outside Edits, add 3 spare frames to each file and `trim right` to the planned length.
- `seek` past the end clamps to the end, so `seek 999` then `addMedia` appends a clip. `addMedia` in the middle of the main track ripples overlays and lengthens the song.

## Timing lyric words to a licensed song (run 16 v2)

- Licensed songs cannot be transcribed or measured in place, but an export can: in a scratch project, `addMedia` the export and `transcribeClip(id, language "en", mergeSplitWords true, background false)`. It returns words with timeline times.
- Transcripts of a whole song are unreliable after the first line (timestamps squeezed, chants misheard, soft lines dropped). Cut overlapping 4 to 9 s pieces with ffmpeg, append each (`seek 999`, `addMedia`) and transcribe each; trust times that agree between pieces.
- `processAudio(id, chain '[{"type":"isolation"}]', mode "add")` adds a vocals-only copy of a clip. Its file lives in the app container (not readable; `audioLevels` and `findPauses` refuse it), so export the scratch project and measure that file's level: loud = sung, quiet = music only. This finds the stretches with no singing reliably; it is too faint for single words in soft passages.
- Songs repeat lines on a fixed period (here 4 beats = 1.56 s). Use it to place words the transcript missed, and to reject transcript times that break it.
- See-through lyric words cannot be an overlay; draw them into the main clips outside Edits and `replaceElementMedia` (length and position are kept; the in-point resets to 0, which suits clips that start at the shot's first frame).

## Audio files and generated voice (run 15)

- `addMedia(path, audioKind="music")` adds an audio file from `~/Movies` on an audio track at the playhead, at the file's own length. Use this when the audio is not a library song.
- `applyTextToSpeech(textId, voice)` attaches speech to a text element (28 voices, listed in the tool). `setTextVisibility(textId, false)` hides the text and keeps the speech (`audioAudible: true`). The speech does not appear in `elements`: confirm it by running `tools.energy` on the export over a stretch where nothing else plays.
- `captureFrame` showed an adjustment-layer grade darker than the export did. Judge a grade on export frames.

## Text (Edits native)

- `addText`, then `setTextFont`, `setTextStyle`, `setTextPosition`, `setTextAnimation`. Catalogue fonts such as `FilsonSoftHeavy` apply without installing.
- `trim left` on a text moves its start and also pushes its end later by the same amount. Follow with `trim right`.
- A negative `trim right` on a text whose new end reaches the composition end sets duration to old end + |delta|. Fix with a positive right trim.
- `slideInLeft` and `slideInRight` left texts shifted off position. `fadeIn`, `fligPop`, `fligStamp`, `bounceIn`, `fligLanding`, `fligZoomBounce` and `fligFloatWord` kept position.
- Moving highlight made in Edits: one white text per item for the whole section plus a coloured copy on a higher layer for its time span. Prefer the Remotion `RunningList` instead.

## Overlays, cut-outs and layers

- `addOverlay(path, startSeconds, x, y, scale)` keeps transparency for ProRes 4444 `.mov` and for PNG. Remotion graphics go in at `x 0.5, y 0.5, scale 1`.
- Layer order is track order. A newly added overlay can land below earlier overlays. After adding, check `tracks` and use `moveToLayer` so graphics sit above cut-outs and adjustment layers as the plan intends. Confirm with `captureFrame`.
- Overlays ripple with the main clip they start over, and are deleted with it. Add overlays and text after all shots are placed and trimmed.
- `addStickerFromCutout` fails (GraphQL "execution error") on 4K sources and on photos. Make a 1080x1920 ffmpeg copy first (at least as long as the shot plus the pre-cut overlap), for photos a short still video:
  `ffmpeg -ss <in> -i <src> -t <dur> -vf scale=1080:1920 -an -c:v libx264 -pix_fmt yuv420p -crf 16 <out>.mp4`
  then `replaceElementMedia` and cut out.
- `addStickerFromCutout` picks its own subject and often the wrong one (run 15: a passer-by instead of the corn roaster, a roof corner, a man's head instead of the dreamcatcher). It was right only for a full-figure portrait. Check every cutout on a frame with the source clip graded dark (`setColorGrade` exposure -2, saturation 0).
- `trackObject(id, prompt, sampleEvery, saveMasks)` (SAM 3) finds a named object and returns its box per frame, but the saved masks live in the app container (not readable from the shell) and `applySubjectEffect` rejects that folder ("missingStoreFile"). Use the boxes only.
- Cutout of a chosen object, outside Edits: crop the frame to the object's box, run macOS Vision's foreground mask on the crop (`tools/swift/subject_mask.swift`, build with `swiftc -O`), put the mask back in the full frame, write a transparent ProRes 4444 clip and `addOverlay` it. Clean on single frames for corn roaster with flame, dreamcatcher, tree, sweets tray (run 15).
- Silhouette pre-cut transition: `slipClip` the shot back by the overlap, `addStickerFromCutout`, trim the cut-out to the overlap, `move` it before the cut, slip the shot forward again. White silhouette grade via `setColorGrade`: exposure 2; brightness, shadows, blacks, highlights, whites 1; saturation 0; contrast -1. Then `setVolume 0` on the cut-out.
- Text behind the subject: `duplicate` the cut-out (`newTrackSameTime`) and keep the copy above the text.
- A cut-out needs the same `setTransform` as its source.

## Transitions and grade

- `addTransition(fromId, toId, filterId, durationSeconds)`; omit `toId` for a fade at the end. Ids are `transition_<name>`, from `listTransitionsCatalog` (51 entries; used so far: zoom_in, ripple, quick_pan, pan_left, light_wipe, flare, shake_zoom, zoom_bounce, dissolve, fade).
- A boundary with a transition is not a hard cut; `check_cuts.py` will not report it.
- One `addAdjustmentLayer` spans the reel; `setColorGrade` on it grades everything below. Run 10 used saturation 1.3, vibrance 0.35, contrast 0.15, temperature 8, highlights -0.25.

## Export

Call `setExportSettings` with all of these; a partial call is accepted but `export` then fails with "incomplete preset row":

`resolution="1080x1920"`, `frameRate=30`, `resolutionType="HD"`, `aspectRatio="nineBySixteen"`, `quality="High"`, `dynamicRange="SDR"`

Then `saveProject`, `export(path under ~/Movies)`, and poll `exportStatus`. With licensed music the first export has ignored the path and settings (it went to `~/Movies/Edits/Exports/` at 1440x2560): check the reported path and probe the file; if wrong, call `setExportSettings` and `export` again.

Verify with ffprobe: 1080x1920, 30 fps, an audio stream.

A project made with `duplicateProject` can come up with a 60 fps canvas (run 15 v4) and then exports at 60 fps whatever `setExportSettings` says. Check `getCanvas` after opening a duplicate and `setCanvas(frameRate=30)`; element times do not change. If `setCanvas` keeps failing with "an earlier edit is still settling" right after opening, `setFrameRate 30` works (run 16 v4).

Pop-in effect (run 15 v4): make each cutout with `tools/popin.py` (10 frames ending at the shot's in-point), `addOverlay` at cut minus 0.3333 s, x 0.5, y 0.5, scale 1; the cut itself stays hard. New overlays land above the adjustment layer: give each the grade values with `setColorGrade`, and re-add the title graphic last so it stays on top. A large pop-in appearing reads as a hard cut in `check_cuts.py`.

## Inspection

- `captureFrame(atSeconds | times)` renders exact composition frames. Use it after every group of changes.
- `elements` lists everything with ids and times; `tracks` gives layer order.
- `detectShots` gave false cuts on flashes; `describeClip` returns keyword labels and a score, not sentences. Prefer `reelsort` and contact sheets.
- Claude cannot hear audio or watch playback. Say so in every report.

## Speed, long songs and misplaced inserts (run 18)

- `setSpeed(id, 12)` makes a time-lapse; the clip's timeline length divides by 12. After that, `trim` deltas are in **source** seconds: to cut a 12x clip from 9.43 s to 1.7 s on the timeline, trim right by (9.43 - 1.7) x 12.
- A library song arrives at most 90 s long. Stretching it with a negative `trim right` gave 213 s on the timeline but every export came out with no song (no audio stream at all once the clip sound was muted). Exports of a 37 s timeline worked. To measure a song, slip it through 37 s windows.
- `addMedia` after `seek 999` inserted mid-timeline twice: once when the seek failed, once when it reported success. Check the returned `startTime` of the next trim; if it is wrong, `reorderClip(id, position)` moves the clip to its place without disturbing trims. Seeking to the exact end time (not 999) worked every time after that.
- `setFade` on a video clip fades only from its end (`fadeOut` counts back from the clip end), so a clip's sound cannot be faded out early without splitting the clip.
- A song's suggested highlight can be its climax. Before planning a calm-to-loud reel, export a window from earlier in the song and measure loudness per second.
