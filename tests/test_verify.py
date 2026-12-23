"""The verifier must accept an honest ledger and catch every way of bending it."""

import json
import tempfile
import unittest

from helpers import PAGE, RENDER, TEXT, VERIFY, ledger, run, write, write_case

import receipts_verify as rv


def edit(path, value):
    """Return a function that sets one value in the ledger. path: keys and list positions."""
    def apply(data):
        target = data
        for key in path[:-1]:
            target = target[key]
        if value is None:
            del target[path[-1]]
        else:
            target[path[-1]] = value
    return apply


def hint(**changes):
    """Return a function that adds a hint to claim 2, with some fields changed."""
    def apply(data):
        source = dict(data["claims"][1]["sources"][0], text="The error rate was 14.1 % in 2023.")
        source.update(changes)
        data["claims"][1]["hints"] = [source]
    return apply


C, S = "claims", "sources"

# name, change, expected finding code
TAMPERED = [
    ("digit changed in a quote", edit([C, 0, S, 0, "quotes", 0],
     "At the end of 2024, 1,200 stations were open to the public."), "quote"),
    ("quote paraphrased", edit([C, 0, S, 0, "quotes", 0], "1,140 stations were open at the end of 2024."), "quote"),
    ("quote invented", edit([C, 1, S, 0, "quotes", 0], "The error rate fell to 12.4 % in 2024, a record."), "quote"),
    ("quote cut mid-number", edit([C, 1, S, 0, "quotes", 0], "2.4 % in 2024."), "quote"),
    ("quote with an ellipsis", edit([C, 1, S, 0, "quotes", 0], "The error rate was ... 12.4 % in 2024."), "quote"),
    ("quote too long", edit([C, 1, S, 0, "quotes", 0], "word " * 26), "quote"),
    ("no quote", edit([C, 1, S, 0, "quotes"], []), "quote"),
    ("differs turned into confirmed", edit([C, 0, "status"], "confirmed"), "number"),
    ("fix with a number from nowhere", edit([C, 0, "fix"], "The network had 1,150 stations at the end of 2024"), "number"),
    ("fix with a year from nowhere", edit([C, 0, "fix"], "The network had 1,140 stations at the end of 2025"), "number"),
    ("fix that invents a number for a missing source", edit([C, 3, "fix"], "A study found that 60 percent are happy"), "number"),
    ("wrong sum", edit([C, 2, "derived", 0, "result"], "1.3 million"), "sum"),
    ("sum in the wrong scale", edit([C, 2, "derived", 0, "result"], "1.2 billion"), "sum"),
    ("sum with an unquoted number", edit([C, 2, "derived", 0, "calculation"], "450.4 - 449.1"), "sum"),
    ("sum that is not arithmetic", edit([C, 2, "derived", 0, "calculation"], "open('x')"), "sum"),
    ("derived number without its sum", edit([C, 2, "derived"], []), "number"),
    ("claim dropped", lambda d: d[C].pop(0), "coverage"),
    ("claim shortened to hide a number", edit([C, 1, "claim"], "The error rate"), "coverage"),
    ("claim reworded", edit([C, 1, "claim"], "The error rate was about 12.4% in 2024"), "claim"),
    ("set aside without a reason", edit(["set_aside", 0, "why"], ""), "reason"),
    ("confirmed without a source", edit([C, 1, S], []), "evidence"),
    ("no source found with a source", lambda d: d[C][3].update(sources=d[C][1][S]), "evidence"),
    ("no source found without any search", edit([C, 3, "tried"], []), "tried"),
    ("summary presented as a quote", edit([C, 1, S, 0, "evidence"], "summary"), "quote"),
    ("unknown status", edit([C, 1, "status"], "mostly true"), "status"),
    ("unknown evidence", edit([C, 1, S, 0, "evidence"], "remembered"), "evidence"),
    ("no URL", edit([C, 1, S, 0, "url"], "example report"), "source"),
    ("no title", edit([C, 1, S, 0, "title"], ""), "source"),
    ("no rank", edit([C, 1, S, 0, "rank"], None), "source"),
    ("no retrieval date", edit([C, 1, S, 0, "retrieved"], None), "date"),
    ("retrieval date in the future", edit([C, 1, S, 0, "retrieved"], "2999-01-01"), "date"),
    ("page file missing", edit([C, 1, S, 0, "page_file"], "pages/9.html"), "page"),
    ("page file not named", edit([C, 1, S, 0, "page_file"], None), "page"),
    ("page changed after the check", edit([C, 1, S, 0, "page_sha256"], "0" * 64), "page"),
    ("differs without a fix", edit([C, 0, "fix"], None), "fix"),
    ("differs without a reason", edit([C, 0, "reason"], None), "reason"),
    ("same id twice", edit([C, 1, "id"], 1), "id"),
    ("made-up number in a reason", edit([C, 0, "reason"], "The report counts 1,840 open stations."), "number"),
    ("made-up number in a hint", hint(text="The error rate is 11.9 % by now."), "number"),
    ("hint without a quote", hint(quotes=[]), "quote"),
    ("hint with an invented quote", hint(quotes=["The error rate was 11.9 % in 2025."]), "quote"),
    ("publication date in the future", edit([C, 1, S, 0, "published"], "2999-01-01"), "date"),
    ("context that is not in the text", edit([C, 1, "context"], "In 2024 in Europe"), "context"),
    ("year lost when the sentence was split", edit([C, 1, "claim"], "The error rate was 12.4%"), "context"),
    ("candidate waved through as a bare number", lambda d: d["set_aside"].append(
        {"text": "1,200", "why": "not a claim"}), "set_aside"),
    ("set aside with an empty excuse", edit(["set_aside", 0, "why"], "x"), "reason"),
]


class Verifier(unittest.TestCase):
    def check(self, data=None, text=TEXT, **options):
        with tempfile.TemporaryDirectory() as folder:
            write_case(folder, data, text)
            return rv.verify(data if data is not None else ledger(), folder, text, **options)

    def test_honest_ledger_passes(self):
        result = self.check()
        self.assertEqual(result.findings, [])
        self.assertEqual(result.stats["quotes_checked"], 4)

    def test_every_tampered_ledger_is_caught(self):
        for name, change, code in TAMPERED:
            with self.subTest(tampering=name):
                data = ledger()
                change(data)
                self.assertIn(code, {f["code"] for f in self.check(data).findings})

    def test_edited_text_breaks_the_receipts(self):
        """Someone changes a number after the check: the old receipt no longer covers it."""
        codes = {f["code"] for f in self.check(text=TEXT.replace("12.4%", "11.4%")).findings}
        self.assertEqual(codes, {"claim", "coverage"})

    def test_new_sentence_needs_a_receipt(self):
        findings = self.check(text=TEXT + "It carried 9 million riders.\n").findings
        self.assertEqual([f["code"] for f in findings], ["coverage"])

    def test_more_than_fifteen_claims(self):
        data = ledger()
        data["claims"] += [dict(data["claims"][4], id=n) for n in range(6, 17)]
        self.assertIn("limit", {f["code"] for f in self.check(data).findings})

    def test_later_counts_as_covered(self):
        data = ledger()
        data["later"].append({"text": data["claims"].pop(3)["claim"]})
        self.assertEqual(self.check(data).findings, [])

    def test_summary_only(self):
        data = ledger()
        data["claims"][1]["sources"][0].update(evidence="summary", quotes=[])
        result = self.check(data)
        self.assertEqual(result.findings, [])
        self.assertEqual(result.stats["summary_only"], 1)

    def test_a_number_in_a_made_up_title_is_no_evidence(self):
        data = ledger()
        data["claims"][0]["fix"] = "The network had 1,150 stations at the end of 2024"
        data["claims"][0]["sources"][0]["title"] = "Network report 2024: 1,150 stations"
        self.assertIn("number", {f["code"] for f in self.check(data).findings})

    def test_a_number_that_is_only_in_a_real_title_is_no_evidence(self):
        """The title says 6.6, the quoted line says 6.2: that must not pass as confirmed."""
        page = "<html><head><title>Error rate at 6.6%</title></head><body><p>The rate was 6.2% here.</p></body></html>"
        data = {"checked_on": "2026-01-31", "claims": [dict(ledger()["claims"][1], claim="The rate was 6.6%")]}
        data["claims"][0]["sources"][0].update(title="Error rate at 6.6%", quotes=["The rate was 6.2% here."])
        with tempfile.TemporaryDirectory() as folder:
            write_case(folder, data, "The rate was 6.6%.", page)
            result = rv.verify(data, folder, "The rate was 6.6%.")
        self.assertEqual([f["code"] for f in result.findings], ["number"])

    def test_scope(self):
        page = ("In May, the euro area rate was 6.6%. Output is expected to reach 5 million tonnes. "
                "The fine is up to 7 % of turnover. In May, the EU rate was 6.2%.")
        cases = (
            ("the EU rate was 6.6%", "the euro area rate was 6.6%", {"scope"}),
            ("the EU rate was 6.2%", "the EU rate was 6.2%", set()),
            ("Output reached 5 million tonnes", "Output is expected to reach 5 million tonnes", {"scope"}),
            ("Output is expected to reach 5 million tonnes", "Output is expected to reach 5 million tonnes", set()),
            ("The fine is 7 % of turnover", "The fine is up to 7 % of turnover", {"scope"}),
            ("The fine is up to 7 % of turnover", "The fine is up to 7 % of turnover", set()),
        )
        for claim, quote, expected in cases:
            with self.subTest(claim=claim), tempfile.TemporaryDirectory() as folder:
                entry = dict(ledger()["claims"][1], claim=claim)
                entry["sources"][0]["quotes"] = [quote]
                data = {"checked_on": "2026-01-31", "claims": [entry]}
                write_case(folder, data, claim, page)
                self.assertEqual({f["code"] for f in rv.verify(data, folder, claim).findings}, expected)
                entry["scope_note"] = "Same region under another name."
                self.assertEqual(rv.verify(data, folder, claim).findings, [])

    def test_context_and_hint_pass_when_they_are_honest(self):
        data = ledger()
        data["claims"][1].update(claim="The error rate was 12.4%", context="in 2024")
        hint()(data)
        self.assertEqual(self.check(data).findings, [])

    def test_context_as_a_list(self):
        data = ledger()
        data["claims"][1].update(claim="The error rate was 12.4%", context=["The error rate", "in 2024"])
        self.assertEqual(self.check(data).findings, [])

    def test_max_age(self):
        import datetime
        result = self.check(max_age=90, today=datetime.date(2026, 6, 1))
        self.assertEqual({f["code"] for f in result.findings}, {"age"})

    def test_headline(self):
        self.assertEqual(rv.headline(ledger()), "5 claims checked: 2 confirmed, 1 differ, 0 outdated, "
                                                "1 no source found, 1 not checkable")


class CommandLine(unittest.TestCase):
    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_case(folder)
            code, out, _ = run(VERIFY, path)
            self.assertEqual(code, 0, out)
            self.assertIn("LEDGER OK: 4 quotes", out)
            self.assertEqual(run(VERIFY, path, "--no-pages")[0], 0)
            self.assertEqual(run(VERIFY, path, "--max-age", "1")[0], 1)
            code, out, _ = run(VERIFY, path, "--json", "--text", write(folder, "other.md", "It had 99 stations."))
            self.assertEqual(code, 1)
            self.assertFalse(json.loads(out)["ok"])
            for bad in ("{", "[]", '{"claims": 3}', '{"claims": [1]}', '{"claims": [{"sources": ["x"]}]}'):
                self.assertEqual(run(VERIFY, write(folder, "bad.json", bad))[0], 2, bad)
            self.assertEqual(run(VERIFY, path + ".missing")[0], 2)
            self.assertEqual(run(VERIFY, "--help")[0], 0)


class Report(unittest.TestCase):
    def render(self, *args, data=None):
        with tempfile.TemporaryDirectory() as folder:
            return run(RENDER, write_case(folder, data), *args)

    def test_format(self):
        code, out, _ = self.render()
        self.assertEqual(code, 0)
        self.assertIn("5 claims checked: 2 confirmed, 1 differ, 0 outdated, 1 no source found, 1 not checkable", out)
        self.assertIn("| # | claim | status | source | exact line from source | suggested fix |", out)
        self.assertIn("- Before: The network had 1,200 stations at the end of 2024.\n- After: The network had 1,140", out)
        self.assertIn('Example Agency, "Network report 2024", https://example.org/network-report (retrieved 2026-01-31)', out)
        self.assertTrue(out.endswith(
            "Checked on 2026-01-31. Sources can change; open the links before you publish.\n"))
        rows = [line for line in out.splitlines() if line.startswith("| ")]
        self.assertEqual(len(rows), 6)
        self.assertEqual({row.replace("\\|", "").count("|") for row in rows}, {7})

    def test_nothing_is_rendered_from_a_bent_ledger(self):
        data = ledger()
        data["claims"][0]["status"] = "confirmed"
        code, out, err = self.render(data=data)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Nothing rendered", err)
        code, out, _ = self.render("--allow-unverified", data=data)
        self.assertEqual(code, 0)
        self.assertIn("NOT VERIFIED", out)

    def test_hints_context_and_failed_pages_are_shown(self):
        data = ledger()
        data["claims"][1].update(claim="The error rate was 12.4%", context="in 2024", reason="Counted per trip.")
        data["claims"][3]["tried"][0]["failed"] = ["https://example.org/closed"]
        hint()(data)
        code, out, err = self.render(data=data)
        self.assertEqual(code, 0, err)
        for part in ("[in 2024] The error rate was 12.4%", "- #2: Counted per trip.",
                     "- #2: The error rate was 14.1 % in 2023. Source:", "could not open <https://example.org/closed>"):
            self.assertIn(part, out)

    def test_before_and_after_show_the_whole_sentence(self):
        text = "In 2024, it cost little and had 1,200 stations. The end."
        data = ledger()
        data["claims"] = [dict(data["claims"][0], claim="had 1,200 stations", context="In 2024",
                               fix="had 1,140 stations.")]
        data["set_aside"] = []
        with tempfile.TemporaryDirectory() as folder:
            code, out, err = run(RENDER, write_case(folder, data, text))
        self.assertEqual(code, 0, err)
        self.assertIn("- Before: In 2024, it cost little and had 1,200 stations.\n"
                      "- After: In 2024, it cost little and had 1,140 stations.\n", out)

    def test_no_claims(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_case(folder, {"checked_on": "2026-01-31", "text_file": "text.md", "claims": []}, "Thanks.")
            code, out, _ = run(RENDER, path)
        self.assertEqual(code, 0)
        self.assertIn("nothing was looked up", out)
        self.assertNotIn("passed", out)

    def test_summary_only_is_visible(self):
        data = ledger()
        data["claims"][1]["sources"][0].update(evidence="summary", quotes=[])
        out = self.render(data=data)[1]
        self.assertIn("confirmed (summary only)", out)
        self.assertIn("rest on a summary", out)

    def test_svg_is_valid_xml(self):
        import xml.dom.minidom
        data = ledger()
        data["claims"][4]["label"] = 'Logo <b> & "taste"'
        code, out, _ = self.render("--format", "svg", data=data)
        self.assertEqual(code, 0)
        self.assertEqual(xml.dom.minidom.parseString(out.encode("utf-8")).documentElement.tagName, "svg")


if __name__ == "__main__":
    unittest.main()
