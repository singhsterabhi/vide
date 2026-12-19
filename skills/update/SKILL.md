---
name: update
description: Check whether a newer version of the vide plugin has been published and download it. Use when the user runs /vide:update or asks to update vide.
---

# Update vide

1. Run `vide-update` and read what it prints.
2. Tell the user the result in one or two plain sentences:
   - **Updated:** the new version is downloaded. It loads the next time Claude Code starts, or straight away if they type `/reload-plugins`. The tools in their workspace refresh by themselves on the next `/vide:vide`.
   - **Up to date:** nothing to do.
   - **Not installed from the marketplace:** vide was loaded from a folder, so updates come from whoever gave them that folder.
   - **Check failed:** say so and give the log path it printed. Do not retry more than once.

Do not run `vide-setup` here: the running session still has the old version until it is reloaded.

vide also checks by itself each time Claude Code starts (at most once an hour). Setting `VIDE_NO_AUTO_UPDATE=1` turns that off.
