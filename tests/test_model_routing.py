"""The model rules in CLAUDE.md: three models only, each job on its own model and effort, enforced everywhere.

The router for live API calls (nasdaq-data/llm_route.py), the settings and PreToolUse guard for
Claude Code subagents (.claude/), the project's own subagents, the updater, and a scan of every
file in the project."""

import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile

from _load import PACK, load

llm = load("nasdaq-data", "llm_route")
update = load("nasdaq-data", "update")

HAIKU, SONNET, OPUS = "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"
THREE = {HAIKU, SONNET, OPUS}
BANNED_ID = "claude-fable-5-2"
GUARD = os.path.join(PACK, ".claude", "hooks", "model_guard.py")
THIS = "tests/test_model_routing.py"
AGENTS = {"architect": "opus", "auditor": "opus", "editor": "sonnet", "reviewer": "sonnet",
          "scout": "haiku", "test-runner": "haiku"}
MSGS = [{"role": "user", "content": "NVDA: a headline to read"}]
SCHEMA = {"type": "object", "properties": {"take": {"type": "boolean"}, "why": {"type": "string"}},
          "required": ["take", "why"], "additionalProperties": False}


class Fake:
    """Stands in for anthropic.Anthropic(): records each request and answers with reply."""

    def __init__(self, reply):
        self.reply, self.sent = reply, []
        self.messages = self

    def create(self, **req):
        self.sent.append(("create", req))
        return self.reply

    def stream(self, **req):
        self.sent.append(("stream", req))
        return Stream(self.reply)


class Stream:
    def __init__(self, reply):
        self.reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.reply


def reply(model, text="{}", stop="end_turn", category=None):
    blocks = [types.SimpleNamespace(type="thinking", thinking=""), types.SimpleNamespace(type="text", text=text)]
    details = types.SimpleNamespace(type="refusal", category=category) if stop == "refusal" else None
    return types.SimpleNamespace(model=model, content=blocks, stop_reason=stop, stop_details=details)


def guard(payload, project=None, home=None):
    """Run the hook as Claude Code does. -> None when the call may go ahead, else (decision, reason)."""
    env = dict(os.environ)
    env["HOME"] = home or tempfile.mkdtemp(prefix="guard-home-")     # never the user's own ~/.claude/agents
    env["CLAUDE_PROJECT_DIR"] = project or tempfile.mkdtemp(prefix="guard-project-")
    data = payload if isinstance(payload, str) else json.dumps(payload)
    p = subprocess.run([sys.executable, GUARD], input=data.encode("utf-8"), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, env=env, timeout=60)
    if p.returncode != 0:
        raise AssertionError("the guard exited %d: %s" % (p.returncode, p.stderr.decode("utf-8", "replace")))
    out = p.stdout.decode("utf-8").strip()
    if not out:
        return None
    hook = json.loads(out)["hookSpecificOutput"]
    if hook["hookEventName"] != "PreToolUse":
        raise AssertionError(hook)
    return hook["permissionDecision"], hook["permissionDecisionReason"]


def write_agent(folder, name, front):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + ".md"), "w", encoding="utf-8") as fh:
        fh.write("---\n%s\n---\nDo the job.\n" % front)


def project_files():
    """The project's own files: tracked or new but never git-ignored ones; without git (a zip install),
    a walk that leaves out what .gitignore does (the user's trader-us/, the built skill, caches)."""
    try:
        out = subprocess.run(["git", "-C", PACK, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60, check=True).stdout
        names = [n for n in out.decode("utf-8", "replace").split("\0") if n]
    except (OSError, subprocess.SubprocessError):
        names = []
        for base, dirs, files in os.walk(PACK):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "trader-us", ".pytest_cache")]
            names += [os.path.relpath(os.path.join(base, f), PACK).replace(os.sep, "/") for f in files
                      if not f.endswith((".pyc", ".skill")) and f != ".DS_Store"]
        names = [n for n in names if n != ".claude/settings.local.json"]
    return sorted(n for n in set(names)               # fixtures are recorded market data, not code
                  if not n.startswith("tests/fixtures/") and os.path.isfile(os.path.join(PACK, n)))


class Router(unittest.TestCase):
    """nasdaq-data/llm_route.py: the only way a live API call gets its model."""

    def test_each_task_runs_on_its_model_and_effort(self):
        want = {"news": (HAIKU, "low"), "calendar": (HAIKU, "low"), "webhook": (HAIKU, "low"),
                "grade": (SONNET, "medium"), "confluence": (SONNET, "medium"), "decision": (SONNET, "medium"),
                "brief": (OPUS, "high"), "vision": (OPUS, "high"), "review": (OPUS, "high")}
        self.assertEqual({t: llm.route(t) for t in llm.TASKS}, want)
        for task in ("brief", "vision", "review"):
            self.assertEqual(llm.route(task, "medium"), (OPUS, "medium"))
        self.assertEqual(set(llm.MODELS), THREE)

    def test_any_other_effort_is_refused(self):
        for task, effort in (("news", "medium"), ("webhook", "high"), ("grade", "low"), ("decision", "high"),
                             ("confluence", "xhigh"), ("brief", "low"), ("review", "xhigh"), ("vision", "max")):
            with self.assertRaises(llm.RouteError, msg="%s at %s" % (task, effort)):
                llm.route(task, effort)

    def test_an_unknown_task_is_refused(self):
        for task in ("trade", "", None, "NEWS"):
            with self.assertRaises(llm.RouteError, msg=repr(task)):
                llm.route(task)

    def test_the_request_comes_from_the_rules(self):
        req = llm.request("decision", MSGS, schema=SCHEMA, system="Grade the setup.")
        self.assertEqual(req, {"model": SONNET, "max_tokens": 16000, "messages": MSGS, "system": "Grade the setup.",
                               "thinking": {"type": "adaptive"},
                               "output_config": {"effort": "medium",
                                                 "format": {"type": "json_schema", "schema": SCHEMA}}})
        self.assertEqual(llm.request("news", MSGS)["output_config"], {"effort": "low"})
        self.assertEqual(llm.request("review", MSGS, effort="medium")["max_tokens"], 64000)

    def test_a_caller_cannot_choose_the_model_or_reroute_it(self):
        for bad in ({"model": OPUS}, {"model": BANNED_ID}, {"fallbacks": "default"},
                    {"betas": ["server-side-fallback-2026-07-01"]}, {"output_config": {"effort": "max"}},
                    {"thinking": {"type": "disabled"}}, {"speed": "fast"}, {"temperature": 0},
                    {"extra_body": {"model": BANNED_ID}}, {"extra_headers": {"anthropic-beta": "x"}},
                    {"tools": [{"type": "advisor_20260301", "name": "advisor", "model": BANNED_ID}]},
                    {"tools": [{"type": "advisor_20260301", "name": "advisor"}]},
                    {"tools": [{"name": "levels", "model": OPUS, "input_schema": {"type": "object"}}]},
                    {"tools": ["levels"]}):
            with self.assertRaises(llm.RouteError, msg=str(bad)):
                llm.request("news", MSGS, **bad)

    def test_a_tool_of_the_callers_own_is_kept(self):
        tool = {"name": "levels", "description": "The day's key levels for a ticker.",
                "input_schema": {"type": "object", "properties": {"model": {"type": "string"}}}}
        self.assertEqual(llm.request("grade", MSGS, tools=[tool])["tools"], [tool])    # a "model" field of its own

    def test_a_call_sends_the_routed_request(self):
        api = Fake(reply(HAIKU, '{"ticker": "NVDA"}'))
        msg = llm.call(api, "news", MSGS)
        self.assertEqual(api.sent, [("create", llm.request("news", MSGS))])
        self.assertEqual(llm.text(msg), '{"ticker": "NVDA"}')

    def test_deep_tasks_stream(self):
        api = Fake(reply(OPUS, "Bias: bullish above the opening price."))
        llm.call(api, "brief", MSGS)
        self.assertEqual([kind for kind, _ in api.sent], ["stream"])
        self.assertEqual((api.sent[0][1]["model"], api.sent[0][1]["max_tokens"]), (OPUS, 64000))

    def test_an_answer_from_another_model_is_dropped(self):
        for served in ("claude-opus-4-8", "claude-sonnet-5", BANNED_ID, OPUS, SONNET + "x", "", None):
            with self.assertRaises(llm.RouteError, msg=repr(served)):
                llm.call(Fake(reply(served)), "grade", MSGS)
        llm.call(Fake(reply(SONNET + "-20261101")), "grade", MSGS)      # a dated spelling of the same model

    def test_a_refusal_is_no_decision(self):
        with self.assertRaises(llm.NoAnswer) as ctx:
            llm.ask_json(Fake(reply(SONNET, "", stop="refusal", category="cyber")), "decision", MSGS, SCHEMA)
        self.assertIn("cyber", str(ctx.exception))

    def test_an_unfinished_or_unreadable_decision_is_no_decision(self):
        for text, stop in (('{"take": tr', "max_tokens"), ("", "tool_use"), ("", "pause_turn"),
                           ('{"take": true}', None), ('{"take": true, "why": "x"} and more', "end_turn")):
            with self.assertRaises(llm.NoAnswer, msg="%r %s" % (text, stop)):
                llm.ask_json(Fake(reply(SONNET, text, stop=stop)), "decision", MSGS, SCHEMA)

    def test_a_structured_decision_is_read(self):
        api = Fake(reply(SONNET, '{"take": false, "why": "no displacement"}'))
        self.assertEqual(llm.ask_json(api, "decision", MSGS, SCHEMA), {"take": False, "why": "no displacement"})
        self.assertEqual(api.sent[0][1]["output_config"]["format"]["schema"], SCHEMA)

    def test_a_chart_screenshot_becomes_an_image_block(self):
        folder = tempfile.mkdtemp(prefix="nasdaq-chart-")
        png = os.path.join(folder, "nvda-5m.PNG")
        with open(png, "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\n")
        self.assertEqual(llm.image(png), {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                                      "data": "iVBORw0KGgo="}})
        with self.assertRaises(ValueError):
            llm.image(os.path.join(folder, "chart.pdf"))

    def test_the_sdk_is_loaded_only_when_a_call_is_made(self):
        with open(os.path.join(PACK, "nasdaq-data", "llm_route.py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        self.assertNotIn("anthropic", [a.name for n in top for a in n.names] +
                         [n.module for n in top if isinstance(n, ast.ImportFrom)])
        inside = [fn.name for fn in tree.body if isinstance(fn, ast.FunctionDef) for n in ast.walk(fn)
                  if isinstance(n, ast.Import) and any(a.name == "anthropic" for a in n.names)]
        self.assertEqual(inside, ["client"])


class Guard(unittest.TestCase):
    """.claude/hooks/model_guard.py: subagents, cloud sessions and scheduled tasks stay on the three."""

    def test_the_banned_model_and_every_other_are_denied(self):
        for tool, model in (("Agent", "fable"), ("Agent", BANNED_ID), ("Task", "Fable"), ("Agent", BANNED_ID + "[1m]"),
                            ("mcp__claude-code-remote__create_session", "claude-opus-4-8"),
                            ("mcp__claude-code-remote__update_trigger", "claude-sonnet-5"),
                            ("mcp__ccd_session__start_session", "claude-mythos-5-2"), ("Agent", ""), ("Agent", 5)):
            got = guard({"tool_name": tool, "tool_input": {"model": model, "prompt": "look"}})
            self.assertEqual(got and got[0], "deny", "%s %r" % (tool, model))
            self.assertIn("CLAUDE.md", got[1])

    def test_the_three_pass(self):
        for model in ("opus", "sonnet", "haiku", OPUS, SONNET, HAIKU, " Opus ", SONNET + "[1m]"):
            self.assertIsNone(guard({"tool_name": "Agent", "tool_input": {"model": model, "prompt": "x"}}), model)
        self.assertIsNone(guard({"tool_name": "Agent", "tool_input": {"subagent_type": "Explore", "prompt": "x"}}))
        self.assertIsNone(guard({"tool_name": "mcp__claude-code-remote__create_session", "tool_input": {"prompt": "x"}}))

    def test_a_subagent_whose_own_file_names_another_model_is_denied(self):
        project = tempfile.mkdtemp(prefix="guard-project-")
        folder = os.path.join(project, ".claude", "agents")
        write_agent(folder, "quick", "name: quick\nmodel: fable")
        write_agent(folder, "old", 'name: old\nmodel: "claude-opus-4-8"')
        write_agent(folder, "fine", "name: fine\nmodel: haiku")
        write_agent(folder, "plain", "name: plain\ndescription: no model line, so the pinned main model")
        write_agent(folder, "other-file", "name: kept\nmodel: inherit")

        def start(kind, **more):
            args = dict({"subagent_type": kind, "prompt": "x"}, **more)
            return guard({"tool_name": "Agent", "tool_input": args}, project)

        self.assertEqual(start("quick")[0], "deny")
        self.assertEqual(start("old")[0], "deny")
        for ok in ("fine", "plain", "kept", "not-defined-here"):
            self.assertIsNone(start(ok), ok)
        self.assertIsNone(start("quick", model="haiku"))       # a model named in the call wins over the file
        self.assertEqual(start("fine", model="fable")[0], "deny")

    def test_the_users_own_agents_are_checked_and_the_projects_win(self):
        home, project = tempfile.mkdtemp(prefix="guard-home-"), tempfile.mkdtemp(prefix="guard-project-")
        write_agent(os.path.join(home, ".claude", "agents"), "mine", "name: mine\nmodel: fable")
        write_agent(os.path.join(home, ".claude", "agents"), "shared", "name: shared\nmodel: fable")
        write_agent(os.path.join(project, ".claude", "agents"), "shared", "name: shared\nmodel: sonnet")
        self.assertEqual(guard({"tool_name": "Agent", "tool_input": {"subagent_type": "mine"}}, project, home)[0],
                         "deny")
        self.assertIsNone(guard({"tool_name": "Agent", "tool_input": {"subagent_type": "shared"}}, project, home))

    def test_this_projects_agents_pass(self):
        for name in AGENTS:
            self.assertIsNone(guard({"tool_name": "Agent", "tool_input": {"subagent_type": name, "prompt": "x"}},
                                    PACK), name)

    def test_a_call_it_cannot_read_is_denied(self):
        for bad in ("", "not json", "[1, 2]", '{"tool_name": "Agent", "tool_input": "x"}', '{"tool_name": "Agent"}'):
            got = guard(bad)
            self.assertEqual(got and got[0], "deny", bad)


class Settings(unittest.TestCase):
    """.claude/settings.json: the main session, the aliases, the model picker and the guard."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(PACK, ".claude", "settings.json"), encoding="utf-8") as fh:
            cls.cfg = json.load(fh)

    def test_the_session_and_the_aliases_are_pinned(self):
        cfg = self.cfg
        self.assertEqual(cfg["model"], OPUS)
        self.assertEqual({k: v for k, v in cfg["env"].items() if k.startswith("ANTHROPIC_DEFAULT_")},
                         {"ANTHROPIC_DEFAULT_OPUS_MODEL": OPUS, "ANTHROPIC_DEFAULT_SONNET_MODEL": SONNET,
                          "ANTHROPIC_DEFAULT_HAIKU_MODEL": HAIKU})
        self.assertEqual(set(cfg["availableModels"]), THREE)
        self.assertIs(cfg["enforceAvailableModels"], True)
        self.assertEqual(cfg["fallbackModel"], [SONNET])
        self.assertIs(cfg["switchModelsOnFlag"], False)
        self.assertNotIn("CLAUDE_CODE_SUBAGENT_MODEL", cfg["env"])     # one model for all subagents breaks the table

    def test_the_guard_runs_before_every_tool_that_takes_a_model(self):
        rows = [(e["matcher"], h) for e in self.cfg["hooks"]["PreToolUse"] for h in e["hooks"]
                if "model_guard.py" in h.get("command", "")]
        self.assertEqual(len(rows), 1)
        matcher, hook = rows[0]
        for tool in ("Agent", "Task", "mcp__claude-code-remote__create_session",
                     "mcp__claude-code-remote__update_trigger", "mcp__ccd_session__start_session"):
            self.assertTrue(re.search(matcher, tool), tool)
        for tool in ("Bash", "Read", "Edit", "TaskCreate", "SendMessage", "mcp__claude-code-remote__list_sessions"):
            self.assertFalse(re.search(matcher, tool), tool)
        self.assertEqual(hook["type"], "command")
        self.assertEqual(hook["onFailure"], "block")         # a guard that cannot run blocks the call
        self.assertIn('"$CLAUDE_PROJECT_DIR/.claude/hooks/model_guard.py"', hook["command"])


class Agents(unittest.TestCase):
    """.claude/agents/: one subagent per job in the CLAUDE.md table, each on its model."""

    @classmethod
    def setUpClass(cls):
        cls.front = {}
        folder = os.path.join(PACK, ".claude", "agents")
        for f in sorted(os.listdir(folder)):
            with open(os.path.join(folder, f), encoding="utf-8") as fh:
                head = fh.read().split("\n---", 1)[0]
            cls.front[f] = dict(re.findall(r"^([a-z-]+): *(.*)$", head, re.M))

    def test_each_agent_is_on_its_model(self):
        for f, front in self.front.items():
            self.assertEqual(f, front["name"] + ".md")
            self.assertTrue(front.get("description"), f)
        self.assertEqual({front["name"]: front.get("model") for front in self.front.values()}, AGENTS)

    def test_the_agents_that_report_cannot_edit(self):
        for name in ("auditor", "reviewer", "scout", "test-runner"):
            tools = [t.strip() for t in self.front[name + ".md"]["tools"].split(",")]
            self.assertTrue(tools, name)
            self.assertFalse(set(tools) & {"Edit", "Write", "NotebookEdit"}, name)


class Rules(unittest.TestCase):
    """CLAUDE.md states the rules the router, the settings and the agents carry out."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(PACK, "CLAUDE.md"), encoding="utf-8") as fh:
            cls.lines = fh.read().splitlines()
        cls.text = "\n".join(cls.lines)

    def test_the_ban_is_stated(self):
        self.assertIn("Never use Claude Fable 5.2 (`%s`)" % BANNED_ID, self.text)
        self.assertIn("nasdaq-data/llm_route.py", self.text)

    def test_the_api_table_matches_the_router(self):
        for tier, (model, efforts) in llm.TIERS.items():
            tasks = sorted(t for t, x in llm.TASKS.items() if x == tier)
            rows = [r for r in self.lines if r.startswith("| `%s` |" % model)
                    and all("`%s`" % t in r for t in tasks)]
            self.assertEqual(len(rows), 1, model)
            for effort in efforts:
                self.assertIn("`%s`" % effort, rows[0])

    def test_the_subagent_table_matches_the_agents(self):
        for alias in ("opus", "sonnet", "haiku"):
            rows = [r for r in self.lines if r.startswith("| `%s` |" % alias)]
            self.assertEqual(len(rows), 1, alias)
            for name, model in AGENTS.items():
                if model == alias:
                    self.assertIn("`%s`" % name, rows[0])


class Partner(unittest.TestCase):
    """PARTNER.md, ChatGPT's brief: its limits, and the alerts, commands and battery rule it tells it about,
    which must stay the tool's own (CLAUDE.md: keep PARTNER.md true when the tool changes)."""

    @classmethod
    def setUpClass(cls):
        def read(rel):
            with open(os.path.join(PACK, rel), encoding="utf-8") as fh:
                return fh.read()
        cls.read = staticmethod(read)
        cls.text = read("PARTNER.md")
        cls.src = read("nasdaq-data/day.py") + read("nasdaq-data/models.py")

    def test_its_limits(self):
        for line in ("Tell the user what to buy or sell", "Suggest a trading method outside the study guide",
                     "Place, change or cancel an order", "Change the tool's code or settings",
                     "`trader-us/config.json`", "the ntfy topic", "You see only what the user pastes"):
            self.assertIn(line, self.text)
        self.assertIn("`PARTNER.md` is its brief", self.read("CLAUDE.md"))

    def alert_table(self):
        """The alerts PARTNER.md's table names: its first column, split at commas, without NASDAQ and (a stock)."""
        part = self.text.split("## The phone alerts", 1)[1].split("\n## ", 1)[0]
        names = set()
        for line in part.splitlines():
            if line.startswith("| NASDAQ"):
                for name in line.split("|")[1].replace("(a stock)", "").split(","):
                    name = name.strip()
                    names.add(name[len("NASDAQ "):] if name.startswith("NASDAQ ") else name)
        return names

    def sent_by(self, rel):
        """The fixed alert titles a file sends: the NASDAQ strings in the titles of its notify calls."""
        names = set()
        for node in ast.walk(ast.parse(self.read(rel))):
            if isinstance(node, ast.Call) and node.args and \
                    getattr(node.func, "id", getattr(node.func, "attr", None)) == "notify":
                for c in ast.walk(node.args[0]):
                    if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value.startswith("NASDAQ "):
                        name = c.value[len("NASDAQ "):].replace("%d", "(n)").replace("%s", "").strip()
                        if name:
                            names.add(name)
        return names

    def trade_events(self):
        """The trade alerts of models.event_text, which day.py sends as "NASDAQ <title>": each title's words
        before its colon (after it, when the stock comes first), without the stock."""
        tree = ast.parse(self.read("nasdaq-data/models.py"))
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "event_text")
        names = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) and node.value.elts:
                title = node.value.elts[0]
                fmt = title.left if isinstance(title, ast.BinOp) else title
                if isinstance(fmt, ast.Constant) and isinstance(fmt.value, str):
                    words = [w.strip() for w in fmt.value.replace("%s", "").replace("%%", "%").split(":")]
                    names.add(next(w for w in words if w))
        return names

    def test_its_alert_table_is_the_daily_jobs_alerts(self):
        named, sent = self.alert_table(), self.sent_by("nasdaq-data/day.py") | self.trade_events()
        self.assertGreater(len(sent), 30)
        self.assertIn("NASDAQ %s", self.src)          # day.py sends event_text's titles behind "NASDAQ "
        self.assertEqual(sorted(sent - named), [], "alerts the daily job sends that PARTNER.md's table leaves out")
        self.assertEqual(sorted(named - sent), [], "alerts in PARTNER.md's table that the daily job does not send")

    def test_it_names_the_alerts_of_the_tools_run_by_hand(self):
        for rel in ("nasdaq-entry/entry.py", "nasdaq-alerts/alerts.py"):
            sent = self.sent_by(rel)
            self.assertTrue(sent, rel)
            for name in sent:
                self.assertIn("NASDAQ " + name, self.text, "%s sends NASDAQ %s, which PARTNER.md does not name"
                              % (rel, name))
            self.assertIn("`%s`" % rel, self.text)

    def test_its_commands_exist(self):
        cmds = re.findall(r"`python3 ([\w./-]+\.py)(?: (\w+))?`", self.text)
        self.assertEqual(len(cmds), 6)
        for path, sub in cmds:
            code = self.read(path)
            if sub:
                self.assertIn('"%s"' % sub, code, "%s has no %s" % (path, sub))

    def test_its_battery_rule_is_the_tools(self):
        day = load("nasdaq-data", "day")
        self.assertIn("plugged in or above %d%% battery" % day.BATTERY_OK, self.text)
        self.assertIn("battery at %d%% or less" % day.BATTERY_OK, self.text)


class Everywhere(unittest.TestCase):
    """No file names the banned model, model IDs live only with the rules, and the API is reached only
    through the router."""

    HOMES = ("CLAUDE.md", ".claude/settings.json", ".claude/hooks/model_guard.py", "nasdaq-data/llm_route.py", THIS)

    @classmethod
    def setUpClass(cls):
        cls.texts = {}
        for rel in project_files():
            with open(os.path.join(PACK, rel), "rb") as fh:
                cls.texts[rel] = fh.read().decode("utf-8", "replace")

    def test_the_scan_sees_the_whole_project(self):
        for rel in ("CLAUDE.md", "README.md", "nasdaq-data/models.py", ".claude/settings.json",
                    ".claude/agents/architect.md", ".claude-plugin/plugin.json", THIS):
            self.assertIn(rel, self.texts)

    def test_no_file_names_the_banned_model(self):
        for rel, text in self.texts.items():
            if rel in ("CLAUDE.md", THIS):
                continue
            m = re.search("fable", text, re.I)
            self.assertIsNone(m, "%s: %r (CLAUDE.md allows opus, sonnet and haiku only)"
                              % (rel, m and text[max(0, m.start() - 40):m.end() + 40]))

    def test_model_ids_appear_only_where_the_rules_live(self):
        for rel, text in self.texts.items():
            ids = {m.rstrip(".-").lower() for m in re.findall(r"claude-(?:opus|sonnet|haiku|fable|mythos)-[0-9][\w.-]*",
                                                               text, re.I)}
            if not ids:
                continue
            self.assertIn(rel, self.HOMES, "%s names %s: models are named only in CLAUDE.md and the router"
                          % (rel, sorted(ids)))
            if rel == "CLAUDE.md":
                self.assertEqual(ids - THREE, {BANNED_ID})
            elif rel != THIS:
                self.assertLessEqual(ids, THREE, rel)

    def test_the_api_is_reached_only_through_the_router(self):
        door = re.compile(r"^\s*(?:import|from)\s+anthropic\b|\.messages\.(?:create|stream|parse|count_tokens)\(|"
                          r"api\.anthropic\.com|x-api-key|anthropic-version", re.M | re.I)
        for rel, text in self.texts.items():
            if rel in ("nasdaq-data/llm_route.py", THIS):
                continue
            m = door.search(text)
            self.assertIsNone(m, "%s reaches the Claude API without nasdaq-data/llm_route.py: %r"
                              % (rel, m and m.group(0)))


class Updater(unittest.TestCase):
    """update.py brings the model rules too, and never the user's own Claude settings."""

    def test_the_model_rules_are_part_of_the_update(self):
        for rel in ("CLAUDE.md", "PARTNER.md", ".claude/settings.json", ".claude/hooks/model_guard.py",
                    ".claude/agents/scout.md"):
            self.assertTrue(update.allowed(rel), rel)
        for rel in (".claude/settings.local.json", ".claude/agents/more/x.md", ".claude/commands/x.md", ".claude",
                    ".claude/hooks", ".claude/../trader-us/config.json", "trader-us/config.json"):
            self.assertFalse(update.allowed(rel), rel)

    def test_an_update_copies_the_rules_and_keeps_the_users_settings(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("nasdaq-trader-main/CLAUDE.md", "rules")
            z.writestr("nasdaq-trader-main/.claude/settings.json", "{}")
            z.writestr("nasdaq-trader-main/.claude/settings.local.json", '{"theirs": true}')
            z.writestr("nasdaq-trader-main/.claude/agents/scout.md", "---\nname: scout\n---\n")
        root = tempfile.mkdtemp(prefix="nasdaq-update-")
        os.makedirs(os.path.join(root, ".claude"))
        with open(os.path.join(root, ".claude", "settings.local.json"), "w", encoding="utf-8") as fh:
            fh.write('{"mine": true}')
        changed, added = update.install(buf.getvalue(), root)
        self.assertEqual((changed, sorted(added)), ([], [".claude/agents/scout.md", ".claude/settings.json", "CLAUDE.md"]))
        with open(os.path.join(root, ".claude", "settings.local.json"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), '{"mine": true}')


if __name__ == "__main__":
    unittest.main()
