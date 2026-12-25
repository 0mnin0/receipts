"""The short form: only what needs a decision, and nothing that limits the check left out."""

import os
import tempfile
import unittest

from helpers import RENDER, SKILL, TEXT, ledger, read, run, write_case

import test_paywall

LAST = "Checked on 2026-01-31. Sources can change; open the links before you publish.\n"


class Short(unittest.TestCase):
    def render(self, data, *args, text=TEXT):
        with tempfile.TemporaryDirectory() as folder:
            return run(RENDER, write_case(folder, data, text), "--format", "short", *args)

    def test_all_confirmed(self):
        text = "The error rate was 12.4% in 2024. The budget grew by 1.2 million."
        data = dict(ledger(), claims=ledger()["claims"][1:3], set_aside=[])
        code, out, err = self.render(data, text=text)
        self.assertEqual(code, 0, err)
        self.assertEqual(out, (
            "# Receipts, short form\n\n"
            "2 claims checked: 2 confirmed, 0 differ, 0 outdated, 0 behind a paywall, 0 no source found, 0 not checkable\n\n"
            "Confirmed: #2 The error rate was 12.4% in 2024; #3 The budget grew by 1.2 million\n\n" + LAST))

    def test_mixed(self):
        data = test_paywall.locked()
        del data["claims"][3]["blocked"]["page_file"]
        code, out, err = self.render(data)
        self.assertEqual(code, 0, err)
        for part in (
                "**#1, differs:** The network had 1,200 stations at the end of 2024.\n"
                "- Corrected: The network had 1,140 stations at the end of 2024.\n"
                "- Source: [Network report 2024](<https://example.org/network-report>)\n",
                "**#4, behind a paywall:** A new study found that 80 percent of riders are happy.\n"
                "- Why: The survey exists, but its tables are for subscribers.\n"
                "- Locked: [Riders survey 2025](<https://example.org/riders-2025>), Example Agency\n",
                "This does not confirm the number.",
                "\nConfirmed: #2 The error rate was 12.4% in 2024; #3 The budget grew by 1.2 million\n",
                "\nNot checkable: #5 I think the new logo looks great\n"):
            self.assertIn(part, out)
        for part in ("Please note", "| # |", "Cite as", "Tried", "Before"):
            self.assertNotIn(part, out)

    def test_confirmed_claims_keep_their_number(self):
        data = ledger()
        data["claims"][1]["label"] = "Error rate"
        self.assertIn("Confirmed: #2 The error rate was 12.4% in 2024; #3", self.render(data)[1])

    def test_no_source(self):
        out = self.render(ledger())[1]
        self.assertIn("**#4, no source found:** A new study found that 80 percent of riders are happy.\n"
                      "- Why: No opened page names this study.\n", out)

    def test_open_findings_are_named(self):
        data = ledger()
        data["claims"][0]["fix"] = "The network had 1,150 stations at the end of 2024"
        self.assertEqual(self.render(data)[:2], (1, ""))
        code, out, _ = self.render(data, "--allow-unverified")
        self.assertEqual(code, 0)
        self.assertIn('**Script check not passed, 1 open finding:**\n\n- claim 1 (number): "1,150"', out)

    def test_what_limits_the_check_is_named(self):
        data = ledger()
        data["claims"][0]["sources"][0].update(evidence="summary", quotes=[])
        data["claims"][1]["sources"][0].update(evidence="read")
        data["claims"][2]["sources"][0].update(evidence="read", scan=True, pdf_page=3)
        data["claims"][1]["hints"] = [dict(data["claims"][1]["sources"][0], text="It was 14.1 % in 2023.")]
        data["later"] = [{"text": "See part 2 for more"}]
        code, out, err = self.render(data)
        self.assertEqual(code, 0, err)
        for part in ("**#1, differs (summary only):**", '("1,140" is from a summary, check the page)',
                     "- #1 rests on a summary of the page, not on its text. Check the line yourself: [Network report",
                     "- Read from a scan, check the page: #3\n", "- Quote not matched by script: #2\n",
                     "- Not checked in this pass: 1 more claim\n", "- Notes in the full report: #2\n"):
            self.assertIn(part, out)
        self.assertIn("- Quotes not compared with their pages in this run: #1, #2, #3\n", self.render(ledger(), "--no-pages")[1])

    def test_a_file_from_the_user_is_shown_with_its_page(self):
        data = ledger()
        source = data["claims"][0]["sources"][0]
        source.update(origin="user_file", file_name="report.pdf", evidence="read", pdf_page=34)
        del source["url"]
        out = self.render(data)[1]
        self.assertIn("- Source: Network report 2024, report.pdf (from a file you supplied), PDF page 34\n", out)

    def test_no_claims(self):
        code, out, _ = self.render({"checked_on": "2026-01-31", "text_file": "text.md", "claims": []}, text="Thanks.")
        self.assertEqual(code, 0)
        self.assertIn("nothing was looked up", out)

    def test_the_full_report_stays_the_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_case(folder)
            self.assertEqual(run(RENDER, path), run(RENDER, path, "--format", "md"))
        text = " ".join(read(os.path.join(SKILL, "SKILL.md")).split())
        for part in ('"quick check"', '"short version"', '"nur kurz"', "--format short", "checks run in full"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
