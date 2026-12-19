# Stage 1: intake

Collect what the run cannot start without and write `brief.json`. Everything else is settled in the questions stage, after the analysis, when there is something to base suggestions on.

## Inputs

Whatever the user gave with the command: file paths, a folder, a description.

## Do

1. Sort the arguments: video files are reference reels (there may be none), a folder is the footage, the rest is the style description. Check each path exists.
2. Work out what is still missing from this list:

   | Field | What it is | If the user does not say |
   |---|---|---|
   | `footageDir` | folder of clips and photos | must ask |
   | `styleDescription` | what they want, in their words | must ask |
   | `title` | place or reel name shown on screen | ask |
   | `references` | zero or more reference reel files | empty list; do not ask for one |
   | `referenceMode` | `close`, `loose` or `none` | `none` with no references; otherwise what their words say ("same as", "exactly like" is `close`; "something like", "inspired by" is `loose`), or `loose` when they do not say |
   | `references[].use` | what to take from each reference | what they said ("pacing from the first one"); otherwise leave out |
   | `targetSeconds` | length | `null` |
   | `text` | on-screen words they want | `"propose"` |
   | `music` | `source`, mood, language, a specific song | leave `source` out; `mood` `""`; language and song null |
   | `feature`, `avoid` | shots or things to include or leave out | empty lists |

   Always write `referenceMode`. Do not ask here about length, music, text or how closely to follow the references: the questions stage asks those, with suggestions drawn from the analysis.

3. Ask for the must-ask fields that are missing, in one go, in plain text. Do not ask about things the user already gave or that have a default above.
4. Pick the run name: the highest number among the `runs/NN-*` folders plus one, plus a short slug from the title, for example `11-gokarna`. Create `runs/<run-name>/`, then start the live run page in the background (`uv run python -m tools.companion runs/<run-name> --open`, see "The live run page" in `SKILL.md`) and give the user its address. It fills in as the brief and the footage arrive.
5. Copy media so Edits can reach it:
   - references to `~/Movies/vide/<run-name>/references/`, renamed to `<slug>.<ext>` where the slug is short, lower-case letters, digits and dashes;
   - footage to `~/Movies/vide/<run-name>/footage/`. If the footage is already under `~/Movies`, use it in place and do not copy.
   Copy, never move. Leave the user's originals alone.
6. Write `runs/<run-name>/brief.json` with the copied paths. `format` is `{"width": 1080, "height": 1920, "fps": 30}`; use `1920` by `1080` only when the user asks for a landscape result, and note that the motion project, the safe-zone check and the export checks assume upright and need adapting in that run. Put anything else the user said that has no field in `notes`.

## Outputs

`brief.json`. Validate: `uv run python -m tools.validate brief runs/<run-name>/brief.json`

## Stop if

- A reference file or the footage folder does not exist or has no video or photo files: tell the user which path, and wait.
- A reference is a URL: say references must be local files (no downloading from Instagram) and ask for the file.
