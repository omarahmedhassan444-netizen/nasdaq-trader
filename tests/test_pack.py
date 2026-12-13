"""The NASDAQ pack's shape and its safety rules: fourteen skills, the plugin, no order code, Python 3.8."""

import ast
import importlib.util
import json
import os
import re
import unittest

from _load import FIX, PACK, ROOT, SKILLS

# skills on the way to an order carry the safety block
ORDER_PATH = ["nasdaq-data", "nasdaq-scanner", "nasdaq-entry", "nasdaq-exit", "nasdaq-timemachine",
              "nasdaq-budget", "nasdaq-risk", "nasdaq-broker", "nasdaq-alerts", "nasdaq-insiders"]
# broker and order APIs this pack never touches
ORDER_APIS = ["alpaca", "place_stock_order", "submit_order", "ibapi", "ib_insync", "robin_stocks", "tdameritrade",
              "schwab", "tradier", "webull", "/v2/orders", "api.etrade"]
V1_ONLY = ["trader-" + x for x in ("copycat", "screener", "tax", "rebalance")]   # built, so this file passes


def frontmatter(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return (m.group(1) if m else ""), text


def pack_files(exts=(".md", ".py", ".json", ".txt", ".xml", ".atom", ".pine")):
    for base, dirs, files in os.walk(PACK):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "trader-us")]
        for f in files:
            if f.endswith(exts):
                yield os.path.join(base, f)


def tools():
    for s in SKILLS:
        for f in sorted(os.listdir(os.path.join(PACK, s))):
            if f.endswith(".py"):
                yield s, f, os.path.join(PACK, s, f)


class Pack(unittest.TestCase):
    def test_fourteen_skill_folders(self):
        found = sorted(d for d in os.listdir(PACK) if os.path.isfile(os.path.join(PACK, d, "SKILL.md")))
        self.assertEqual(found, sorted(SKILLS))
        self.assertEqual(len(found), 14)

    def test_frontmatter_name_and_description(self):
        for s in SKILLS:
            fm, text = frontmatter(os.path.join(PACK, s, "SKILL.md"))
            self.assertIn("name: %s\n" % s, fm + "\n", s)
            self.assertRegex(fm, r"description: ", s)
            desc = " ".join(fm.split("description:", 1)[1].split("argument-hint:")[0].replace(">-", "").split())
            self.assertGreater(len(desc), 200, "%s description is too thin" % s)
            self.assertLess(len(desc), 1024, "%s description is too long for a skill" % s)
            self.assertGreater(len(text.splitlines()), 60, s)
            self.assertNotIn("\n\n\n", text, s)

    def test_every_command_in_a_skill_names_a_real_script(self):
        for s in SKILLS:
            _, text = frontmatter(os.path.join(PACK, s, "SKILL.md"))
            scripts = re.findall(r'\$\{CLAUDE_SKILL_DIR\}/([\w.\-/]+)', text)
            self.assertTrue(scripts, s)
            for rel in scripts:
                self.assertTrue(os.path.isfile(os.path.join(PACK, s, rel)), "%s names %s" % (s, rel))

    def test_order_path_skills_carry_the_safety_block(self):
        for s in ORDER_PATH:
            _, text = frontmatter(os.path.join(PACK, s, "SKILL.md"))
            low = " ".join(text.lower().split())
            for line in ("not financial advice", "yes", "paper", "never ask for logins, passwords, pins",
                         "the 5-minute rule", "late: skip it", "no options, margin borrowing, short selling"):
                self.assertIn(line, low, "%s: %s" % (s, line))

    def test_the_backtest_result_is_stated(self):
        # the models show no edge in their backtest: few setups fill with the heads-up; the pack says so plainly
        def read(*rel):
            with open(os.path.join(PACK, *rel), encoding="utf-8") as fh:
                return " ".join(fh.read().split())
        data = read("nasdaq-data", "SKILL.md")
        for line in ("53 passed every rule", "only 2 filled", "8 sent, 1 filled", "no evidence of an edge"):
            self.assertIn(line, data)
        readme = read("README.md")
        for line in ("There is no evidence of an edge.", "**8 sent**", "**1 filled: -1.17R, -$7.55**", "lost 3.7R",
                     "Choosing a broker: what to check"):
            self.assertIn(line, readme)
        self.assertIn("2 filled with the 5-minute heads-up", read("nasdaq-data", "app-skill.md"))
        for s in ORDER_PATH:
            self.assertIn("too few filled trades in their backtest to show an edge", read(s, "SKILL.md"), s)

    def test_the_guide_is_the_only_method(self):
        # the opening-range breakout and its buy stop are gone: every entry is one of the four models' limits
        for s in SKILLS:
            _, text = frontmatter(os.path.join(PACK, s, "SKILL.md"))
            for old in ("BUY STOP", "buy stop", "--engine", "backtest.py", "paper.py", "opening-range rule"):
                self.assertNotIn(old, text, "%s: %s" % (s, old))
        for f in ("README.md", os.path.join("nasdaq-data", "app-skill.md")):
            with open(os.path.join(PACK, f), encoding="utf-8") as fh:
                text = fh.read()
            for old in ("buy stop", "--engine", "backtest.py", "paper.py", "opening-range rule"):
                self.assertNotIn(old, text, "%s: %s" % (f, old))
        for gone in ("backtest.py", "paper.py"):
            self.assertFalse(os.path.exists(os.path.join(PACK, "nasdaq-data", gone)), gone)

    def test_plugin_manifest(self):
        with open(os.path.join(PACK, ".claude-plugin", "plugin.json")) as fh:
            plugin = json.load(fh)
        self.assertEqual(plugin["name"], "nasdaq-trader")
        self.assertEqual(plugin["skills"], "./")
        self.assertIn("nasdaq-trader", plugin["repository"])
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json")) as fh:
            market = json.load(fh)
        self.assertEqual(market["name"], "nasdaq-trader")
        self.assertEqual([p["name"] for p in market["plugins"]], ["nasdaq-trader"])   # this pack, nothing else
        self.assertEqual(market["plugins"][0]["source"], "./")

    def test_standalone_no_other_tool_is_referenced(self):
        # its own project: no path, file or install line of any other tool pack
        other = ("day-" + "trader-skill", "trader-" + "egx", "egx_" + "data", "@day-" + "trader")
        for dirpath, dirnames, files in os.walk(PACK):
            dirnames[:] = [d for d in dirnames if d not in ("fixtures", ".git", "__pycache__")]
            for f in files:
                if not f.endswith((".py", ".md", ".json", ".txt")):
                    continue
                with open(os.path.join(dirpath, f), encoding="utf-8") as fh:
                    text = fh.read()
                for o in other:
                    self.assertNotIn(o, text, os.path.join(dirpath, f))

    def test_readme_has_the_install_and_every_skill(self):
        with open(os.path.join(PACK, "README.md"), encoding="utf-8") as fh:
            readme = " ".join(fh.read().split())
        for line in ("/plugin install nasdaq-trader@nasdaq-trader", "python3 -m unittest discover -s tests",
                     "Cairo",
                     "Cboe One", "## Fine print", "not financial advice"):
            self.assertIn(line, readme)
        for s in SKILLS:
            self.assertIn("/" + s, readme, s)

    def test_safe_defaults_in_the_example_config(self):
        with open(os.path.join(PACK, "nasdaq-budget", "config.example.json")) as fh:
            cfg = json.load(fh)
        self.assertIs(cfg["paper"], True)
        self.assertIs(cfg["require_paper_edge"], True)
        self.assertIs(cfg["require_stop"], True)
        self.assertIs(cfg["manual"], True)
        self.assertIs(cfg["earnings_blackout"], True)
        for k in ("allow_options", "allow_margin", "allow_short"):
            self.assertIs(cfg[k], False, k)
        self.assertEqual((cfg["no_entries_before"], cfg["no_entries_after"], cfg["flat_by"]),
                         ("09:35", "15:30", "15:50"))
        self.assertEqual(cfg["account_type"], "cash")
        self.assertEqual(cfg["sec_user_agent"], "")
        self.assertEqual(cfg["notify_ntfy_topic"], "")

    def test_no_order_api_and_no_credentials(self):
        for s, f, path in tools():
            with open(path, encoding="utf-8") as fh:
                low = fh.read().lower()
            for api in ORDER_APIS:
                self.assertNotIn(api, low, "%s/%s mentions %s" % (s, f, api))
            for word in ("getpass", "api_secret", "password=", "apca-api"):
                self.assertNotIn(word, low, "%s/%s" % (s, f))

    def test_only_stdlib_and_websocket(self):
        allowed_third_party = {"websocket"}
        local = {"us_data", "rule", "pool", "entry", "exit", "timemachine", "size", "check", "ticket",
                 "alerts", "scan", "news", "facts", "insiders", "day", "update", "stock", "modeltest",
                 "ict", "bias", "models", "newsday", "official", "journal", "playbook", "tradelog", "llm_route"}
        import sys
        std = set(getattr(sys, "stdlib_module_names", ())) or None
        for s, f, path in tools():
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    names = [node.module.split(".")[0]]
                for n in names:
                    if n in local or n in allowed_third_party or n == "__future__":
                        continue
                    if (s, f, n) == ("nasdaq-data", "llm_route.py", "anthropic"):
                        continue    # the Claude SDK, imported only inside client() (tests/test_model_routing.py)
                    if std is not None:
                        self.assertIn(n, std, "%s/%s imports %s" % (s, f, n))

    def test_every_tool_parses_as_python_3_8(self):
        for s, f, path in tools():
            with open(path, encoding="utf-8") as fh:
                src = fh.read()
            try:
                ast.parse(src, feature_version=(3, 8))
            except TypeError:       # Python 3.7 has no feature_version
                ast.parse(src)
            for bad in ("import zoneinfo", "from zoneinfo", ".removeprefix(", ".removesuffix(", "functools.cache)"):
                self.assertNotIn(bad, src, "%s/%s" % (s, f))
            self.assertNotRegex(src, r"(?m)^\s+match \w+.*:$", "%s/%s" % (s, f))
            for bad in ("list[", "dict[", "tuple[", "set["):
                self.assertNotRegex(src, r"(?<![\w.\"'])%s" % re.escape(bad), "%s/%s" % (s, f))

    def test_no_em_dashes_no_personal_email_no_v1_names(self):
        for path in pack_files():
            rel = os.path.relpath(path, PACK)
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if not path.startswith(FIX):
                self.assertNotIn("\u2014", text, rel)
            self.assertNotIn("jakeschincariol" + "@" + "gmail.com", text, rel)
            if not path.startswith(FIX):      # no real email address anywhere: examples use example.com
                for addr in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text):
                    self.assertTrue(addr.endswith("@example.com"), "%s: %s" % (rel, addr))
            if not rel.startswith("tests" + os.sep):
                for old in V1_ONLY:
                    self.assertNotIn(old, text, rel)

    def test_the_sec_gets_a_generic_name_by_default(self):
        with open(os.path.join(PACK, "nasdaq-data", "us_data.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn('"nasdaq-trader-skill personal-research admin@example.com"', src)

    def test_the_updater_only_knows_this_project(self):
        # it downloads this repository only and keeps the user's own folder
        with open(os.path.join(PACK, "nasdaq-data", "update.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn('REPO = "omarahmedhassan444-netizen/nasdaq-trader"', src)
        self.assertIn('KEEP = ("trader-us/",)', src)


class AppSkill(unittest.TestCase):
    """make_skill.py: the whole pack as one skill file the Claude app accepts."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        import zipfile
        spec = importlib.util.spec_from_file_location("nasdaq_make_skill",
                                                      os.path.join(PACK, "nasdaq-data", "make_skill.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cls.out = tempfile.mkdtemp(prefix="nasdaq-skill-")
        path, _ = mod.build(cls.out)
        with zipfile.ZipFile(path) as z:
            cls.files = {n: z.read(n).decode("utf-8", "replace") for n in z.namelist()}

    def test_one_skill_md_at_the_top_and_fourteen_guides(self):
        skill_mds = [n for n in self.files if n.endswith("SKILL.md")]
        self.assertEqual(skill_mds, ["nasdaq-trader/SKILL.md"])
        guides = sorted(n.split("/")[1] for n in self.files if n.endswith("/GUIDE.md"))
        self.assertEqual(guides, sorted(SKILLS))
        self.assertTrue(all(n.startswith("nasdaq-trader/") for n in self.files))

    def test_the_top_skill_passes_the_upload_rules(self):
        fm, text = frontmatter(os.path.join(PACK, "nasdaq-data", "app-skill.md"))
        self.assertIn("name: nasdaq-trader\n", fm + "\n")
        desc = " ".join(fm.split("description:", 1)[1].split("license:")[0].replace(">-", "").split())
        self.assertLess(len(desc), 1024)
        self.assertNotRegex(desc, "[<>]")
        keys = set(re.findall(r"^([a-z-]+):", fm, re.M))
        self.assertLessEqual(keys, {"name", "description", "license", "allowed-tools", "metadata", "compatibility"})
        for s in SKILLS:
            self.assertIn("`%s/GUIDE.md`" % s, text, s)
        for rule in ("Nothing here places an order", "PAPER", "5-minute rule", "Cairo", "LATE"):
            self.assertIn(rule, text)

    def test_the_guides_name_real_scripts_from_the_project_folder(self):
        for s in SKILLS:
            text = self.files["nasdaq-trader/%s/GUIDE.md" % s]
            self.assertNotIn("CLAUDE_SKILL_DIR", text, s)
            scripts = re.findall(r'python3 "?(nasdaq-[\w.\-/]+\.py)', text)
            self.assertTrue(scripts, s)
            for rel in scripts:
                self.assertIn("nasdaq-trader/" + os.path.normpath(rel).replace(os.sep, "/"), self.files,
                              "%s names %s" % (s, rel))
        top = self.files["nasdaq-trader/SKILL.md"]
        for rel in re.findall(r"python3 (nasdaq-[\w.\-/]+\.py)", top):
            self.assertIn("nasdaq-trader/" + rel, self.files, rel)

    def test_only_the_pack_goes_in(self):
        for n in self.files:
            self.assertFalse(re.search(r"/(tests|trader-us|\.git|\.claude-plugin|__pycache__)/", n), n)
            self.assertFalse(n.endswith((".pyc", "app-skill.md")), n)
        for f in ("README.md", "LICENSE", "nasdaq-data/us_data.py", "nasdaq-data/calendar.json",
                  "nasdaq-budget/config.example.json"):
            self.assertIn("nasdaq-trader/" + f, self.files)


if __name__ == "__main__":
    unittest.main()
