"""End-to-end CLI tests and Agent Skill format checks."""

import json
import os
import re
import unittest
import zipfile

from helpers import EXAMPLES, ROOT, SKILL_DIR, example, fixture, read, run_cli

ALLOWED_FRONTMATTER = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "SKILL.md must start with YAML frontmatter"
    fields, current = {}, None
    for line in m.group(1).splitlines():
        if re.match(r"^[A-Za-z][\w-]*:", line):
            key, _, value = line.partition(":")
            current = key.strip()
            fields[current] = value.strip()
        elif current and line.startswith("  "):
            fields[current] = (fields[current] + "\n" + line).strip()
    return fields, text[m.end():]


class SkillFormatTests(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(SKILL_DIR, "SKILL.md"))
        self.fm, self.body = parse_frontmatter(self.text)

    def test_required_fields(self):
        self.assertEqual(self.fm["name"], "token-goblin")
        self.assertTrue(self.fm["description"])

    def test_only_allowed_fields(self):
        self.assertLessEqual(set(self.fm), ALLOWED_FRONTMATTER)

    def test_name_rules(self):
        name = self.fm["name"]
        self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(name), 64)
        self.assertEqual(name, os.path.basename(SKILL_DIR))

    def test_description_rules(self):
        desc = self.fm["description"]
        self.assertLessEqual(len(desc), 1024)
        self.assertNotIn("<", desc)
        self.assertNotIn(">", desc)

    def test_compatibility_length(self):
        self.assertLessEqual(len(self.fm.get("compatibility", "")), 500)

    def test_body_is_reasonably_short(self):
        self.assertLess(len(self.body.splitlines()), 500)

    def test_referenced_files_exist(self):
        refs = set(re.findall(r"`((?:references|scripts)/[\w./-]+)`", self.body))
        self.assertTrue(refs)
        for ref in refs:
            self.assertTrue(os.path.exists(os.path.join(SKILL_DIR, ref)), ref)

    def test_marketplace_points_at_skill(self):
        data = json.loads(read(os.path.join(ROOT, ".claude-plugin", "marketplace.json")))
        skills = [s for p in data["plugins"] for s in p["skills"]]
        self.assertIn("./skills/token-goblin", skills)

    def test_scripts_use_only_stdlib(self):
        allowed_third_party = {"anthropic"}  # optional, imported lazily inside measure()
        local = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(SKILL_DIR, "scripts"))}
        import sys
        stdlib = getattr(sys, "stdlib_module_names", None)
        for fname in os.listdir(os.path.join(SKILL_DIR, "scripts")):
            if not fname.endswith(".py"):
                continue
            src = read(os.path.join(SKILL_DIR, "scripts", fname))
            for mod in re.findall(r"^\s*(?:import|from)\s+([\w]+)", src, re.M):
                if mod in local or mod in allowed_third_party or mod == "__future__":
                    continue
                if stdlib is not None:
                    self.assertIn(mod, stdlib, "{} imports non-stdlib {}".format(fname, mod))


class ZipTests(unittest.TestCase):
    def test_dist_zip_matches_skill_dir(self):
        path = os.path.join(ROOT, "dist", "token-goblin.zip")
        self.assertTrue(os.path.exists(path), "run: python3 tools/build_zip.py")
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
            self.assertIn("token-goblin/SKILL.md", names)
            for dirpath, _, files in os.walk(SKILL_DIR):
                for f in files:
                    if f.endswith(".pyc") or "__pycache__" in dirpath:
                        continue
                    full = os.path.join(dirpath, f)
                    arc = "token-goblin/" + os.path.relpath(full, SKILL_DIR).replace(os.sep, "/")
                    self.assertIn(arc, names)
                    with open(full, "rb") as fh:
                        self.assertEqual(zf.read(arc), fh.read(),
                                         "{} is stale; run python3 tools/build_zip.py".format(arc))


class CliTests(unittest.TestCase):
    def test_help_and_version(self):
        code, out, _ = run_cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("codemap", out)
        code, out, _ = run_cli("version")
        self.assertIn("TokenGoblin", out)

    def test_unknown_command(self):
        code, _, err = run_cli("explode")
        self.assertEqual(code, 2)
        self.assertIn("Unknown command", err)

    def test_estimate_text_json(self):
        code, out, _ = run_cli("estimate", "--text", "Hello, world!", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["results"][0]["estimate"]["kind"], "estimate")

    def test_guard_exit_codes(self):
        good = run_cli("guard", example("05-caught-by-the-guard", "original.md"),
                       example("05-caught-by-the-guard", "good-rewrite.md"))
        bad = run_cli("guard", example("05-caught-by-the-guard", "original.md"),
                      example("05-caught-by-the-guard", "bad-rewrite.md"))
        self.assertEqual(good[0], 0)
        self.assertIn("PASS", good[1])
        self.assertEqual(bad[0], 1)
        self.assertIn("FAIL", bad[1])

    def test_report_json(self):
        code, out, _ = run_cli("report", fixture("conversation.md"), fixture("summary_good.md"), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["guard"]["verdict"], "PASS")

    def test_dupes_and_clean_run(self):
        self.assertEqual(run_cli("dupes", example("01-system-prompt", "original.md"))[0], 0)
        self.assertEqual(run_cli("clean", example("03-noisy-bug-report", "original.md"), "--json")[0], 0)

    def test_ledger_check(self):
        code, out, _ = run_cli("ledger", fixture("conversation.md"), "--check", fixture("summary_bad.md"))
        self.assertEqual(code, 1)
        self.assertIn("Ledger Check", out)

    def test_codemap_cli(self):
        code, out, _ = run_cli("codemap", fixture("sample_repo"), "--task", "rate limiter", "--budget", "800")
        self.assertEqual(code, 0)
        self.assertIn("rate_limiter.py", out)
        code, _, _ = run_cli("codemap", fixture("does-not-exist"), "--task", "x")
        self.assertEqual(code, 2)


class ExampleTests(unittest.TestCase):
    """Every published example must hold up to the guard and keep its claims honest."""

    PAIRS = [
        ("01-system-prompt", "original.md", "optimized.md"),
        ("02-chat-handoff", "conversation.md", "summary.md"),
        ("03-noisy-bug-report", "original.md", "cleaned.md"),
        ("05-caught-by-the-guard", "original.md", "good-rewrite.md"),
    ]

    def test_examples_pass_guard_and_save_tokens(self):
        import tg_guard
        import tg_estimate
        for folder, a, b in self.PAIRS:
            original, optimized = read(example(folder, a)), read(example(folder, b))
            self.assertNotEqual(tg_guard.verify(original, optimized)["verdict"], "FAIL", folder)
            self.assertLess(tg_estimate.tokens(optimized), tg_estimate.tokens(original), folder)

    def test_examples_readme_labels_numbers_as_estimates(self):
        text = read(os.path.join(EXAMPLES, "README.md"))
        self.assertIn("ESTIMATE", text)


if __name__ == "__main__":
    unittest.main()
