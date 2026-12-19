# Revise a built reel

`/vide runs/NN-name revise "<what to change>"`. For changes after the user has watched a version. The earlier version and its Edits project stay untouched.

## Inputs

The loop sends you here twice: when the user asks for a revision (part 1), and when `run_state` reports `build` at a version of 2 or higher (part 2).

The latest finished version `vN` (`reel-plan.json`, `build-log.json`, `motion-manifest.json`) and the user's change request. `run_state` should report `done`; if it reports an earlier stage, finish that first.

## Do

### 1. New plan version

1. Copy `vN/reel-plan.json` to `vN+1/reel-plan.json`. Set `version: N+1` and `approved: false`. Then start the live run page again in the background (`uv run python -m tools.companion runs/<run-name> --open`): with `vN+1/` in place the run is no longer done, so the page follows the revision and closes again when it is verified.
2. Apply the requested change to the copy, and only that change plus what it forces (a longer shot moves every later time; a removed shot may leave a graphic without its section).
3. Regenerate `vN+1/reel-plan.md`, with a short **Changes from vN** section at the top listing each changed shot, graphic or setting.
4. Validate, then go through the normal loop: `run_state` now reports `review` at version N+1. Show the user the changes list and wait for approval, as in `stages/5-review.md`.

A change of song re-times the whole reel. Treat it as a new plan on the new beat grid (fetch the grid as in stage 3) and say that almost everything will be rebuilt.

### 2. Patch build (after approval)

Read `reference/edits-quirks.md` first.

1. `closeProject` if one is open. `duplicateProject` on the `vN` project (ids are kept in the copy), `renameProject` to `REEL <run-name> vN+1`, and open it.
2. Copy `vN/build-log.json` to `vN+1/build-log.json` with the new `projectId` and `projectName`, `complete: false`, `exportPath: null`, `deviations: []`. If `vN+1/build-log.json` already exists with `complete: false`, an earlier patch was interrupted: leave that duplicate project alone, make a fresh duplicate of the `vN` project named `REEL <run-name> vN+1 b`, and start the patch again.
3. Compare the two plans and apply only the differences, using element ids from the build log:
   - **Shot swapped:** `replaceElementMedia`, then `slipClip` to the in-point, `setTransform fitMode=fill`, and `setVolume 0` (a clip that replaces a photo arrives with its audio on).
   - **Shot length changed:** `trim right`; later shots ripple. Overlays that start over later shots move with them; overlays that should not move need a `move` back. Re-check every graphic's start afterwards.
   - **Shot added or removed:** `duplicate(afterOriginal, rippleMainTrack=true)` plus replace, or select and `delete`. Remember that deleting a main clip deletes overlays that start over it; re-add them.
   - **Graphic changed:** start the `motion-designer` with `planPath` set to the new plan, `outDir` `~/Movies/vide/<run-name>/motion/vN+1`, and `only` set to the changed ids. It writes a manifest in `outDir` for just those ids. Delete the old overlay element, `addOverlay` the new file, fix its layer. A request for bigger or smaller text is a change to the graphic's `scale` prop.
   - **Graphic unchanged:** leave its element as is. You write `vN+1/motion-manifest.json` yourself: the unchanged entries from `vN` plus the re-rendered entries from the new `outDir` manifest.
   - **Grade, transition, text setting:** set it on the existing element.
4. Update the new build log after each change. `captureFrame` around everything you touched.
5. Export to `~/Movies/vide/<run-name>/exports/<run-name>-vN+1.mp4` and set `complete: true`.

Then the loop continues to `verify` for version N+1.

## Keeping the library current (required in every revision)

A revision reuses the run's `footage.json` and graded clips; it does not re-analyse footage. But the user's feedback is the only source of confirmed facts, so before writing the new plan version:

1. **Corrections go to the library, not just this reel.** For each lyric word, line or timing the user corrects: `uv run python -m tools.library correct-word <audioAssetId> --at <reel s> --start <startSeconds> --text <WORD> [--new-at <reel s>] --run "<run-name> vN+1" --reason "<their words>"`. For a shot description they correct (wrong direction, wrong place, a face that is not there): `correct-segment <file> <segmentId> --set field=value --run ... --reason ...`. A new measurement (a line end, a section) goes in with `ingest-song <file> --run ...`. Each change keeps the old value in `library/history/`; `undo` restores it.
2. **What they watched and did not object to becomes confirmed.** Only when the user says they watched (and, for the song, listened to) version N: after the corrections, `uv run python -m tools.library confirm runs/<run-name>` marks the lyrics and shot descriptions version N used as confirmed (flagged items are skipped). Use `--only song` or `--only footage` if they only listened or only watched. Do not confirm from silence or from a plan approval.
3. **A doubt that is not settled is flagged:** `flag songs|footage <key> --note ... --run ...`. When the user settles it the other way (the stored fact was right), `clear-flag ... --reason "<their words>"`.

After the new plan is written, `uv run python -m tools.library check-plan runs/<run-name>` must print that the plan's lyric words agree with the library. A difference means a correction was made in the plan but not stored, or the plan departs from the song; fix whichever it is.

## Stop if

- The change is large enough that patching is riskier than rebuilding (new song, most shots changed): tell the user you will rebuild in a fresh project instead, and do that through `stages/6-build.md` for the new version.
- The request is unclear about which shot or text it means: ask, showing the relevant rows of the plan.
