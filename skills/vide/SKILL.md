---
name: vide
description: Build an Instagram reel rough cut from reference reels, footage and a style description. Analyses the references, writes a timed plan for review, then builds it in Instagram Edits with Remotion motion graphics. Use when the user runs /vide, asks to make or plan a reel from references and footage, resume a reel run, or revise a built reel.
---

# vide

Takes a footage folder, a style description and, optionally, reference reels to a rough-cut reel (about 70% done; the user finishes it by hand). The work runs in stages. Each stage writes files into one run folder, `runs/NN-name/`, so a run can stop anywhere and resume.

Project root: the workspace, which is the folder Claude Code was started in. It holds the tools (`tools/`, `reelsort/`, `motion/`, `schemas/`) and the user's own data (`runs/`, `library/`, `TRACKER.md`). Run every command from there.

## Before anything else

1. Run `vide-setup --check`. If it prints `OK`, go on.
2. If it says the workspace is not set up or is out of date, run `vide-setup` (the first time takes several minutes: it installs the Python and Node packages). If it refuses because the folder holds other files, do not force it: tell the user to start Claude Code in an empty folder (for example `~/vide`), or ask whether to set up here and only then run `vide-setup --here`.
3. If it prints `MISSING PROGRAMS`, tell the user which ones and ask whether to install them with Homebrew. Only after a yes, run `vide-setup --install-missing`. If Homebrew itself or the Xcode command line tools are missing, the user has to install those: pass on the instruction it prints and stop.
4. Check that the `mcp__edits__*` tools are present. If not, tell the user that the Instagram Edits server is not connected (README, "Connect Instagram Edits") and stop before any stage that needs Edits.

## Invocation

- `/vide [references...] [footage folder] [style description]`: start a new run. References are optional: none, one or several.
- `/vide runs/NN-name`: resume that run.
- `/vide runs/NN-name revise "<what to change>"`: change a built reel. Read `stages/revise.md`.

## Rules that hold in every stage

These come from the user's brief (`reference/travel-rules.md`) and are not negotiable inside a run:

- Never call `deleteProject` without asking the user first.
- Work only in Edits projects this run created or duplicated. Never open or change any other project.
- Never publish, and never print, log or write the Edits access token.
- The user chooses the hook and the song. Shortlist; do not pick for them.
- Do not decide silently. Every choice the plan rests on that the user did not make goes through the questions stage: asked, or listed as a default they can overrule.
- Build nothing in Edits or Remotion until `reel-plan.json` has `"approved": true`, set only after the user says yes to that plan in the conversation. The one exception is the scratch project the shortlist stage uses to read song beats.
- Only this session calls `mcp__edits__*` tools. Helper agents never do: the Edits tool set follows whichever screen is open, and two drivers would collide.
- References are local files the user supplies. Do not download from Instagram.
- You cannot hear audio or watch playback. Check with frames and measurements, and say what was not checked in every report.

## The loop

1. Find the run folder. A new run has none yet: go straight to `stages/1-intake.md`, which creates it once the title is known (number = highest `runs/NN-*` folder number plus one).
2. Ask which stage is next:
   ```
   uv run python -m tools.run_state runs/NN-name
   ```
   It prints `{"stage", "version", "reason"}`. Trust it over your memory of the conversation: it reads the files.
3. Read the stage file for that stage and do what it says.
4. Validate what you wrote with the command the stage file gives. Fix until it prints `OK`.
5. Go back to step 2. Stop only where a stage file says to wait for the user, or at `done`.

### The live run page

Every run has a page in the user's browser that shows its progress: the brief, every clip and photo with its analysis, the questions, the shortlist, the plan, the build and the checks, and at the end the finished reel. Intake starts it (`stages/1-intake.md` step 4); a revision starts it again (`stages/revise.md`). Start it in the background and tell the user its address once:

```
uv run python -m tools.companion runs/<run-name> --open
```

It reads the run folder on every refresh, so nothing has to be sent to it: writing each stage's files as usual is what updates it. Starting it again for the same run (on a resume) only reopens the page. When `run_state` reports `done`, the page loads the exported reel, shows a thank-you screen, and the server exits by itself with code 0; do not stop it. Exit code 3 means it closed after 12 hours without progress: start it again if the run carries on.

| Stage | Read | Ends with |
|---|---|---|
| `intake` | `stages/1-intake.md` | `brief.json` |
| `analyze` | `stages/2-analyze.md` | `references/*.analysis.json`, `footage.json`, `style.md` |
| `questions` | `stages/2b-questions.md` | `decisions.json`, `brief.json` updated (waits for the user) |
| `shortlist`, `pick` | `stages/3-shortlist.md` | `shortlist.md`, `picks.json` (waits for the user) |
| `plan` | `stages/4-plan.md` | `vN/reel-plan.md`, `vN/reel-plan.json` |
| `review` | `stages/5-review.md` | plan approved (waits for the user) |
| `build` | `stages/6-build.md` (version 1) or `stages/revise.md` part 2 (version 2+) | `vN/build-log.json` complete, export file |
| `verify` | `stages/7-verify.md` | `vN/verify.json`, `run.md`, `TRACKER.md` row |
| `done` | nothing | report to the user |

`vN` is the version the tool reports. A first build is `v1`; each revision adds one.

## Run folder

```
runs/NN-name/
  brief.json
  references/<slug>.analysis.json  + sheets and *.raw.json
  footage.json
  style.md
  decisions.json
  shortlist.md
  beats-<song-slug>.raw.json
  picks.json
  v1/reel-plan.md, reel-plan.json
  v1/motion-instances.json, motion-manifest.json
  v1/build-log.json
  v1/verify.json
  run.md
```

Media lives outside the project, under `~/Movies/vide/<run-name>/` (`references/`, `footage/`, `motion/v1/`, `exports/`), because Edits can only read and write under `~/Movies`.

## Reference material

Read these when a stage file points to them, not all up front:

- `reference/edits-quirks.md`: verified Edits behaviour and recipes. Read before any Edits work.
- `reference/travel-rules.md`: the brief's reel rules, quoted.
- `reference/motion-catalog.md`: Remotion components and their props.
- `reference/question-bank.md`: what the questions stage asks, and when.
- `schemas/*.schema.json`: the format of every JSON file. Validate with `uv run python -m tools.validate <name> <file>`; names are `brief`, `reference-analysis`, `footage`, `decisions`, `picks`, `reel-plan`, `build-log`, `motion-instances`.

Helper agents (definitions in `${CLAUDE_PLUGIN_ROOT}/agents/`): `vide:reference-analyst` (one per reference reel) and `vide:motion-designer` (renders the graphics). If a named agent type is not available in the session, start a general-purpose agent and tell it to read and follow the agent file.

Asset library: `uv run python -m tools.library ...` keeps footage analysis (`library/footage/<fingerprint>.json`, sheets in `library/sheets/`) and song beats, sections, lines and words (`library/songs/<audioAssetId>.json`) across runs; see the module docstring for its commands. Validate entries with schema names `library-footage` and `library-song`. Every stored fact carries a `basis` (estimated, measured, confirmed); only the user's own words make a fact confirmed. User corrections always go to the library (`correct-word`, `correct-segment`), never only into the run.

Tools: `tools/sheet.py <video> <out.jpg> <times> [cols] [cell_w]` makes a contact sheet; `tools/check_cuts.py <video> <t1,t2,...>` compares detected hard cuts with a comma-separated list of planned cut times; `uv run python -m tools.safezone <png>...` checks graphic stills; `uv run python -m tools.energy <video>` measures loudness over time; `uv run python -m tools.motion <video> <cuts>` measures camera movement per shot; `uv run python -m tools.likeness <run_dir>` compares the plan with the references; `uv run python -m tools.audio_match <reference> <long audio or video>` finds where a reference's sound sits in a longer recording; `uv run python -m tools.gallery` renders a preview clip of every motion component into `motion/gallery/`; `uv run python -m tools.companion [run_dir] --open` serves the live run page (above), where the user also answers the questions and browses that gallery, and `uv run python -m tools.companion wait <run_dir>` waits until they send the questions (see `stages/2b-questions.md`).

## When something does not fit

If a stage cannot be done as written (a tool is missing, Edits behaves differently, the footage cannot support the plan), do not improvise silently. Do the closest thing that respects the rules above, record what you did in the stage's output (`deviations` in the build log, a note in `run.md`), and tell the user in the next report.
