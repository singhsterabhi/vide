# Stage 2: analyse

Break down the references and catalogue the footage. The plan stage works only from these files, so they need to be concrete.

## Inputs

`brief.json`.

## Do

### References (helper agents, in parallel)

If `brief.references` is empty, skip this part. Otherwise start one `reference-analyst` agent per entry in `brief.references`, all in one message so they run together. Give each:

- `videoPath`: the reference's path from the brief
- `slug`: its slug from the brief
- `outDir`: `<run folder>/references` (absolute path)

`run_state` names the missing analysis in `reason`; on a resume, start agents only for references that lack a valid file.

### Footage (this session, while the agents run)

Footage is analysed once and kept in the asset library (`library/` at the project root), keyed by each file's content, so a renamed or copied file is still recognised. Start there:

```
uv run python -m tools.library scan <footage folder>
```

It lists the files the library already knows and the new ones. **Do not re-analyse known files.** If none are new, go straight to step 6. Otherwise do steps 1 to 5 for the new files only, writing `footage.new.json` in the run folder (same format as `footage.json`, new files only).

1. List the new files. For each file get duration and resolution with `ffprobe` (`durationSeconds` is null for photos).
2. Videos: run `uv run reelsort scenes <footage folder> --min-shot 0.5` then `uv run reelsort quality <footage folder>` (they cover the whole folder; read the results for the new files only). Results are in `<footage folder>/.reelsort/manifest.json`. Shots marked `drop` stay out unless the footage is too thin without them.
3. Make one contact sheet per clip with `tools/sheet.py` (a frame every second or so; more for long clips), write them to `<run folder>/footage-sheets/`, and read them. For long clips with several usable moments, list each moment as its own segment.
4. Photos: one segment each with `start: 0, end: 0`. Look at each photo.
5. Write `footage.new.json` (new files only). For each segment give:
   - `id`: `<file stem>-s<n>` for video segments, `<file stem>-p` for photos (a photo and a clip can share a stem)
   - `shotType`, `movement`, `content` (what is in frame, concretely)
   - `quality` 0 to 1, from sharpness and exposure
   - `hookScore` 0 to 1: how many of the five hook criteria in `reference/travel-rules.md` it meets, divided by five
   - `notes`: anything a planner should know (shaky start, anything that does not fit a field below)
   - Also fill, because later reels reuse this analysis: `direction` (which way the subject or camera moves), `faces` (a face is visible), `textSpace` (where text can sit), `colours` (dominant colours), `hookCriteria` (which of the five hook criteria it meets), `moments` (times of the best moments in a long segment). A thorough first pass here saves every later run from opening the footage. Leave `basis` unset (it means measured, not confirmed by the user).
6. Store the new analysis and build the run's catalogue from the library:
   ```
   uv run python -m tools.library ingest-footage runs/<run-name>/footage.new.json --run <run-name> --sheets runs/<run-name>/footage-sheets
   uv run python -m tools.library catalogue <footage folder> runs/<run-name>/footage.json
   ```
   `catalogue` names any file still missing from the library and writes nothing; analyse those and ingest again.
7. Read the open flags on the known files' entries (`flags` in `library/footage/<fingerprint>.json`; `scan` gives the fingerprints). Each is a doubt a past run raised: check that shot's sheet before relying on its description.
8. The library holds facts. `hookScore` and `notes` in the run's `footage.json` may be adjusted for this reel's brief (for example a shot that suits this reel's opening text): edit the run's file only, from the stored descriptions and sheets (`library/sheets/<fingerprint>.jpg`), without re-opening the footage. If a stored description turns out to be wrong, correct it in `footage.new.json` form and ingest with `--replace`.

### Style summary

When the agents are back, read their analysis files and write `style.md`, at most one page:

- **In common:** what the references share (pacing, structure, text system, effects).
- **Borrow:** the specific things this reel will take, each tied to something in the brief's style description.
- **Do not copy:** content, wording and anything specific to the reference's subject.
- **Gaps:** things the references do that this footage or toolset cannot support, and the substitute.

With one reference, "in common" is simply its signature.

How much goes under **Borrow** depends on `brief.referenceMode`:

- `close`: structure, pacing pattern, text system and transition habits, as far as the footage allows.
- `loose`: the feel only: tempo range, how much text and what mood it has, what kind of transitions. Structure comes from the footage and the description.
- A reference with `use` set contributes only those aspects; say which reference each borrowed item comes from.

With no references, `style.md` has different headings: **From the description** (what the user's words ask for), **From the footage** (what the material suggests: a natural order, chapters, a strong subject), **Defaults** (what the travel rules and the motion catalogue supply for everything else), **Gaps**.

Add a last section in every case, **Open decisions**: each choice you made above that the user did not make, one line each with what it rests on. The questions stage turns these into questions.

## Outputs

- `references/<slug>.analysis.json` for every reference. Validate each: `uv run python -m tools.validate reference-analysis <file>`
- `footage.json`. Validate: `uv run python -m tools.validate footage runs/<run-name>/footage.json`
- `style.md`

## Stop if

- No usable footage remains after the quality pass: tell the user what was dropped and why, and wait.
- An agent could not read its video: report the path and error, and wait.
