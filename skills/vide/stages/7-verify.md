# Stage 7: verify and record

Check the export against the plan, record the run, and report honestly.

## Inputs

`vN/reel-plan.json`, `vN/build-log.json`, the export file, the beats file.

## Do

### Checks

1. **Format:** `ffprobe` the export. Pass: 1080x1920, 30 fps, an audio stream, duration within one frame of `reelDuration`.
2. **Contact sheet:** `uv run python tools/sheet.py <export> runs/<run-name>/vN/sheet.jpg <times>` with one time in the middle of every shot. Read it. Pass: every shot is the planned one, in order.
3. **Graphics:** for every graphic, one frame from the export inside its time range (for a list, one per highlight), on a second sheet `vN/sheet-graphics.jpg`. Pass: visible, readable, positioned as planned, clear of the bottom fifth and right 10%.
4. **Cuts on beats:** `uv run python tools/check_cuts.py <export> <t1,t2,...>`, where the list is the plan's hard-cut times (the `start` of every shot after the first whose `transitionIn` is null), comma-separated. It prints the detected cuts and, for each planned time, the nearest detected cut and its offset. Pass: every offset is within 0.1 s. The detector misses cuts between similar frames and can report flashes or cut-outs as cuts, so for any miss look at the frames either side on the contact sheet before calling it a fail. Separately confirm from the plan that every shot start is one of the beat times in the beats file (with no song: a multiple of `grid.intervalSeconds`).
5. **Safe zones:** `uv run python -m tools.safezone` on the motion stills (already run by the motion-designer; run again and record the result).
6. **Likeness:** `uv run python -m tools.likeness runs/<run-name> --write`. It compares the plan's pace, text coverage and transition count with the references and saves `vN/likeness.json`. Record it as a check named `likeness` whose `detail` lists each row. In `close` mode a `differs` row is a finding to report with the reason (usually something the user asked for, or footage the reference style needs and this run lacks); it is not a build failure, so `pass` stays true unless a row differs for no reason you can name. In `loose` and `none` mode it is information only. Either way it measures structure, not look or feel: say so.

7. **Library cross-checks** (whenever the plan uses facts from the asset library; they catch stored mistakes before they spread to later reels):
   - **Lyrics against the plan:** `uv run python -m tools.library check-plan runs/<run-name>`. Pass: it reports agreement.
   - **Lyrics against the export:** when the plan shows lyric words, transcribe the export as in "Timing lyric words to a licensed song" in `reference/edits-quirks.md` (scratch project, overlapping 4 to 9 s pieces). Save the results as `vN/transcript.raw.json` in the form `{"pieces": [{"offset": <reel s where the piece starts>, "raw": <transcribeClip result>}]}`, then `uv run python -m tools.library crosscheck-song runs/<run-name> runs/<run-name>/vN/transcript.raw.json`. It stores the check on the song and flags unconfirmed words the transcript hears as a different word. Song transcripts are unreliable, so a mismatch is a question for the user, not a fail and not a reason to change anything yourself. Record matched / total and list the flags.
   - **Shot descriptions against the picture:** `uv run python -m tools.library shot-sheet runs/<run-name> <export> runs/<run-name>/vN/sheet-library.jpg` puts one frame per segment over its stored description. Read it. For a description that is plainly wrong (not just outside the crop), `uv run python -m tools.library flag footage <file> --segment <id> --note "..." --run "<run-name> vN"`.
   Then `uv run python -m tools.library unconfirmed runs/<run-name>`; the report lists its flags and what to listen or look for.

### Record

Write `vN/verify.json`:

```json
{
  "exportPath": "...",
  "checks": [{"name": "format", "pass": true, "detail": "1080x1920, 30 fps, aac, 30.83 s"}],
  "notChecked": ["audio and how the song fits", "playback smoothness"],
  "deviations": ["copied from the build log"]
}
```

Write or update `run.md` in the run folder, following the convention at the top of `TRACKER.md`: date, goal, status, project name and id, export path, structure, music, what was done, findings (anything new about Edits or the framework), known gaps, files. For a revision, add a section for the new version instead of rewriting the old one.

Add or update the run's row in `TRACKER.md`, and add the Edits project to its projects table.

If you learned something new about Edits that the quirks file does not say, add it to `reference/edits-quirks.md`.

### Report to the user

Lead with the export path and its length. Then: what is in the reel, each check and its result, the likeness table in plain words, the asset-library items to check (flags first, then unconfirmed lyric lines with their times; shot descriptions as a count), and that telling you what they watched and what was right is what marks those facts confirmed for later reels, every deviation from the approved plan, and what you could not check (always audio and playback). End by saying they can ask for changes with `/vide runs/<run-name> revise "<change>"`.

## Outputs

`vN/verify.json`, `vN/likeness.json`, `vN/sheet.jpg`, `vN/sheet-graphics.jpg`, `run.md`, the `TRACKER.md` row.

## Stop if

A check fails in a way a small fix would cure (a graphic on the wrong layer, a shot one frame off): fix it in Edits, update the build log, export again, and re-run the checks once. If it still fails, report it as a known gap; do not loop.
