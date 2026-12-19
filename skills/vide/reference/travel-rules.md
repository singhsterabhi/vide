# Travel reel rules

Quoted from the project brief (`~/Downloads/travel-reels-ai-editing-brief.md`, 21 November 2026). The plan's `ruleCheck` reports each rule as pass or fail with a reason. A fail is shown to the user; it does not block the build.

## Reel format

> - 1080×1920, 30fps, 7 to 20 seconds.
> - Keep text away from the bottom fifth and the right edge, where Instagram's buttons sit.

In pixels: nothing opaque at y ≥ 1536 or x ≥ 972. The 972 figure (right 10%) is this framework's reading of "the right edge". Checked by `tools.safezone` on Remotion stills and by eye on captured frames for Edits text.

Length: the brief's `targetSeconds` wins when the user asks for something outside 7 to 20 seconds. Report it as a fail with the reason "user asked for N s".

## Choosing the hook

> The clip should have at least two of these:
>
> - Movement in the first frame.
> - A subject that is readable in half a second.
> - Scale or surprise.
> - Empty space for the hook text.
> - A question it raises in the viewer's mind.

Each hook candidate lists which of the five it meets, in `rulesMet`. A candidate with fewer than two is not shortlisted.

## Choosing the other shots

> - Alternate wide shots, close-ups, and details.
> - Match the direction of motion across cuts.
> - One idea per shot, 2 to 4 seconds each.
> - End on the most satisfying shot, or one that loops back to the hook.
>
> The prettiest shot is usually the ending, not the hook.

Notes for the rule check:

- Alternation: fail if three shots in a row share a `shotType`.
- Shot length: a reference style may call for faster cuts than 2 to 4 seconds (runs 05 to 10 used about one beat per shot). When the plan follows the reference instead, report a fail with that reason rather than hiding it.
- Ending: say which shot ends the reel and why it is the most satisfying or how it loops back.

## Rules for working in the Edits app

> - Never call `deleteProject` without asking me first.
> - Experiment only on test projects or duplicates, never on a real edit.
> - Never print, log, or commit the access token.
> - Do not attempt to publish anything.
> - Shortlist hook candidates, but leave the final choice to me.

Also from the brief's decisions table:

> Reference reels: Collected by hand. No scraping or bulk downloading from Instagram, because it breaks their terms.

> Third-party Edits plugins: Not used for now.

The target is a rough cut that is "roughly 70% done"; the user finishes it by hand.
