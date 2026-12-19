# vide

A Claude Code plugin that builds an Instagram reel rough cut from a folder of footage, a style description and, optionally, reference reels. It analyses the footage, asks you the questions the plan rests on, shortlists hooks and songs for you to choose, writes a timed plan for your approval, then builds the reel in Instagram Edits with Remotion motion graphics. The result is about 70% done; you finish it by hand.

Apple Silicon Macs only for now.

## What you need

- Claude Code
- Instagram Edits for Mac, with its MCP server connected to Claude Code (below)
- The Xcode command line tools (`xcode-select --install`) and [Homebrew](https://brew.sh)
- uv, Node 20 or newer and ffmpeg. If any is missing, vide offers to install it with Homebrew on the first run
- About 3 GB of disk for the Python and Node packages

## Install

```
claude plugin marketplace add singhsterabhi/vide
claude plugin install vide@vide
```

## Connect Instagram Edits

The plugin does not ship the Edits connection, because it needs your own access token. Add the Edits MCP server to Claude Code under the name `edits`, with the address and token your Edits app gives you:

```
claude mcp add --transport http edits <address> --header "Authorization: Bearer <your token>"
```

Keep the token out of files you share.

## Use

vide keeps its tools and your reels together in one folder, the workspace. Start Claude Code there:

```
mkdir ~/vide && cd ~/vide && claude
```

Then:

- `/vide:vide <footage folder> <style description> [reference reels...]` starts a reel. The first time, it sets up the workspace, which takes several minutes.
- `/vide:vide runs/NN-name` resumes a run.
- `/vide:vide runs/NN-name revise "<what to change>"` changes a built reel.

A page opens in your browser and shows each stage as it happens.

## What is in the workspace

| Folder | What it holds | Replaced on update |
|---|---|---|
| `tools/`, `reelsort/`, `motion/`, `schemas/`, `tests/` | the plugin's code | yes |
| `motion/src/custom/` | one-off graphics, yours included | only the files the plugin ships |
| `runs/`, `library/`, `TRACKER.md` | your reels, footage analysis and run log | never |

Media goes under `~/Movies/vide/`, because Edits can only read and write under `~/Movies`.

## Updates

vide checks GitHub for a newer version each time Claude Code starts (at most once an hour) and downloads it in the background. A downloaded update loads the next time Claude Code starts, and the next `/vide:vide` refreshes the code in your workspace.

- `/vide:update` checks straight away and tells you the result.
- `VIDE_NO_AUTO_UPDATE=1` in your environment turns the start-up check off.
- Each check is recorded in `~/.claude/plugins/data/vide/update.log`.

## Rules it keeps

It never deletes an Edits project without asking, works only in projects it created, never publishes, and leaves the choice of hook and song to you. It cannot hear audio or watch playback, so every report says what was not checked.

## Credits

`skills/remotion-best-practices/` is copied from [remotion-dev/skills](https://github.com/remotion-dev/skills). Remotion has its own licence terms; companies above a certain size need a paid licence. See `skills/remotion-best-practices/remotion-license/`.
