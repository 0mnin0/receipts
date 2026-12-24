import json
import os
import re
import tempfile
import unittest

from helpers import EXAMPLES, EXTRACT, SKILL, read, run, write

import receipts_extract as rx


def types(text):
    return {item["type"] for item in rx.extract(text)}


def snippets(text, kind=None):
    return [item["snippet"] for item in rx.extract(text) if kind in (None, item["type"])]


class ClaimTypes(unittest.TestCase):
    def test_every_example_in_claim_types_md_is_found(self):
        """The table in claim-types.md is the specification of the extractor."""
        rows = re.findall(r"^\| (\w+) \| [^|]+ \| (.+) \|$", read(os.path.join(SKILL, "references", "claim-types.md")), re.M)
        rows = [r for r in rows if r[0] != "Type"]
        self.assertEqual(len(rows), 9)
        for kind, examples in rows:
            parts = [p.strip()[1:-1].replace('\\"', '"') for p in examples.split(" / ")]
            self.assertGreaterEqual(len(parts), 2, kind)
            for example in parts:
                with self.subTest(type=kind, example=example):
                    self.assertIn(kind, types(example))

    def test_more_wordings(self):
        cases = {
            "number": ["1 234 567 people", "two thirds of adults", "millions of users", "three out of four"],
            "percent": ["a share of 5.9 %", "seven percent of homes", "30 basis points"],
            "money": ["$5m", "\u20ac1.2 billion", "EUR 35 000 000", "12 dollars", "3 million pounds"],
            "growth": ["tripled", "grew by 4%", "3x more", "12 % more than before", "five times as many"],
            "date": ["1 January 2025", "January 1, 2025", "Q3 2025", "2025-01-31", "five years ago",
                     "over the past decade", "last year", "the 1990s"],
            "ranking": ["the only country", "Europe's first", "#1", "No. 1", "market leader", "record high"],
            "quote": ["\u201cnot today\u201d", "\u201enicht heute\u201c", "\u00abpas encore\u00bb"],
            "attribution": ["according to the ministry", "she said so", "the agency announced"],
            "study": ["a survey", "researchers found", "the annual report", "a poll"],
        }
        for kind, texts in cases.items():
            for text in texts:
                with self.subTest(type=kind, text=text):
                    self.assertIn(kind, types(text))

    def test_shares_in_words_and_hidden_rankings(self):
        cases = {
            "number": ["Every second company uses it.", "One in three adults agrees.", "One in every three homes",
                       "every 5th house", "every other firm",
                       "Jedes zweite Unternehmen nutzt es.", "Jeder Dritte stimmt zu.", "Jede:r F\u00fcnfte sagt das.",
                       "Eines von drei Unternehmen spart.", "Das betrifft einen von zehn.", "Jedes 3. Unternehmen spart."],
            "ranking": ["Nobody else offers this.", "No one else does.", "No other company can.", "It is the only one.",
                        "Our sole rival", "Unlike every other country, we do.", "Only we do this.",
                        "Niemand sonst bietet das an.", "Das bietet sonst niemand.", "Kein anderer Anbieter kann das.",
                        "Das kann au\u00dfer uns niemand.", "Wir sind die Einzigen.", "Als einziger Anbieter liefern wir.",
                        "der einzige Weg", "Nur wir liefern das."],
        }
        for kind, texts in cases.items():
            for text in texts:
                with self.subTest(type=kind, text=text):
                    self.assertIn(kind, types(text))

    def test_no_share_and_no_ranking(self):
        for text in ("Every second counts.", "Every company does it.", "The second company left.", "Jedes Mal passt es.",
                     "Eine von uns kommt.", "Someone else can do it."):
            with self.subTest(text=text):
                self.assertEqual(types(text), set())

    def test_german(self):
        self.assertIn("growth", types("Der Umsatz stieg um 12,5 Prozent."))
        self.assertIn("money", types("Es kostet 3,4 Mrd. Euro."))
        self.assertIn("ranking", types("Das ist der gr\u00f6\u00dfte Markt."))
        self.assertIn("study", types("Laut einer Studie stimmt das."))
        self.assertIn("date", types("Das gilt seit dem 12. M\u00e4rz 2025."))

    def test_long_numbers_are_one_candidate(self):
        self.assertEqual(snippets("It had 1,234,567.8 tonnes."), ["1,234,567.8"])
        self.assertEqual(snippets("It had 449 306 184 residents."), ["449 306 184"])
        self.assertEqual(snippets("It cost \u20ac1.2 billion."), ["\u20ac1.2 billion"])


class Skipping(unittest.TestCase):
    def test_code_links_comments_and_numbering(self):
        text = ("---\nversion: 3\n---\n<!-- 2024 -->\n1. First things\n2) Second\n## 3. Heading\n"
                "[link](https://example.org/2024/55) and https://example.org/99 and `x = 42`\n\n"
                "```\ntotal = 77\n```\n")
        self.assertEqual(snippets(text), [])

    def test_clean_text_has_no_candidates(self):
        path = os.path.join(EXAMPLES, "clean-text", "INPUT.md")
        self.assertEqual(rx.extract(read(path)), [])
        self.assertEqual(run(EXTRACT, path)[0], 0)


class Output(unittest.TestCase):
    def test_line_and_column(self):
        item = rx.extract("Nothing here.\nBut 27 stations.\n")[0]
        self.assertEqual((item["line"], item["column"], item["snippet"]), (2, 5, "27"))
        self.assertEqual(item["sentence"], "But 27 stations.")

    def test_exit_codes_stdin_and_json(self):
        self.assertEqual(run(EXTRACT, "-", stdin="Nothing to see.\n")[0], 0)
        code, out, _ = run(EXTRACT, "-", "--json", stdin="It had 27 stations.\n")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["count"], 1)
        code, _, err = run(EXTRACT, "does-not-exist.md")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)
        self.assertEqual(run(EXTRACT)[0], 2)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(run(EXTRACT, write(folder, "x.md", b"\xff\xfe\x00bad"))[0], 2)

    def test_hidden_comments_are_mentioned(self):
        code, out, _ = run(EXTRACT, "-", stdin="<!-- We grew 40 percent. -->\nThanks.\n")
        self.assertEqual(code, 0)
        self.assertIn("1 HTML comment", out)

    def test_help(self):
        code, out, _ = run(EXTRACT, "--help")
        self.assertEqual(code, 0)
        self.assertIn("Exit codes", out)


if __name__ == "__main__":
    unittest.main()
