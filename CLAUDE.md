# Claude Wrapped

If the user asks for their **wrapped**, **Claude Wrapped**, **year in review** or similar, follow
`skills/wrapped/SKILL.md` in this repo: ask which year and whether they have a claude.ai export `.zip`, then run

```
python wrapped.py --year <YEAR> [--chats "<export.zip>"]
```

(`python3` / `py -3` if `python` is missing). If you can publish Claude artifacts, publish the resulting HTML as an artifact
(see step 4 of the skill) and give the user the link. Never read the user's transcripts or chat export yourself and never upload
anything: `wrapped.py` aggregates locally and keeps no message text.

## Working on this repo

- `wrapped.py`: collectors (Claude Code `~/.claude/projects/**/*.jsonl`, claude.ai `conversations.json`), stats, trophies,
  archetype, and `build()`. Standard library only, keep it that way.
- `template.html`: the whole page (slides are data: `buildSlides()`), themes, roast copy, PNG export. No external requests.
- Tests: `python -m unittest discover -s tests`. Preview without real data: `python wrapped.py --demo`.
- Generated pages contain personal data (project and chat names): never commit them (see `.gitignore`).
