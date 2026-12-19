# Stage 3: shortlist and pick

Shot times depend on the song, so the user picks the hook and the song before the timed plan is written. This stage covers both `shortlist` and `pick`.

## Inputs

`brief.json`, `decisions.json`, `footage.json`, `style.md`, the reference analyses (if any). Read `reference/edits-quirks.md` before touching Edits.

## Do (stage `shortlist`)

### Hooks

From `footage.json`, choose three hook candidates that each meet at least two of the five hook criteria in `reference/travel-rules.md`. Make them different in kind (for example one with movement, one with scale, one that raises a question), not three takes of the same shot. Remember the brief's note: the prettiest shot is usually the ending, not the hook.

### Songs

If `brief.music.source` is `original` or `none` there is no song: skip steps 2 and 3, still create the project as in step 1 (the build needs it), and write **Songs: none** in `shortlist.md` with the cut grid instead (see the pick stage).

1. Open Edits work for this run: `appState`; if a project is open that is not this run's, `closeProject`. Check `projects` for one already named `REEL <run-name>` (an earlier, interrupted shortlist) and `openProject` it instead of making a second. Otherwise `newProject`, `setFrameRate 30`, and `renameProject` to `REEL <run-name>`. Note the project id.
   A song is sized to the video, so the timeline must be at least `targetSeconds` long or the beat grid stops early: `addMedia` footage clips as placeholders until the timeline is longer than `targetSeconds` plus 5 s (`elements` shows the total). They are removed at the start of the build.
2. Find candidates with `searchMusic`, using the brief's `music` fields, the music answers in `decisions.json`, and the reference's mood and tempo where a reference is used for pacing or music. If the brief names a song, search for it and make it candidate 1. Aim for a tempo close to the reference's bpm so the cut rhythm carries over; with no reference, or in `loose` mode, pick tempos that suit the pace chosen in `decisions.json` and offer some range.
3. Before reading a grid in Edits, check the library: `uv run python -m tools.library beats <audioAssetId> <startSeconds> <targetSeconds + 5> runs/<run-name>/beats-<song-slug>.raw.json`. If it writes the file, that song needs no Edits work at this step (say so in `shortlist.md`). For the others, as follows.
   For each remaining candidate: `seek 0` (the song lands at the playhead), `addSongToComposition`, `slipClip` to the app's suggested highlight if one is given, `setBeatDensity extreme`, `beatMarkers`. Save the untouched output as `beats-<song-slug>.raw.json` (slug: the title in lower case, letters and digits, dashes for everything else). Check the last marker is past `targetSeconds`; if not, the timeline is too short. Note the start point you slipped to. Work out bpm from the median beat interval. Store it: `uv run python -m tools.library ingest-beats runs/<run-name>/beats-<song-slug>.raw.json --id <audioAssetId> --start <startSeconds> --title ... --artist ... --bpm ...`. Then `removeMusicTrack` before the next one.
4. `saveProject`. Leave the project open or closed; the build stage finds it by id.

### Write `shortlist.md`

- **Concept:** two or three sentences on the reel's story.
- **Hooks:** numbered 1 to 3. For each: segment id and file, what is in the shot, which criteria it meets, the opening text it would carry, and one line on what kind of opening it makes.
- **Songs:** numbered 1 to 3. For each: title, artist, `audioAssetId`, bpm, start point, how it relates to the reference's tempo and the brief's mood. Say plainly that you cannot hear them.
- **Project:** the Edits project name and id.
- Your recommendation for each, with the reason, clearly marked as a suggestion.

## Do (stage `pick`)

Show the user the shortlist (the hooks and songs, not just the file path) and ask them to choose one of each with `AskUserQuestion`. Put your recommended option first and label it. They may answer with something else: a different segment, or a song by name. For a named song, search for it, fetch its beat grid as above, and use it.

Write `picks.json`:

```json
{"hook": 2, "song": {"audioAssetId": "...", "title": "...", "artist": "...", "startSeconds": 60.5, "bpm": 107, "beatsFile": "beats-<song-slug>.raw.json"}}
```

With no song, ask only for the hook and write `{"hook": 2, "song": null, "grid": {"intervalSeconds": 0.5}}`. The interval is the cut grid the plan uses in place of beats: take it from the pace answer in `decisions.json` (a multiple of 1/30 s; 0.5 s is a sensible middle).

### Song structure (once per song, after the pick)

Measure the picked song's structure now, not when a problem shows up in a revision. First `uv run python -m tools.library song <audioAssetId> <startSeconds> <targetSeconds + 5>`: if `measured` already covers that range, skip this. Otherwise measure the range (recipe: "Timing lyric words to a licensed song" in `reference/edits-quirks.md`, in the shortlist project or a scratch project): sung and instrumental sections and the loud parts; each sung line's start and, where you can, its end; each word's time when it has lyrics. Write it in song seconds (reel time + `startSeconds`) as a `library-song` file (`schemas/library-song.schema.json`: `measured` says the range, method and `heard: false`) and store it with `uv run python -m tools.library ingest-song <file>`. Leave `end` null for a line end you did not measure. Give every word and line a `basis`: `estimated` when placed by reasoning (for example one line period before a measured line), `measured` when a tool found it. Never `confirmed`: only the user confirms. Store with `--run <run-name>`. If something stays doubtful (a word that could be either of two), store your best reading and add a flag: `uv run python -m tools.library flag songs <audioAssetId> --at <song seconds> --note "..." --run <run-name>`. For an instrumental song, sections are enough.

`startSeconds` is where in the song the reel starts (the slip you applied); `beatsFile` is relative to the run folder. `hook` is the number in `shortlist.md`. A song the user named that was not shortlisted is added to `shortlist.md` too. If the user chose a segment that was not shortlisted, add it to `shortlist.md` as one of the three (replacing the weakest) and use its number, so the plan can look it up.

## Outputs

- `shortlist.md`, `beats-<song-slug>.raw.json` per candidate
- `picks.json`. Validate: `uv run python -m tools.validate picks runs/<run-name>/picks.json`

## Stop if

- Stage `pick`: always. Wait for the user's choice; do not choose for them, even if they are away.
- Edits is not reachable or `searchMusic` returns nothing usable: say so and wait. Do not fall back to an audio file from disk or to librosa beats without asking.
