import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

from helpers import ROOT, SCRIPTS, TEXT, run, write, write_case

TOOL = os.path.join(ROOT, "tools", "package.py")


class Package(unittest.TestCase):
    def build(self, folder):
        target = os.path.join(folder, "receipts.zip")
        code, _, err = run(TOOL, "--output", target)
        self.assertEqual(code, 0, err)
        return target

    def test_skill_folder_is_the_only_entry_at_the_root(self):
        with tempfile.TemporaryDirectory() as folder:
            names = zipfile.ZipFile(self.build(folder)).namelist()
            self.assertIn("receipts/SKILL.md", names)
            self.assertEqual({n.split("/")[0] for n in names}, {"receipts"})
            self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc")])

    def test_same_content_gives_the_same_zip(self):
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            with open(self.build(one), "rb") as a, open(self.build(two), "rb") as b:
                self.assertEqual(a.read(), b.read())

    def test_committed_zip_is_up_to_date(self):
        code, _, err = run(TOOL, "--check")
        self.assertEqual(code, 0, err)

    def test_scripts_run_from_the_unpacked_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            zipfile.ZipFile(self.build(folder)).extractall(folder)
            scripts = os.path.join(folder, "receipts", "scripts")
            self.assertEqual(sorted(os.listdir(scripts)),
                             sorted(n for n in os.listdir(SCRIPTS) if n.endswith(".py")))
            path = write_case(folder)
            proc = subprocess.run([sys.executable, "-I", os.path.join(scripts, "receipts_render.py"), path],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=folder)
            self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
