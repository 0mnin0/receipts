"""Checks on the repository itself: skill format, wording rules, script rules, example ledgers."""

import ast
import glob
import json
import os
import re
import sys
import unittest

from helpers import EXAMPLES, QUOTE, RENDER, ROOT, SCRIPTS, SKILL, VERIFY, read, run

import receipts_verify

ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
BANNED = re.compile(r"(?<!\w)(free|guarantee|guaranteed)(?!\w)", re.IGNORECASE)
EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\U0000FE0F\U0000200D]")
TEXT_SUFFIXES = (".md", ".py", ".yml", ".json", ".svg", ".txt")
STATUSES = ("confirmed", "differs", "outdated", "behind a paywall", "no source found", "not checkable")


def repo_files(*parts):
    for current, dirs, files in os.walk(os.path.join(ROOT, *parts)):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name.endswith(TEXT_SUFFIXES):
                yield os.path.join(current, name)


class SkillFormat(unittest.TestCase):
    """Agent Skills specification: https://agentskills.io/specification"""

    def setUp(self):
        self.text = read(os.path.join(SKILL, "SKILL.md"))
        block = re.match(r"^---\n(.*?)\n---\n", self.text, re.DOTALL).group(1)
        self.meta = dict(re.findall(r"^([\w-]+):[ ]?(.*)$", block, re.MULTILINE))

    def test_frontmatter(self):
        self.assertLessEqual(set(self.meta), ALLOWED_FRONTMATTER)
        self.assertEqual(self.meta["name"], os.path.basename(SKILL))
        self.assertTrue(1 <= len(self.meta["description"]) <= 1024)
        self.assertLessEqual(len(self.meta["compatibility"]), 500)
        self.assertNotRegex(self.meta["description"], r"[<>]|: ")

    def test_description_has_the_trigger_phrases(self):
        for phrase in ("fact-check this", "where is this number from", "statistics", "quotes", "before it is published"):
            self.assertIn(phrase, self.meta["description"])

    def test_length_and_links(self):
        self.assertLessEqual(len(self.text.splitlines()), 150)
        for folder in ("references", "scripts"):
            for name in os.listdir(os.path.join(SKILL, folder)):
                if name.endswith(".md") or name in ("receipts_extract.py", "receipts_quote_check.py",
                                                   "receipts_verify.py", "receipts_render.py"):
                    self.assertIn("%s/%s" % (folder, name), self.text)
        for name in re.findall(r"(?:references|scripts)/[\w.-]+\.\w+", self.text):
            self.assertTrue(os.path.isfile(os.path.join(SKILL, name)), name)

    def test_ledger_example_in_the_reference_is_valid(self):
        text = read(os.path.join(SKILL, "references", "ledger.md"))
        example = json.loads(re.search(r"```json\n(.*?)```", text, re.DOTALL).group(1))
        result = receipts_verify.verify(example, ".", pages=False)
        self.assertEqual(result.findings, [])

    def test_core_rule_comes_first_and_statuses_are_exact(self):
        self.assertLess(self.text.index("no source, no number"), self.text.index("## Steps"))
        for status in STATUSES:
            self.assertIn("| %s |" % status, self.text)


class Wording(unittest.TestCase):
    def test_banned_words(self):
        for path in [os.path.join(ROOT, "README.md")] + list(repo_files("skills")):
            for number, line in enumerate(read(path).splitlines(), start=1):
                self.assertIsNone(BANNED.search(line), "%s:%d %s" % (os.path.relpath(path, ROOT), number, line))

    def test_no_emojis(self):
        for path in repo_files():
            self.assertIsNone(EMOJI.search(read(path)), os.path.relpath(path, ROOT))

    def test_example_texts_are_labelled(self):
        inputs = glob.glob(os.path.join(EXAMPLES, "*", "INPUT.md"))
        self.assertGreaterEqual(len(inputs), 2)
        for path in inputs:
            self.assertIn("Example text written for this repo", read(path).splitlines()[0])

    def test_number_of_tamperings_in_readme_is_true(self):
        """Our own number needs a receipt, too."""
        import test_verify
        stated = re.search(r"bends a correct ledger in (\d+) ways", read(os.path.join(ROOT, "README.md"))).group(1)
        self.assertEqual(int(stated), len(test_verify.TAMPERED))

    def test_relative_links_in_readme_work(self):
        for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", read(os.path.join(ROOT, "README.md"))):
            self.assertTrue(os.path.exists(os.path.join(ROOT, target)), target)


class Examples(unittest.TestCase):
    def test_ledgers_from_1_0_0_still_pass_unchanged(self):
        """The example ledgers were written for 1.0.0. They must not need any of the fields added since."""
        new = {"blocked", "origin", "file_name", "pdf_page", "scan"}
        for name in ("year-end-post", "short-note"):
            path = os.path.join(EXAMPLES, name, "receipts.json")
            keys = set(re.findall(r'"(\w+)":', read(path)))
            self.assertFalse(keys & new, name)
            for script in (VERIFY, RENDER):
                code, out, err = run(script, path, "--no-pages")
                self.assertEqual(code, 0, out + err)

    def test_example_ledgers_still_match_their_texts(self):
        ledgers = glob.glob(os.path.join(EXAMPLES, "*", "receipts.json"))
        self.assertTrue(ledgers)
        for path in ledgers:
            code, out, err = run(VERIFY, path, "--no-pages")
            self.assertEqual(code, 0, out + err)


class Scripts(unittest.TestCase):
    NETWORK = {"socket", "urllib", "http", "ftplib", "smtplib", "requests", "ssl", "asyncio", "subprocess", "ctypes"}
    WRITES = {"remove", "unlink", "rename", "replace", "rmdir", "removedirs", "makedirs", "mkdir", "rmtree",
              "move", "copy", "copyfile", "write_text", "write_bytes", "chmod", "system", "popen", "eval", "exec"}

    def trees(self):
        for path in sorted(glob.glob(os.path.join(SCRIPTS, "*.py"))) + [os.path.join(ROOT, "tools", "package.py")]:
            yield path, ast.parse(read(path), filename=path, feature_version=(3, 9))

    def test_standard_library_only_and_no_network(self):
        local = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(SCRIPTS, "*.py"))}
        stdlib = getattr(sys, "stdlib_module_names", None)
        for path, tree in self.trees():
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [(node.module or "").split(".")[0]]
                for name in names:
                    self.assertNotIn(name, self.NETWORK, path)
                    if stdlib and name not in local:
                        self.assertIn(name, stdlib, path)

    def test_skill_scripts_only_read(self):
        for path, tree in self.trees():
            if not path.startswith(SCRIPTS):
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                owner = getattr(getattr(func, "value", None), "id", None)
                if isinstance(func, ast.Name) or owner in ("os", "shutil", "pathlib"):
                    self.assertNotIn(name, self.WRITES, "%s:%d" % (path, node.lineno))
                if name == "open":
                    modes = node.args[1:2] + [k.value for k in node.keywords if k.arg == "mode"]
                    for mode in modes:
                        self.assertFalse(set(ast.literal_eval(mode)) & set("wax+"), "%s:%d" % (path, node.lineno))

    def test_every_script_has_help_with_exit_codes(self):
        for name in ("extract", "quote_check", "verify", "render"):
            code, out, _ = run(QUOTE.replace("quote_check", name), "--help")
            self.assertEqual(code, 0)
            self.assertIn("Exit codes", out)


if __name__ == "__main__":
    unittest.main()
