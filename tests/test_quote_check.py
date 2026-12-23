import json
import tempfile
import unittest

from helpers import PAGE, QUOTE, run, write

import receipts_quote_check as qc

TITLE, TEXT = qc.html_to_text(PAGE)


def found(quote, text=TEXT):
    return qc.find_quote(text, quote)["found"]


class Matching(unittest.TestCase):
    def test_exact_quote(self):
        self.assertTrue(found("At the end of 2024, 1,140 stations were open to the public."))

    def test_other_quotation_marks_dashes_and_line_breaks(self):
        self.assertTrue(found('the so-called "core" network - a first'))
        self.assertTrue(found("the so\u2010called \u201ecore\u201c network \u2014 a first"))
        self.assertTrue(found("14.1 % in 2023 and 12.4 %\n in 2024"))
        self.assertTrue(found("It\u2019s here", "Look: It's here."))

    def test_one_changed_number_is_rejected(self):
        self.assertFalse(found("At the end of 2024, 1,141 stations were open to the public."))
        self.assertFalse(found("At the end of 2023, 1,140 stations were open to the public."))
        self.assertFalse(found("12.5 % in 2024"))

    def test_changed_wording_case_and_punctuation_are_rejected(self):
        self.assertFalse(found("At the end of 2024, 1,140 stations were open for the public."))
        self.assertFalse(found("at the end of 2024, 1,140 stations"))
        self.assertFalse(found("At the end of 2024 1,140 stations"))

    def test_cut_numbers_are_rejected(self):
        for quote, reason in (("4.1 % in 2023", "longer number"), ("140 stations were open", "longer number"),
                              ("5 % on the", "minus sign"), ("The error rate was 14.1", "unit"),
                              ("he error rate was", "word")):
            with self.subTest(quote=quote):
                result = qc.find_quote(TEXT, quote)
                self.assertFalse(result["found"])
                self.assertIn(reason, result["reason"])

    def test_a_later_clean_match_counts(self):
        self.assertTrue(found("4.1 %", "First 14.1 %, then 4.1 % again."))

    def test_hidden_script_text_does_not_count(self):
        self.assertFalse(found("77 stations are secret"))

    def test_ellipsis_is_not_a_quote(self):
        result = qc.find_quote(TEXT, "At the end of 2024 ... open to the public.")
        self.assertFalse(result["found"])
        self.assertIn("ellipsis", result["reason"])

    def test_closest_passage_shows_the_difference(self):
        result = qc.find_quote(TEXT, "At the end of 2024, 1,410 stations were open to the public.")
        self.assertEqual(result["differences"], [{"quote": "1,410", "page": "1,140"}])

    def test_html_title_and_table(self):
        self.assertEqual(TITLE, "Network report 2024 | Example Agency")
        self.assertTrue(found("2024 450.4 million"))


class Finding(unittest.TestCase):
    def test_lines_with_all_words(self):
        self.assertEqual(qc.lines_with(TEXT, "STATIONS 2024"),
                         ["At the end of 2024, 1,140 stations were open to the public."])
        self.assertEqual(qc.lines_with(TEXT, "stations secret"), [])


class CommandLine(unittest.TestCase):
    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            page = write(folder, "page.html", PAGE)
            code, out, _ = run(QUOTE, page, "1,140 stations", "--json")
            self.assertEqual(code, 0)
            self.assertEqual(len(json.loads(out)["sha256"]), 64)
            self.assertEqual(run(QUOTE, page, "1,141 stations")[0], 1)
            self.assertEqual(run(QUOTE, page, "--find", "stations")[0], 0)
            self.assertEqual(run(QUOTE, page, "--find", "submarines")[0], 1)
            self.assertEqual(run(QUOTE, page)[0], 2)
            self.assertEqual(run(QUOTE, page, "   ")[0], 2)
            self.assertEqual(run(QUOTE, page + ".missing", "x")[0], 2)
            code, _, err = run(QUOTE, write(folder, "file.pdf", b"%PDF-1.7 ..."), "x")
            self.assertEqual(code, 2)
            self.assertIn("pdftotext", err)

    def test_help(self):
        self.assertEqual(run(QUOTE, "--help")[0], 0)


if __name__ == "__main__":
    unittest.main()
