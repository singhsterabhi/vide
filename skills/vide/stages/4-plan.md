# Stage 4: plan

Write the full script for the reel, timed to the chosen song. The build stage follows `reel-plan.json` literally and the user reviews `reel-plan.md`, so both must say the same thing and leave nothing to be decided later.

## Inputs

`brief.json`, `decisions.json`, `footage.json`, `style.md`, the reference analyses (if any), `shortlist.md`, `picks.json`, and the chosen song's `beats-<song-slug>.raw.json`. Read `reference/travel-rules.md` and `reference/motion-catalog.md`.

## Do

### 0. Decisions

Read every entry in `decisions.json`. Each `answer` is binding: the plan does what it says, whether the user gave it or accepted a default. Do not re-decide anything listed there, and do not ask again. If an answer cannot be carried out with this footage, do the nearest thing and say so at the top of `openQuestions`.

### 1. Beat grid

Read the beat times from `picks.song.beatsFile`; copy the song's `audioAssetId`, `title`, `artist`, `bpm`, `startSeconds` and `beatsFile` from `picks.json` into the plan's `music`. Round every time to the 1/30 s grid (multiples of 0.0333). Then read the song's structure in reel time: `uv run python -m tools.library song <audioAssetId> <startSeconds> <targetSeconds + 5>`. Use `sections` to place text (lyric words over sung parts, titles over instrumental parts), `words` for lyric timing, and `cleanEnds` for the end: choose the reel's end at a clean end (a line has finished and the next has not started) near `brief.targetSeconds`, on or just after a strong beat where possible, with a song fade-out; with no measured clean end, end on a strong beat. That is `reelDuration`. After writing the plan, run `uv run python -m tools.library unconfirmed runs/<run-name>` and put its lines into `openQuestions` as one item headed "From the asset library, not confirmed by you" (flags first: they are known doubts). These are the stored facts this plan relies on that nobody has heard or watched.

With no song (`picks.song` is null): set the plan's `music` to null, copy `picks.grid` to the plan's `grid`, and use multiples of `grid.intervalSeconds` wherever this file says "beat". Set `clipAudio` to `keep` when `brief.music.source` is `original`, otherwise `mute`.

### 2. Structure

What the structure comes from depends on `brief.referenceMode`:

- `close`: lay the reference's structure over the grid: hook, body sections, ending. Keep the proportions and the rhythm pattern (which shots are one beat, which hold longer, where the pace changes), not the exact times.
- `loose`: build the structure from the footage and the description (the natural order of the trip, chapters, a build to the best shot). Take only the reference's general pace and feel.
- `none`: as `loose`, with pace from `decisions.json` and the travel rules.

With several references, take each aspect from the reference whose `use` names it; where none is named, use what they have in common.

If a reference analysis has `audio.sections` and `audio.drops`, note where its pace changes sit relative to them (for example the fast burst starting on the drop). The chosen song's loudness is not measured, so place this reel's pace changes on its downbeats and say in `openQuestions` that the drop position was not checked.

### 3. Shots

Fill the grid from `footage.json`:

- Shot 1 is the picked hook. Every shot starts and ends on a beat; `beats` is its length in beats.
- Vary shot length the way the reference does (in `loose` or `none` mode: by content, longer for shots that need reading, shorter for details). Do not make every body shot the same length.
- Alternate wide, close and detail. Match direction of motion across cuts where the footage allows.
- End on the most satisfying shot or one that loops back to the hook, and hold it longer.
- `inPoint` is where in the source the shot starts. Choose it so the best moment of the segment lands inside the shot.
- Use each segment once unless the footage is thin. Honour `brief.feature` and `brief.avoid`.
- `transitionIn` is null for a hard cut. Use transitions as `decisions.json` says (by default where the reference does: section changes, accents), with ids from `reference/edits-quirks.md`, and set `transitionSeconds` (default 0.4; keep it shorter than half the shorter neighbouring shot). For a hard cut `transitionSeconds` is null or absent.

### 4. Text and graphics

Design the text system from the text answers in `decisions.json`, the reference's `text` and `signature` where a reference is used for text, and the user's words from `brief.text` (or your proposal when it is `"propose"`).

- Use a Remotion component (`via: "remotion"`) for anything that animates or carries the style: title, list, label, beat words, outro. Give complete `props` as in `reference/motion-catalog.md`, with inner times relative to the graphic's `start` and on beats.
- When the style calls for something no catalogue component makes (a route map, a 3D object, an illustrated doodle that moves, a new kind of transition), plan a **custom graphic**: `via: "remotion"`, a new CamelCase `component` name, and a `content` that describes the look, the motion and the timing in enough detail to build from. See "Custom graphics" in the catalogue for what is possible (SVG drawing and morphing, Three.js 3D). Each one costs build time and is unproven until rendered, so use at most two or three per reel and say in `openQuestions` that they are new.
- Use Edits text (`via: "edits"`) only for a plain caption, with `editsText` filled.
- Each graphic's `id` is short, lower-case, with dashes; it becomes a file name.
- Keep everything out of the bottom fifth and the right 10%.
- Check legibility against the shots under each graphic: note any bright or busy shot in `openQuestions` or move the graphic.

### 5. Effects

- `cutouts`: shots that get a subject cut-out, and the style (white silhouette pre-cut, text behind subject). Only where a clear subject exists.
- `grade`: the colour values for one adjustment layer, or null.
- `photoMoves`: a slow zoom or pan for each photo so stills do not sit frozen.

### 6. Rule check

One `ruleCheck` entry per rule in `reference/travel-rules.md`: length, safe zones, hook criteria, shot-type alternation, motion matching, shot length, ending. `pass` true or false, with a reason that names shots. Report fails honestly; a fail does not block the plan.

### 7. Write both files

`vN/reel-plan.json` (schema `reel-plan`) with `version: N` and `approved: false`. N comes from `run_state`.

`vN/reel-plan.md`, for the user, in this order:

1. **Concept**: a paragraph, plus length and shot count.
2. **Hook**: the shot, why it works, the opening text.
3. **Music**: title, artist, bpm, start point, fade. With no song: say so, give the cut grid, and say whether the clips' own sound is kept.
3a. **Decisions**: a short table of every entry in `decisions.json`: the question, the answer, and whether the user chose it or it is a default.
4. **Shot table**: `#`, time, beats, source, shot type, what is in it, purpose, transition in.
5. **Text and graphics table**: what it says, when, where, how it moves, made with.
6. **Effects**: cut-outs, grade, photo moves.
7. **Rule check**: a table of pass and fail with reasons.
8. **Open questions and risks**: what you are unsure of, what you could not check.

Write the markdown from the JSON, not separately, so they cannot disagree.

## Outputs

Validate: `uv run python -m tools.validate reel-plan runs/<run-name>/vN/reel-plan.json`

Also check by hand: shot times are continuous from 0 to `reelDuration` with no gaps or overlaps; every graphic ends at or before `reelDuration`; every `segmentId` exists in `footage.json`.

## Stop if

The footage cannot fill the target length without repeating shots more than the user would accept: write the plan at the length the footage supports, and say so at the top of the open questions.
