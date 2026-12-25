"""The status "behind a paywall": allowed only with a known source, a page that shows it and two searches in the open."""

import tempfile
import unittest

from helpers import RENDER, TEXT, ledger, run, write, write_case

import receipts_verify as rv

LANDING = """<html><head><title>Riders survey 2025 | Example Agency</title></head><body><h1>Riders survey 2025</h1>
<p>Published by Example Agency. We asked 2,400 riders in five countries in March 2025. The tables are for subscribers. Subscribe to read on.</p></body></html>"""

CLAIM_SEARCH = "study riders happy 80 percent"
PAGE_SEARCH = "Example Agency survey 2,400 riders five countries March 2025"


def locked(**changes):
    """The ledger of the other tests, with claim 4 behind a paywall. A change to None drops the field."""
    data = ledger()
    claim = data["claims"][3]
    claim.update(
        status="behind a paywall", reason="The survey exists, but its tables are for subscribers.",
        blocked={"url": "https://example.org/riders-2025", "title": "Riders survey 2025", "publisher": "Example Agency",
                 "retrieved": "2026-01-31", "page_file": "pages/locked.html"},
        tried=[{"query": CLAIM_SEARCH, "opened": ["https://example.org/news"]}, {"query": PAGE_SEARCH}])
    for key, value in changes.items():
        if value is None:
            del claim[key]
        else:
            claim[key] = value
    return data


class Paywall(unittest.TestCase):
    def check(self, data, **options):
        with tempfile.TemporaryDirectory() as folder:
            write_case(folder, data)
            write(folder, "pages/locked.html", LANDING)
            return {f["code"] for f in rv.verify(data, folder, TEXT, **options).findings}

    def test_valid(self):
        self.assertEqual(self.check(locked()), set())
        self.assertEqual(self.check(locked(), pages=False), set())

    def test_page_file_is_optional(self):
        data = locked()
        del data["claims"][3]["blocked"]["page_file"]
        self.assertEqual(self.check(data), set())

    def test_without_blocked(self):
        self.assertEqual(self.check(locked(blocked=None)), {"blocked"})

    def test_every_field_of_blocked_is_needed(self):
        for key in ("url", "title", "publisher", "retrieved"):
            with self.subTest(field=key):
                data = locked()
                del data["claims"][3]["blocked"][key]
                self.assertEqual(self.check(data), {"blocked"})

    def test_without_a_search_in_the_open(self):
        self.assertEqual(self.check(locked(tried=None)), {"tried"})
        self.assertEqual(self.check(locked(tried=[])), {"tried"})
        self.assertEqual(self.check(locked(tried=[{"opened": ["https://example.org/riders-2025"]}])), {"tried"})

    def test_one_search_is_not_enough(self):
        one = {"query": CLAIM_SEARCH, "opened": ["https://example.org/news"]}
        self.assertEqual(self.check(locked(tried=[one])), {"tried"})
        for second in ({"opened": ["https://example.org/riders-2025"]}, {"query": " "}, {"query": CLAIM_SEARCH},
                       {"query": '"80 percent" Study: riders, happy'}):
            with self.subTest(second=second):
                self.assertEqual(self.check(locked(tried=[one, second])), {"tried"})
        self.assertEqual(self.check(locked(tried=[one, {"query": PAGE_SEARCH}])), set())

    def test_the_message_names_both_searches(self):
        found = rv.verify(locked(tried=[{"query": CLAIM_SEARCH}]), ".", TEXT, pages=False).findings
        self.assertEqual(len(found), 1)
        for part in ("at least two different searches", "found 1", "words of the claim", "locked page shows openly"):
            self.assertIn(part, found[0]["message"])

    def test_one_search_is_enough_for_no_source_found(self):
        data = ledger()
        self.assertEqual(len(data["claims"][3]["tried"]), 1)
        self.assertEqual(self.check(data), set())

    def test_with_a_source(self):
        self.assertEqual(self.check(locked(sources=ledger()["claims"][1]["sources"])), {"evidence"})

    def test_blocked_with_another_status(self):
        for status in ("no source found", "not checkable"):
            with self.subTest(status=status):
                self.assertEqual(self.check(locked(status=status)), {"blocked"})
        data = ledger()
        data["claims"][1]["blocked"] = locked()["claims"][3]["blocked"]
        self.assertEqual(self.check(data), {"blocked"})

    def test_an_invented_study_does_not_pass(self):
        """The title must stand on the saved page of the publisher."""
        data = locked()
        data["claims"][3]["blocked"]["title"] = "Happiness of riders 2025"
        self.assertEqual(self.check(data), {"blocked"})
        data = locked()
        data["claims"][3]["blocked"]["url"] = "Example Agency, print edition"
        self.assertEqual(self.check(data), {"blocked"})

    def test_no_reason_wrong_date_and_new_number(self):
        self.assertEqual(self.check(locked(reason=None)), {"reason"})
        data = locked()
        data["claims"][3]["blocked"]["retrieved"] = "2999-01-01"
        self.assertEqual(self.check(data), {"date"})
        self.assertEqual(self.check(locked(fix="A study found that 60 percent of riders are happy")), {"number"})

    def test_a_blocked_field_that_is_no_object_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(run(RENDER, write_case(folder, locked(blocked="yes")))[0], 2)

    def test_report(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_case(folder, locked())
            write(folder, "pages/locked.html", LANDING)
            code, out, err = run(RENDER, path)
            svg = run(RENDER, path, "--format", "svg")[1]
        self.assertEqual(code, 0, err)
        for part in (
                "5 claims checked: 2 confirmed, 1 differ, 0 outdated, 1 behind a paywall, 0 no source found, 1 not checkable",
                "| behind a paywall | locked: [Riders survey 2025](<https://example.org/riders-2025>), Example Agency, "
                "page opened 2026-01-31 | - |",
                "- #4, behind a paywall: The survey exists, but its tables are for subscribers. Tried: searched "
                "`study riders happy 80 percent`; opened <https://example.org/news>; searched `Example Agency survey 2,400 "
                "riders five countries March 2025`.",
                "**Behind a paywall (#4):** The source exists, but the part with the number is locked. This does not "
                "confirm the number. If you have the document, add the file and run the check again."):
            self.assertIn(part, out)
        self.assertNotIn("Riders survey", out[out.index("## Cite as"):])
        self.assertIn("BEHIND A PAYWALL", svg)
        self.assertIn(">behind a paywall<", svg)


if __name__ == "__main__":
    unittest.main()
