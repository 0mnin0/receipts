"""PDF text: the page of a line, documents without text, and rows of a table."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import PAGE, QUOTE, RENDER, TEXT, ledger, pdf, run, write, write_case

import receipts_quote_check as qc
import receipts_verify as rv

# as pdftotext prints it: every page ends with a form feed. The numbers are made up.
REPORT = ("Network report 2024\n\nSee the note on the last page.\n\n12\n"
          "\fAt the end of 2024, 1,140 stations were open to the public.\nTwo more lines were under\n"
          "\fconstruction in the north.\nThe error rate was 12.4 % in 2024.\n"
          "\fSee the note on the last page.\nMethods\n\f")
STATIONS = "At the end of 2024, 1,140 stations were open to the public."


def pages(quote, text=REPORT):
    return qc.find_quote(text, quote)["pdf_pages"]


def from_pdf(number=None, quotes=(STATIONS,), **changes):
    """The ledger of the other tests, with the PDF behind claim 1."""
    data = ledger()
    source = data["claims"][0]["sources"][0]
    source.update(page_file="pages/report.txt", quotes=list(quotes), **changes)
    if number is not None:
        source["pdf_page"] = number
    return data


class Case(unittest.TestCase):
    def verify(self, data, text=REPORT, **options):
        with tempfile.TemporaryDirectory() as folder:
            write_case(folder, data)
            write(folder, "pages/report.txt", text)
            return rv.verify(data, folder, TEXT, **options)

    def codes(self, *args, **options):
        return {f["code"] for f in self.verify(*args, **options).findings}

    def render(self, data, *args, text=REPORT):
        with tempfile.TemporaryDirectory() as folder:
            path = write_case(folder, data)
            write(folder, "pages/report.txt", text)
            return run(RENDER, path, *args)


class PageNumber(Case):
    def test_first_middle_and_last_page(self):
        self.assertEqual(pages("Network report 2024"), [1])
        self.assertEqual(pages(STATIONS), [2])
        self.assertEqual(pages("The error rate was 12.4 % in 2024."), [3])
        self.assertEqual(pages("Methods"), [4])

    def test_a_line_on_two_pages(self):
        self.assertEqual(pages("See the note on the last page."), [1, 4])
        text = "%s\n\f%s\n\fEnd\n\f" % (STATIONS, STATIONS)
        for number, expected in ((1, set()), (2, set()), (3, {"pdf_page"})):
            self.assertEqual(self.codes(from_pdf(number), text), expected, number)

    def test_a_quote_across_a_page_break_counts_for_its_first_page(self):
        self.assertEqual(pages("Two more lines were under construction in the north."), [2])

    def test_only_clean_matches_count(self):
        self.assertEqual(pages("4.1 %", "First 14.1 %.\n\fThen 4.1 % again.\n\f"), [2])

    def test_right_wrong_and_impossible_numbers(self):
        self.assertEqual(self.codes(from_pdf(2)), set())
        result = self.verify(from_pdf(12))
        self.assertEqual([f["code"] for f in result.findings], ["pdf_page"])
        self.assertIn("not on PDF page 12, but on PDF page 2", result.findings[0]["message"])
        for number in (0, -1, "2", 2.0, True):
            self.assertEqual(self.codes(from_pdf(number)), {"pdf_page"}, number)

    def test_a_missing_number_is_only_a_note(self):
        result = self.verify(from_pdf())
        self.assertEqual(result.findings, [])
        self.assertTrue([n for n in result.notes if "stands on PDF page 2" in n])

    def test_the_number_is_the_page_of_the_first_quote(self):
        quotes = [STATIONS, "The error rate was 12.4 % in 2024."]
        self.assertEqual(self.codes(from_pdf(2, quotes)), set())
        self.assertEqual(self.codes(from_pdf(3, quotes)), {"pdf_page"})

    def test_text_without_page_breaks_is_as_before(self):
        plain = REPORT.replace("\f", "")
        self.assertEqual(pages(STATIONS, plain), [])
        self.assertEqual(self.verify(from_pdf(), plain).notes, self.verify(ledger()).notes)
        self.assertEqual(self.codes(from_pdf(2), plain), {"pdf_page"})
        with tempfile.TemporaryDirectory() as folder:
            for name, content in (("page.html", PAGE), ("page.txt", plain)):
                path = write(folder, name, content)
                for args in ([STATIONS], ["--find", "stations"], [STATIONS, "--json"], ["--find", "stations", "--json"]):
                    self.assertNotIn("PDF page", run(QUOTE, path, *args)[1])

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write(folder, "report.txt", REPORT)
            self.assertIn("FOUND (PDF page 2; line 6 of the page text)", run(QUOTE, path, STATIONS)[1])
            self.assertIn("FOUND (PDF page 1, 4; line 3", run(QUOTE, path, "See the note on the last page.")[1])
            self.assertIn("- PDF page 3: The error rate was 12.4 % in 2024.", run(QUOTE, path, "--find", "error rate")[1])
            found = json.loads(run(QUOTE, path, "--find", "note", "--json")[1])
            self.assertEqual((len(found["lines"]), found["pdf_pages"]), (2, [1, 4]))
            self.assertEqual(json.loads(run(QUOTE, path, STATIONS, "--json")[1])["pdf_pages"], [2])

    def test_report(self):
        code, out, err = self.render(from_pdf(2))
        self.assertEqual(code, 0, err)
        self.assertIn("(<https://example.org/network-report>), PDF page 2, retrieved 2026-01-31, primary", out)
        self.assertIn('Example Agency, "Network report 2024", PDF page 2, https://example.org/network-report (retrieved', out)
        self.assertNotIn("not checked", out)
        out = self.render(from_pdf(2), "--no-pages")[1]
        self.assertIn("1 PDF page number not checked", out)

    def test_cite_as_for_a_file_from_the_user(self):
        data = from_pdf(2, origin="user_file", file_name="report.pdf", published="2025-03-12")
        del data["claims"][0]["sources"][0]["url"]
        second = dict(data["claims"][0]["sources"][0], quotes=["The error rate was 12.4 % in 2024."], pdf_page=3)
        data["claims"][1]["sources"] = [second]
        code, out, err = self.render(data)
        self.assertEqual(code, 0, err)
        self.assertIn('\nExample Agency, "Network report 2024", 2025, PDF pages 2, 3\n', out)


@unittest.skipUnless(shutil.which("pdftotext"), "pdftotext is not installed")
class RealPdf(Case):
    def convert(self, *content):
        with tempfile.TemporaryDirectory() as folder:
            source, target = write(folder, "file.pdf", pdf(*content)), os.path.join(folder, "page.txt")
            subprocess.run(["pdftotext", "-layout", source, target], check=True, stderr=subprocess.PIPE)
            return qc.load_page(target)["text"]

    def test_the_page_is_found(self):
        text = self.convert(["Network report 2024"], [], [STATIONS, "Methods (short)"])
        self.assertEqual(pages("Network report 2024", text), [1])
        self.assertEqual(pages(STATIONS, text), [3])
        self.assertEqual(self.codes(from_pdf(3), text), set())
        self.assertEqual(self.codes(from_pdf(1), text), {"pdf_page"})


if __name__ == "__main__":
    unittest.main()
