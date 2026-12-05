# Claude Wrapped

Your year with Claude, **Spotify-Wrapped style**. Point Claude at this repo and it builds a swipeable story of how you used it:
sessions, words, night owl hours, top projects, streaks, records, trophies and a personality type.

- **Both worlds:** your Claude Code history *and* your normal claude.ai chats (via the official data export).
- **18 slides:** year-in-squares calendar, top projects and chats, toolbox, favorite words, hours, weekdays, streaks, records, trophies, personality, recap.
- **5 themes**, **3 roast levels** (gentle, spicy, savage) and **3 paces** (relaxed, slow, manual), all switchable in the page. Slides advance by reading time; manual mode never auto-advances.
- **Share cards:** save any slide (or all of them) as a 1080x1920 PNG. A toggle hides project and chat names first.
- **100% local.** Standard-library Python, no dependencies, no network. Only counts and timestamps are kept, never your messages.

## Use it with Claude

### Option 1: plugin (Claude Code)

```
/plugin marketplace add gokux5416-collab/claude-wrapped
/plugin install year-wrapped@year-wrapped
```

Then ask: **"make my Claude Wrapped"** (or run `/year-wrapped:wrapped`).

In an app that can publish **Claude artifacts** (the Claude desktop app, for example), Claude publishes your Wrapped as a private artifact
and gives you the link, which you can then share from the artifact's page. Elsewhere you get the local HTML file.

### Option 2: clone and ask

```
git clone https://github.com/gokux5416-collab/claude-wrapped
cd claude-wrapped
claude
```

Then say: **"make my Claude Wrapped"**. The repo's `CLAUDE.md` tells Claude what to do.

### Option 3: no Claude needed

```
python wrapped.py
```

Requires Python 3.9+. The page opens in your browser and is saved as `claude-wrapped-<year>.html`.

## Include your claude.ai chats

Claude Code history is found automatically (`~/.claude/projects`). Normal chats on claude.ai need an export:

1. On claude.ai go to **Settings > Privacy > Export data**.
2. Anthropic emails you a link to a `.zip`. Download it.
3. Run `python wrapped.py --chats path/to/export.zip` (or just give the path to Claude).

## Options

| Flag | What it does |
|------|--------------|
| `--year 2025` | Year to summarize (default: current year) |
| `--chats PATH` | claude.ai export: the `.zip`, its folder, or `conversations.json` |
| `--code-dir DIR` | Claude Code projects folder (default: `~/.claude/projects`, honors `CLAUDE_CONFIG_DIR`) |
| `--no-code` | Skip Claude Code history |
| `--demo` | Fake data, to preview the page |
| `--out FILE` | Output file |
| `--no-open` | Don't open the browser |

In the page, the gear button (top right) opens theme, roast level, pace, name hiding and PNG export. Tap right/left or use the arrow keys to navigate.

## Privacy

Everything runs on your machine. `wrapped.py` reads your history, keeps **counts, timestamps, project folder names and chat titles**
(to rank your top projects), and writes one HTML file. No message text is stored, nothing is uploaded, the page makes no network requests.
The generated page does contain your project and chat names: use **Hide names** before sharing a screenshot, and don't commit it
(it is git-ignored here).

## How it counts

- A *message* is a real prompt you typed. Tool results, system reminders, compaction summaries and duplicate lines from resumed sessions are ignored.
- *Active hours* adds up gaps shorter than 10 minutes between events. A *sitting* (marathon) is a stretch with no gap longer than 30 minutes.
- Token counts come from the usage logged by Claude Code, so they are approximate.
- Times use your computer's time zone.
- The claude.ai export format is not formally documented. This tool reads `conversations.json` (`chat_messages` with `sender` and `created_at`); if
  Anthropic changes it, open an issue.

## Troubleshooting

- **"No messages found"**: wrong `--year`, or your history lives elsewhere (`--code-dir`, `CLAUDE_CONFIG_DIR`). Claude Code may also clean up old sessions.
- **PNG export fails**: works in Chrome, Edge and Firefox. Safari blocks it; take a screenshot instead.
- **`python` not found**: try `python3` or `py -3`, or install Python from python.org.

## Develop

```
python -m unittest discover -s tests
python wrapped.py --demo
```

`wrapped.py` has the collectors, stats, trophies and archetypes; `template.html` is the whole page. PRs welcome (new trophies, themes, languages).

## License

MIT. Icons by [Lucide](https://lucide.dev) (ISC), see [THIRD_PARTY.md](THIRD_PARTY.md).

