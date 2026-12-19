# Stage 2b: questions

A question-and-answer session with the user before anything is shortlisted or planned. Its job is to make sure the plan rests on the user's choices, not on guesses: ask for what was not given, and show every default you would otherwise take silently, with what it is based on.

## Inputs

`brief.json`, `footage.json`, `style.md` (especially its **Open decisions** section), the reference analyses if there are any. Read `reference/question-bank.md`: it lists the topics, when each applies, and how to build its options from the analysis.

## Do

### 1. Draft the questions

Go through the question bank topic by topic. For each topic that applies to this run, write one entry:

- `question`: specific to this run. Name the thing you found: "The reference holds its last shot for 2.4 s. Hold the sunrise that long?" is a question; "How long should the ending be?" is not.
- `basis`: what the suggested answer rests on. A measurement in a reference analysis (say which reference), something in the footage (say which clips), a rule in `reference/travel-rules.md`, or "no information: this is a guess".
- `options`: two to four concrete choices where the answer is a choice. Put your suggestion first.
- `default`: what the plan will do if the user does not say otherwise. Always filled, even when you ask.
- `asked`: true or false, decided in step 2.

Add questions the bank does not list when this run raises them: anything in **Open decisions**, anything in `style.md`'s **Gaps**, anything odd in the footage (one person in every shot, no wide shots, clips with speech).

Skip a topic when the user already answered it, in the command, the brief or earlier in the conversation. Record it anyway with their words as `answer`, `answeredBy: "user"` and `asked: false`, so the plan stage finds every decision in one file.

### 2. Decide what to ask and what to list

Ask (`asked: true`) when the answer changes what gets built and you cannot tell what the user would say. Always ask the topics the bank marks **always ask**.

List as a default (`asked: false`) when the choice is small, or the analysis or the brief already points clearly one way.

Aim for 6 to 12 asked questions. Fewer than that on a run with no references means you are guessing too much; more than that and the user stops reading. Everything else is listed.

### 3. Run the session

Use the live run page unless the user asks to answer in the chat. It shows the questions beside the component gallery and writes the answers into `decisions.json` itself.

1. Write `decisions.json` with every drafted entry and `answer: null`, and validate it. The page shows `question`, `basis`, `options` and `default` to the user as written, so address them as "you" and leave out file names and jargon.
2. Bring the gallery up to date: `uv run python -m tools.gallery` (it only renders what changed).
3. Say in two or three lines what you found, as in step 1 of the chat session below, and that the questions are in the page.
4. Make sure the page is up: `uv run python -m tools.companion runs/<run-name> --open` in the background (it only reopens the page if intake already started it). The questions appear in it as soon as `decisions.json` exists. Then, also in the background, wait: `uv run python -m tools.companion wait runs/<run-name>`. Tell the user the questions are in the page. Do not ask the same questions in the chat while it is open.
5. When `wait` exits 0 the user clicked "Send to Claude Code": read `decisions.json`. Every answer is filled, with `answeredBy` `user` or `default`. An entry with id `gallery-picks` holds the graphics they marked in the gallery and any note about graphics; treat it as their answer on graphics. Exit code 3 means six hours passed with nothing sent: ask the user how they want to go on.
6. Do step 5 of the chat session (one round of follow-ups) in the chat, then go to **Record**.

The chat session, for when the page is not used:

1. Say in two or three lines what you found: what the references are like (or that there are none), what the footage holds, and how many questions follow.
2. Ask the choice questions with `AskUserQuestion`, up to four per call, grouped by topic (length and music together; text and font together). Suggested option first, labelled "(Recommended)". Put the `basis` in the option descriptions or the question so the user sees why. The user can always type their own answer.
3. Ask the free-text questions (title wording, the ending message, things to feature or avoid) in plain text, in one message, numbered.
4. Then show the listed defaults as a short table (decision, what it rests on) and ask once whether to change any.
5. If an answer opens a new question (they choose "no song": ask whether to keep the clips' own sound), ask it. One follow-up round, not an interview.

If the user says "use your defaults", "you decide" or similar, stop asking: fill every open `answer` with its `default` and `answeredBy: "default"`. The hook and the song are still theirs to choose in the next stage.

### 4. Record

Write `decisions.json`: every entry with its `answer` and `answeredBy` (`user` or `default`), and `complete: true` once none is open. Write it after each round of answers so an interrupted session resumes where it stopped: on a resume, ask only the entries whose `answer` is null.

Copy the answers that have a field in `brief.json` back into it, so later stages read one place:

| Answer | Brief field |
|---|---|
| length | `targetSeconds` (a number; required before this stage ends) |
| how closely to follow the references | `referenceMode` |
| what to take from each reference | `references[].use` |
| song or no song | `music.source` (`library`, `original`, `none`) |
| music mood, language, a named song | `music.mood`, `music.language`, `music.song` |
| on-screen words | `text` |
| shots to include or leave out | `feature`, `avoid` |

If the answers change what `style.md` says to borrow (the user chose `loose`, or dropped the list), update `style.md` to match and empty its **Open decisions** section.

## Outputs

- `decisions.json`. Validate: `uv run python -m tools.validate decisions runs/<run-name>/decisions.json`
- `brief.json`, updated. Validate again: `uv run python -m tools.validate brief runs/<run-name>/brief.json`

## Stop if

Always, until the asked questions are answered or the user tells you to use the defaults. Do not fill in answers for an absent user.
