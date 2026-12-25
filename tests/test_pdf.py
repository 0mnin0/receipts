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


SCAN = "\f" * 12
STAMPED = "Example Library, 2019\n\f" * 12
ONE_BLANK = "%s It is a long page with more than enough words to count as text.\n\f\f%s Methods and notes follow.\n\f" % (
    STATIONS, STATIONS)


class Scan(Case):
    def message(self, text, *args):
        with tempfile.TemporaryDirectory() as folder:
            return run(QUOTE, write(folder, "report.txt", text), *(args or (STATIONS,)))

    def test_no_text(self):
        for args in ((STATIONS,), ("--find", "stations"), (STATIONS, "--json"), ("--find", "stations", "--json")):
            code, out, _ = self.message(SCAN, *args)
            self.assertEqual(code, 1)
            self.assertIn("almost no text: 0 words on 12 pages. It is probably a scan", out)

    def test_almost_no_text(self):
        code, out, _ = self.message(STAMPED)
        self.assertEqual(code, 1)
        self.assertIn("probably a scan", out)
        self.assertNotIn("cookie", out)
        finding, = self.verify(from_pdf(2), STAMPED).findings
        self.assertEqual(finding["code"], "quote")
        self.assertIn("probably a scan", finding["message"])

    def test_one_blank_page_is_no_error(self):
        self.assertEqual(self.message(ONE_BLANK)[0], 0)
        self.assertNotIn("note", self.message(ONE_BLANK)[1])
        self.assertEqual(self.codes(from_pdf(3), ONE_BLANK), set())
        self.assertFalse([n for n in self.verify(from_pdf(3), ONE_BLANK).notes if "scan" in n or "no text" in n])

    def test_blank_pages_are_named_if_the_line_is_missing(self):
        out = self.message(ONE_BLANK, "1,150 stations were open")[1]
        self.assertIn("PDF page 2 has no text or hardly any", out)
        self.assertNotIn("probably a scan", out)
        full = "word " * 200 + "\n\f"
        self.assertIn("PDF pages 2-4, 6 have no text", qc.missing_text(full + "\f\f7\n\f" + full + "\f" + full))
        self.assertIsNone(qc.missing_text(full * 3))

    def test_text_without_page_breaks_is_no_scan(self):
        self.assertIsNone(qc.missing_text(""))
        self.assertIn("cookie", self.message("Please accept.")[1])

    def test_a_line_read_from_a_scan_is_marked(self):
        data = from_pdf(2, evidence="read", scan=True)
        code, out, err = self.render(data, text=SCAN)
        self.assertEqual(code, 0, err)
        self.assertIn('public." (read from a scan, check the page) |', out)
        self.assertIn("1 PDF page number not checked", out)
        self.assertEqual(self.codes(from_pdf(2, scan=True)), {"evidence"})


class Table(Case):
    def notes(self, *quotes):
        data = ledger()
        data["claims"][0]["sources"][0].update(evidence="read", quotes=list(quotes))
        result = rv.verify(data, ".", None, pages=False)
        self.assertFalse([f for f in result.findings if f["code"] != "number"])
        return [n for n in result.notes if "row of a table" in n]

    def test_row_without_header(self):
        for row in ("South 655 688 709", "EU (27 countries)  6.0  6.1  6.2 b", "\u00d6sterreich 4,9 5,1",
                    "Total employment 4 512 4 533", "Enterprises with 10 or more employees using AI (1) 20.0 32.5",
                    "AT;4.9;5.1;5.3", "AT,A,4.9,5.1,5.3"):
            self.assertEqual(len(self.notes(row)), 1, row)
        self.assertEqual(len(self.notes("South 655 688 709", "North 402 415 431")), 1)

    def test_row_with_header(self):
        for header in ("2022 2023 2024", "Open stations, in thousands", "Unemployment rate, %", "Germany",
                       "(%, share of people aged 18-24, 2025)", "(2015 = 100, EU, 2015-24)"):
            self.assertEqual(self.notes("South 655 688 709", header), [], header)

    def test_sentences_and_single_values_are_no_rows(self):
        for line in ("The error rate was 14.1 % in 2023 and 12.4 % in 2024.", "In 2024, 1,140 stations were open.",
                     "It counted 1 140 stations and 12 lines.", "Stations open: 1 140", "Persons employed 450 000", "2024 450.4 million",
                     "Between 10 and 20 people came.", "up 166.1%, 155.4%", "among children (4) (20.4%), somewhat"):
            self.assertEqual(self.notes(line), [], line)

    def test_it_is_a_note_in_the_report_and_no_finding(self):
        data = from_pdf(1, quotes=["North 1,140 1,200"])
        data["claims"][0]["fix"] = "The network had 1,140 stations"
        code, out, err = self.render(data, text="North 1,140 1,200\n\f")
        self.assertEqual(code, 0, err)
        self.assertIn("- #1: a quoted line looks like a row of a table, but no second line shows year, unit or region. "
                      "Check them on the page.", out)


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

    def test_pages_without_text(self):
        self.assertIn("0 words on 3 pages. It is probably a scan", qc.missing_text(self.convert([], [], [])))


if __name__ == "__main__":
    unittest.main()
