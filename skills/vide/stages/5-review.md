# Stage 5: review

The user approves the plan before anything is built. This is the one checkpoint that keeps a wrong idea from costing a full build.

## Inputs

`vN/reel-plan.md` and `vN/reel-plan.json`.

## Do

1. Give the user a summary they can decide from without opening the file, then the path to `reel-plan.md` for the full tables:
   - concept in two sentences, length, shot count
   - hook and song (their picks), or that there is no song
   - any decision from `decisions.json` the plan could not carry out as answered
   - the text and graphics, one line each
   - every failed rule check, with its reason
   - the open questions, with the asset-library items (from `tools.library unconfirmed`) shown separately: flags first, then the lyric lines and shot descriptions the plan relies on that the user has not confirmed. Tell them what to listen or look for, with times.
2. Ask whether to build it or what to change. Then stop and wait.
3. When they ask for changes, apply them to `reel-plan.json`, regenerate `reel-plan.md` from it, re-validate, and show what changed. Repeat until they approve.
   - A different **song** changes every time in the plan: update `picks.json`, delete `vN/reel-plan.json` and `.md`, and go back through the loop so the plan stage rewrites them on the new beat grid. Fetch the beat grid first if that song has none saved (see stage 3).
   - A different **hook**: update `picks.json` and re-plan the same way.
   - A change to something settled in the questions stage (length, how closely to follow the references, amount of text, transitions): update that entry's `answer` in `decisions.json` with `answeredBy: "user"`, and the matching `brief.json` field, so the record and the plan agree.
4. Set `"approved": true` in `reel-plan.json` only when the user says yes to this plan, in their own message, after seeing the summary above. Approval of an earlier version, a general "go ahead" from before the plan existed, or silence do not count.

## Outputs

`reel-plan.json` with `approved: true`, and a matching `reel-plan.md`. Validate after every edit.

## Stop if

Always, until the user answers.
