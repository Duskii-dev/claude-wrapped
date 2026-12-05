#!/usr/bin/env python3
"""Claude Wrapped: a Spotify-Wrapped-style story of your year with Claude.

Reads your local Claude Code history and/or a claude.ai data export, aggregates it
(counts only, no message text is kept) and writes one self-contained HTML page.
Standard library only. Nothing leaves your machine.
"""
import argparse, json, os, random, re, sys, webbrowser, zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent

STOP = set("""
about above after again against all also always among and any are because been before being below between both but
can cannot come could did does doing done down during each even every few for from further get gets getting give going
got had has have having her here hers him his how into its just keep let like look made make many may might more most
much must need not now off once only other our out over own really same she should some such than that the their them
then there these they thing things this those through too under until upon use used using very want was way well were
what when where which while who whom why will with without would yes you your yours please thanks thank okay sure
file files code test tests tool tools user users summary before local edit run runs new add
avec dans pour mais donc elle elles est les des une que qui quoi sans ses son sur tes ton tout tous tres plus peut peux
veux faire fait fais cette cela comme aussi alors encore juste oui non pas par mon mes nous vous leur etre avoir
para pero como esta este esto una uno unos con por los las del que muy mas fue son
und der die das ist nicht mit ein eine auf fur den dem von zu auch aber wie noch nur wenn
""".split())
WORD = re.compile(r"[^\W\d_]{4,}", re.UNICODE)
FUN = {
    "thanks": re.compile(r"\b(thanks|thank you|thx|merci|gracias|danke)\b"),
    "please": re.compile(r"\b(please|pls|plz|stp|s'il te pla[iî]t|por favor|bitte)\b"),
    "frustration": re.compile(r"\b(wtf|damn|ugh|useless|doesn'?t work|not working|still broken|marche pas|bordel|putain)\b"),
    "continue": re.compile(r"\b(continue|keep going|go on)\b"),
}
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


class Data:
    """Everything the collectors produce. Counts and timestamps only."""
    def __init__(s):
        s.prompts = []    # (datetime, source, group, words, session_id)
        s.replies = []    # (datetime, source, words)
        s.tools, s.skills, s.models = Counter(), Counter(), Counter()
        s.words, s.fun = Counter(), Counter()
        s.tokens_out = s.tokens_cache = s.subagents = 0
        s.code_sessions, s.chat_convos = set(), set()


def parse_ts(v):
    v = v.replace("Z", "+00:00")
    v = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), v)
    return datetime.fromisoformat(v).astimezone()


def count_text(d, text):
    n = len(text.split())
    low = text.lower()
    if n < 400:  # a pasted wall of text would drown your real vocabulary
        for w in set(WORD.findall(low)):
            if w not in STOP:
                d.words[w] += 1
    for k, pat in FUN.items():
        c = len(pat.findall(low))
        if c:
            d.fun[k] += c
    d.fun["questions"] += low.count("?")
    return n


# ---------------------------------------------------------------- Claude Code
def project_name(cwd, fallback):
    if not cwd:
        return fallback
    c = cwd.replace("\\", "/").rstrip("/")
    if "scratch-workspaces" in c:
        return "(no folder)"
    if c == str(Path.home()).replace("\\", "/"):
        return "~"
    return c.split("/")[-1] or fallback


def tool_label(name):
    """Friendly toolbox label: group UUID-named connectors and Claude-app internals, which mean nothing to a reader."""
    if not name.startswith("mcp__"):
        return name
    server = name.split("__")[1]
    if server.startswith("ccd_"):
        return "Claude app"
    if re.fullmatch(r"[0-9a-f-]{20,}", server):
        return "Connectors (MCP)"
    if server.startswith("plugin_"):
        server = server.split("_")[-1]
    return server.replace("_", " ") + " (MCP)"


def user_text(content):
    parts = [content] if isinstance(content, str) else [
        b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    t = "\n".join(parts).strip()
    skip = ("<", "[Request interrupted", "Caveat:", "This session is being continued",
            "Base directory for this skill", "Continue the conversation")
    return "" if not t or t.startswith(skip) else t


def collect_code(d, root, year):
    seen_user, seen_line, usage = set(), set(), {}
    files = sorted(Path(root).rglob("*.jsonl"))
    for i, fp in enumerate(files, 1):
        is_sub = "subagents" in fp.parts
        d.subagents += is_sub
        fallback = fp.parent.name.split("-")[-1] or "project"
        print(f"\r  Claude Code files: {i}/{len(files)}", end="", file=sys.stderr)
        with open(fp, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                head = line[:2000]
                if '"type":"user"' not in head and '"role":"assistant"' not in head and '"role":"user"' not in head:
                    continue
                if '"type":"tool_result"' in line[:4000]:
                    continue
                try:
                    o = json.loads(line)
                    dt = parse_ts(o["timestamp"])
                except Exception:
                    continue
                if dt.year != year:
                    continue
                m = o.get("message") or {}
                role = m.get("role") or o.get("type")
                if role == "user":
                    if is_sub or o.get("isSidechain") or o.get("isMeta") or o.get("isCompactSummary"):
                        continue
                    u = o.get("uuid")
                    if u in seen_user:
                        continue
                    seen_user.add(u)
                    text = user_text(m.get("content", ""))
                    if not text:
                        continue
                    sid = fp.stem
                    d.code_sessions.add(sid)
                    d.prompts.append((dt, "code", project_name(o.get("cwd"), fallback), count_text(d, text), sid))
                elif role == "assistant":
                    mid = m.get("id") or o.get("uuid")
                    u = m.get("usage") or {}
                    out = u.get("output_tokens", 0)
                    if mid not in usage or out >= usage[mid][0]:  # streamed chunks share an id
                        usage[mid] = (out, u.get("cache_read_input_tokens", 0), m.get("model"))
                    if o.get("uuid") in seen_line:
                        continue
                    seen_line.add(o.get("uuid"))
                    blocks = m.get("content") if isinstance(m.get("content"), list) else []
                    words = 0
                    for b in blocks:
                        if b.get("type") == "tool_use":
                            name = tool_label(b.get("name", "?"))
                            d.tools[name] += 1
                            if name == "Skill" and (b.get("input") or {}).get("skill"):
                                d.skills[b["input"]["skill"]] += 1
                        elif b.get("type") == "text":
                            words += len(b.get("text", "").split())
                    if not is_sub:
                        d.replies.append((dt, "code", words))
    print(file=sys.stderr)
    for out, cache, model in usage.values():
        d.tokens_out += out
        d.tokens_cache += cache
        if model and model != "<synthetic>":
            d.models[model] += 1


# ------------------------------------------------------------------ claude.ai
def load_chats(path):
    p = Path(path)
    if p.is_dir():
        p = next(p.rglob("conversations.json"))
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            name = next(n for n in z.namelist() if n.endswith("conversations.json"))
            return json.loads(z.read(name))
    return json.loads(p.read_text(encoding="utf-8"))


def collect_chats(d, convs, year):
    for c in convs:
        title = (c.get("name") or "").strip() or "Untitled chat"
        cid = c.get("uuid") or title
        for m in c.get("chat_messages", []):
            try:
                dt = parse_ts(m.get("created_at") or c["created_at"])
            except Exception:
                continue
            if dt.year != year:
                continue
            text = m.get("text") or " ".join(
                b.get("text", "") for b in m.get("content", []) if isinstance(b, dict))
            if m.get("sender") in ("human", "user"):
                d.chat_convos.add(cid)
                d.prompts.append((dt, "chat", title, count_text(d, text), cid))
            elif m.get("sender") == "assistant":
                d.replies.append((dt, "chat", len(text.split())))


# ----------------------------------------------------------------------- demo
def demo(year):
    """Plausible fake data so anyone can preview the page without their own history."""
    r = random.Random(7)
    d, today = Data(), date.today()
    projects = ["webshop", "dotfiles", "game-jam", "thesis", "side-project"]
    last = min(today, date(year, 12, 31))
    day = date(year, 1, 1)
    hours = [9] * 2 + [10] * 4 + [11] * 3 + [14] * 3 + [15] * 4 + [16] * 3 + [20] * 3 + [21] * 5 + [22] * 7 + [23] * 4 + [0, 1]
    while day <= last:
        if r.random() < (0.55 if day.weekday() < 5 else 0.35):
            for _ in range(max(1, int(r.lognormvariate(1.6, .8)))):
                dt = datetime(day.year, day.month, day.day, r.choice(hours), r.randrange(60)).astimezone()
                src = "code" if r.random() < .75 else "chat"
                g = r.choices(projects, [5, 2, 3, 1, 2])[0] if src == "code" else r.choice(
                    ["Plan my week", "Explain monads", "Draft an email", "Trip ideas", "Fix my résumé"])
                sid = f"{src}-{day.isocalendar()[1]}-{g}"
                d.prompts.append((dt, src, g, r.randint(4, 80), sid))
                (d.code_sessions if src == "code" else d.chat_convos).add(sid)
                for k in range(r.randint(2, 25) if src == "code" else 1):
                    d.replies.append((dt + timedelta(seconds=40 * (k + 1)), src, r.randint(20, 300)))
        day += timedelta(days=1)
    d.tools.update({"Bash": 3400, "Read": 2100, "Edit": 1200, "Write": 640, "Grep": 520, "Glob": 210,
                    "github (MCP)": 480, "WebSearch": 160})
    d.skills.update({"brainstorming": 14, "frontend-design": 9})
    d.models.update({"claude-opus-5-5": 5200, "claude-sonnet-5-5": 2400, "claude-haiku-5-5": 300})
    d.words.update({"refactor": 61, "okay": 55, "actually": 48, "component": 44, "button": 40, "tests": 37, "database": 31})
    d.fun.update({"thanks": 37, "please": 22, "frustration": 9, "continue": 41, "questions": 480})
    d.tokens_out, d.tokens_cache, d.subagents = 9_400_000, 2_100_000_000, 38
    return d


# -------------------------------------------------------------------- compute
def compute(d, year):
    P = sorted(d.prompts, key=lambda p: p[0])
    days = Counter(p[0].date().isoformat() for p in P)
    ds = sorted(date.fromisoformat(x) for x in days)

    best, cur, start, prev = 0, 0, None, None
    streak = {"days": 0, "start": None, "end": None}
    brk = {"days": 0, "until": None}
    for x in ds:
        if prev and (x - prev).days == 1:
            cur += 1
        else:
            cur, start = 1, x
            if prev and (x - prev).days - 1 > brk["days"]:
                brk = {"days": (x - prev).days - 1, "until": x.isoformat()}
        if cur > best:
            best = cur
            streak = {"days": cur, "start": start.isoformat(), "end": x.isoformat()}
        prev = x

    ev = sorted([(p[0], p[2]) for p in P] + [(r[0], None) for r in d.replies], key=lambda e: e[0])
    active, marathon = 0.0, {"minutes": 0, "day": None, "group": None}
    b0, bg = (ev[0][0], None) if ev else (None, None)

    def close(end):
        nonlocal marathon
        mins = (end - b0).total_seconds() / 60
        if mins > marathon["minutes"]:
            marathon = {"minutes": round(mins), "day": b0.date().isoformat(), "group": bg}

    for i, (t, g) in enumerate(ev):
        if i:
            gap = (t - ev[i - 1][0]).total_seconds()
            active += gap if gap < 600 else 0
            if gap >= 1800:
                close(ev[i - 1][0])
                b0, bg = t, None
        if bg is None and g:
            bg = g
    if ev:
        close(ev[-1][0])

    def top(src, n=5):
        c = Counter(p[2] for p in P if p[1] == src)
        ses = {g: len({p[4] for p in P if p[1] == src and p[2] == g}) for g, _ in c.most_common(n)}
        return [{"name": g, "prompts": v, "sessions": ses[g]} for g, v in c.most_common(n)]

    words = [[w, c] for w, c in d.words.most_common(40) if c >= 3][:12]
    tools_total = sum(d.tools.values())
    edits = sum(v for k, v in d.tools.items() if k in EDIT_TOOLS)
    mcp_total = sum(v for k, v in d.tools.items() if k.endswith("(MCP)"))
    hours, weekdays, monthly = [0] * 24, [0] * 7, [0] * 12
    for p in P:
        hours[p[0].hour] += 1
        weekdays[p[0].weekday()] += 1
        monthly[p[0].month - 1] += 1
    user_words = sum(p[3] for p in P)
    asst_words = sum(r[2] for r in d.replies)
    S = {
        "year": year,
        "first_day": ds[0].isoformat(), "last_day": ds[-1].isoformat(),
        "active_days": len(ds),
        "sessions": len(d.code_sessions), "conversations": len(d.chat_convos),
        "prompts": len(P), "code_prompts": sum(p[1] == "code" for p in P), "chat_prompts": sum(p[1] == "chat" for p in P),
        "user_words": user_words, "assistant_words": asst_words,
        "longest_prompt_words": max(p[3] for p in P),
        "active_hours": round(active / 3600, 1),
        "tokens_out": d.tokens_out, "tokens_cache": d.tokens_cache,
        "tools_total": tools_total, "toolbox": d.tools.most_common(8), "edits": edits, "mcp_total": mcp_total,
        "skills": d.skills.most_common(3), "subagent_runs": d.subagents,
        "models": d.models.most_common(3),
        "hours": hours, "weekdays": weekdays, "monthly": monthly, "daily": sorted(days.items()),
        "busiest_day": max(days.items(), key=lambda x: x[1]),
        "streak": streak, "longest_break": brk, "marathon": marathon,
        "top_projects": top("code"), "top_chats": top("chat"),
        "words": words, "fun": dict(d.fun),
    }
    S["trophies"] = trophies(S)
    S["archetype"] = archetype(S)
    return S


def shares(S):
    total = sum(S["hours"]) or 1
    night = sum(S["hours"][h] for h in (22, 23, 0, 1, 2, 3, 4)) / total
    early = sum(S["hours"][h] for h in (5, 6, 7, 8)) / total
    weekend = (S["weekdays"][5] + S["weekdays"][6]) / (sum(S["weekdays"]) or 1)
    return night, early, weekend


def trophies(S):
    night, early, weekend = shares(S)
    f = S["fun"]
    rules = [  # (id, earned?, value shown)
        ("night_owl", night >= .2, round(night * 100)),
        ("early_bird", early >= .15, round(early * 100)),
        ("streak", S["streak"]["days"] >= 5, S["streak"]["days"]),
        ("marathon", S["marathon"]["minutes"] >= 120, S["marathon"]["minutes"]),
        ("novelist", S["longest_prompt_words"] >= 300, S["longest_prompt_words"]),
        ("conductor", S["subagent_runs"] >= 10, S["subagent_runs"]),
        ("toolsmith", S["tools_total"] >= 2000, S["tools_total"]),
        ("builder", S["edits"] >= 300, S["edits"]),
        ("polite", f.get("thanks", 0) + f.get("please", 0) >= 15, f.get("thanks", 0) + f.get("please", 0)),
        ("frustrated", f.get("frustration", 0) >= 5, f.get("frustration", 0)),
        ("weekend", weekend >= .3, round(weekend * 100)),
        ("chatterbox", S["chat_prompts"] >= 300, S["chat_prompts"]),
        ("curious", f.get("questions", 0) >= 200, f.get("questions", 0)),
        ("loyal", S["active_days"] >= 100, S["active_days"]),
        ("comeback", S["longest_break"]["days"] >= 30, S["longest_break"]["days"]),
    ]
    out = [{"id": i, "value": v} for i, ok, v in rules if ok]
    return out or [{"id": "newcomer", "value": S["active_days"]}]


def archetype(S):
    night, _, _ = shares(S)
    n = max(1, S["prompts"])
    span = max(1, (date.fromisoformat(S["last_day"]) - date.fromisoformat(S["first_day"])).days + 1)
    scores = {
        "night_owl": night / .3,
        "architect": S["edits"] / n / 4,
        "conductor": (S["subagent_runs"] + S["mcp_total"] / 25) / 60,
        "talker": S["chat_prompts"] / n * 1.2,
        "marathoner": S["marathon"]["minutes"] / 240,
        "regular": S["active_days"] / span / .6,
    }
    return max(scores, key=scores.get)


# ---------------------------------------------------------------------- build
def build(S, out):
    data = json.dumps(S, ensure_ascii=False).replace("<", "\\u003c")  # keep titles from closing the script tag
    html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", data)
    Path(out).write_text(html, encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build your Claude Wrapped page.")
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--code-dir", help="Claude Code projects folder (default: ~/.claude/projects)")
    ap.add_argument("--chats", help="claude.ai export: the .zip, the folder, or conversations.json")
    ap.add_argument("--no-code", action="store_true", help="skip Claude Code history")
    ap.add_argument("--demo", action="store_true", help="use fake data to preview the page")
    ap.add_argument("--out", help="output file (default: claude-wrapped-<year>.html)")
    ap.add_argument("--no-open", action="store_true", help="do not open the page in a browser")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    if a.demo:
        d = demo(a.year)
    else:
        d = Data()
        code = Path(a.code_dir) if a.code_dir else Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects"
        if not a.no_code and code.is_dir():
            print(f"Reading Claude Code history in {code}", file=sys.stderr)
            collect_code(d, code, a.year)
        if a.chats:
            print(f"Reading claude.ai export {a.chats}", file=sys.stderr)
            collect_chats(d, load_chats(a.chats), a.year)
    if not d.prompts:
        sys.exit(f"No messages found for {a.year}. Looked for Claude Code history"
                 f"{' and a claude.ai export' if a.chats else ''}. Try --year, --code-dir, --chats or --demo.")

    out = Path(a.out or f"claude-wrapped-{a.year}.html").resolve()
    build(compute(d, a.year), out)
    print(f"Done: {out}")
    if not a.no_open:
        webbrowser.open(out.as_uri())


if __name__ == "__main__":
    main()
