"""Run with: python -m unittest discover -s tests"""
import json, sys, tempfile, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import wrapped  # noqa: E402

YEAR = 2025


def line(**kw):
    return json.dumps(kw, separators=(",", ":"))  # Claude Code writes compact JSON; the collector's fast pre-filter relies on it


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        proj = self.tmp / "code" / "-home-me-webshop"
        (proj / "s1" / "subagents").mkdir(parents=True)
        user = lambda u, t, ts, **x: line(type="user", uuid=u, timestamp=ts, cwd="/home/me/webshop",
                                          message={"role": "user", "content": t}, **x)
        asst = lambda u, mid, ts, blocks, out: line(type="assistant", uuid=u, timestamp=ts, message={
            "role": "assistant", "id": mid, "model": "claude-opus-5-5",
            "content": blocks, "usage": {"output_tokens": out, "cache_read_input_tokens": 1000}})
        lines = [
            user("u1", "thanks, please fix the button genre", "2025-03-03T21:00:00.000Z"),
            asst("a1", "m1", "2025-03-03T21:00:05.000Z", [{"type": "tool_use", "name": "Edit", "input": {}}], 5),
            asst("a2", "m1", "2025-03-03T21:00:06.000Z", [{"type": "text", "text": "done and dusted now"}], 50),  # same message id, later chunk
            line(type="user", uuid="tr", timestamp="2025-03-03T21:00:07.000Z",
                 message={"role": "user", "content": [{"type": "tool_result", "content": "x"}]}),
            user("u2", "<system-reminder>ignore</system-reminder>", "2025-03-03T21:01:00.000Z"),  # not a real prompt
            user("u3", "second prompt", "2025-03-04T09:00:00.000Z"),
            user("u1", "thanks, please fix the button genre", "2025-03-03T21:00:00.000Z"),  # duplicate from a resumed file
            user("old", "last year", "2024-12-31T10:00:00.000Z"),
        ]
        (proj / "s1.jsonl").write_text("\n".join(lines), encoding="utf-8")
        (proj / "s1" / "subagents" / "agent-1.jsonl").write_text(
            asst("a9", "m9", "2025-03-03T21:00:30.000Z", [{"type": "tool_use", "name": "mcp__github__x", "input": {}}], 7), encoding="utf-8")
        convs = [{"uuid": "c1", "name": "Plan my week", "created_at": "2025-05-01T08:00:00.123Z", "chat_messages": [
            {"sender": "human", "text": "plan my week please", "created_at": "2025-05-01T08:00:00.123Z"},
            {"sender": "assistant", "text": "Sure, here you go", "created_at": "2025-05-01T08:00:09Z"}]}]
        self.zip = self.tmp / "export.zip"
        with zipfile.ZipFile(self.zip, "w") as z:
            z.writestr("data/conversations.json", json.dumps(convs))
        self.code = self.tmp / "code"


class TestCollect(Fixtures):
    def test_claude_code(self):
        d = wrapped.Data()
        wrapped.collect_code(d, self.code, YEAR)
        self.assertEqual(len(d.prompts), 2)                     # tool_result, system-reminder, duplicate, other year all skipped
        self.assertEqual(d.prompts[0][2], "webshop")            # project name comes from cwd
        self.assertEqual(d.tools["Edit"], 1)
        self.assertEqual(d.tools["github (MCP)"], 1)            # subagent tool calls still count
        self.assertEqual(d.tokens_out, 50 + 7)                  # streamed chunks: keep the fullest usage per message id
        self.assertEqual(d.subagents, 1)
        self.assertEqual(d.fun["thanks"], 1)
        self.assertEqual(d.fun["please"], 1)

    def test_chats_zip(self):
        d = wrapped.Data()
        wrapped.collect_chats(d, wrapped.load_chats(self.zip), YEAR)
        self.assertEqual([p[1:3] for p in d.prompts], [("chat", "Plan my week")])
        self.assertEqual(len(d.replies), 1)

    def test_compute_and_build(self):
        d = wrapped.Data()
        wrapped.collect_code(d, self.code, YEAR)
        wrapped.collect_chats(d, wrapped.load_chats(self.zip), YEAR)
        S = wrapped.compute(d, YEAR)
        self.assertEqual((S["code_prompts"], S["chat_prompts"]), (2, 1))
        self.assertEqual(S["active_days"], 3)
        out = self.tmp / "out.html"
        wrapped.build(S, out)
        html = out.read_text(encoding="utf-8")
        self.assertIn('"year": %d' % YEAR, html)
        self.assertNotIn("/*DATA*/null", html)


class TestToolLabel(unittest.TestCase):
    def test_labels(self):
        L = wrapped.tool_label
        self.assertEqual(L("Bash"), "Bash")
        self.assertEqual(L("mcp__github__create_issue"), "github (MCP)")
        self.assertEqual(L("mcp__Roblox_Studio__execute_luau"), "Roblox Studio (MCP)")
        self.assertEqual(L("mcp__ccd_turn__update_plan"), "Claude app")
        self.assertEqual(L("mcp__ae333cb9-0f7c-40e4-8291-1d01ea6aca44__list_projects"), "Connectors (MCP)")
        self.assertEqual(L("mcp__plugin_bio-research_pubmed__search"), "pubmed (MCP)")


class TestCompute(unittest.TestCase):
    def test_demo_runs_end_to_end(self):
        S = wrapped.compute(wrapped.demo(YEAR), YEAR)
        self.assertGreater(S["prompts"], 100)
        self.assertIn(S["archetype"], {"night_owl", "architect", "conductor", "talker", "marathoner", "regular"})
        self.assertTrue(S["trophies"])
        json.dumps(S)  # must be serializable

    def test_streak_and_break(self):
        d = wrapped.Data()
        from datetime import datetime
        for day in (1, 2, 3, 10, 11):
            d.prompts.append((datetime(YEAR, 6, day, 12).astimezone(), "code", "p", 5, "s"))
        S = wrapped.compute(d, YEAR)
        self.assertEqual(S["streak"]["days"], 3)
        self.assertEqual(S["longest_break"]["days"], 6)

    def test_title_cannot_close_script_tag(self):
        d = wrapped.demo(YEAR)
        d.prompts[0] = d.prompts[0][:2] + ("</script><b>x", ) + d.prompts[0][3:]
        out = Path(tempfile.mkdtemp()) / "o.html"
        wrapped.build(wrapped.compute(d, YEAR), out)
        self.assertNotIn("</script><b>x", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
