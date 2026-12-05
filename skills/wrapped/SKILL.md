---
name: wrapped
description: Build the user's "Claude Wrapped", a Spotify-Wrapped-style year in review of how they used Claude (Claude Code history and/or a claude.ai data export). Use when the user asks for their wrapped, Claude Wrapped, year in review, or usage recap.
---

# Claude Wrapped

Turn the user's Claude usage into a swipeable, shareable "Wrapped" web page. A bundled
Python script (`wrapped.py`, standard library only) does all the work locally.

## Privacy rules

- The script keeps counts and timestamps only. It never stores message text.
- Do **not** read the user's transcripts or chat export yourself, and do not upload or send any of it anywhere.
  Only run the script and report its summary.

## Steps

1. **Ask two quick things** (one message, don't over-ask):
   - Which year? Default: the current year.
   - Do they also want their normal claude.ai chats included? If yes, they must export them:
     claude.ai → Settings → Privacy → Export data. Anthropic emails a link to a `.zip`. Ask for the path to that `.zip`
     (or the folder it was extracted to). Claude Code history is picked up automatically, no export needed.
2. **Find Python 3.9+.** Try `python3 --version`, then `python --version`, then `py -3 --version` (Windows).
   If none exists, tell the user to install Python from python.org and stop.
3. **Run the script.** `wrapped.py` is at the repo root, which is two folders above this skill's base directory
   (the "Base directory for this skill" line shown when the skill loaded): `<base directory>/../../wrapped.py`.
   Run it from the user's current folder so the page lands there:

   ```
   python "<path-to>/wrapped.py" --year <YEAR> [--chats "<path-to-export.zip>"]
   ```

   Useful flags: `--no-code` (skip Claude Code history), `--code-dir <dir>`, `--out <file.html>`, `--no-open`.
   Add `--demo` only if the user wants a preview with fake data. Add `--no-open` when you will publish an artifact (step 4).
4. **Publish it as an artifact when you can.** If you have a tool that publishes Claude artifacts (the `claude-artifacts`
   server's `publish_files`, or `publish_version`), publish the generated `claude-wrapped-<year>.html` as `index.html`
   with title `Claude Wrapped <year>`. It starts private to the user. If `declare_capabilities` is available, then declare
   `{downloads: true}` so PNG export works inside the artifact sandbox. Give the user the artifact link, and tell them they
   can share it from the artifact's page. If you have no artifact tool, skip this: the local file is the deliverable and
   the script opens it in the default browser.
5. **Report.** Give the artifact link (or the output path `claude-wrapped-<year>.html`) and a 2-3 line teaser using what
   the script printed. Tell the user:
   - tap right/left or use arrow keys to move through the slides;
   - the gear button (top right) changes theme, roast level (gentle / spicy / savage) and pace (relaxed / slow / manual),
     hides project and chat names, and saves slides as PNG for sharing.
6. **If it fails:**
   - "No messages found": wrong year (`--year`), history cleaned up, or Claude config elsewhere (`--code-dir`, or set
     `CLAUDE_CONFIG_DIR`).
   - Chat export not read: pass the `.zip` itself or the folder holding `conversations.json`.

Keep your own replies short. The page is the deliverable.
