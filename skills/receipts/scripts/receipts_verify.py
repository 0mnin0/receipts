#!/usr/bin/env python3
"""Check a receipts ledger before its report is shown to anyone.

The ledger (receipts.json, format in references/ledger.md) is written by the
model. This script does not trust it. It checks, without any network access:

  coverage   every candidate claim in the text is in the ledger or set aside
  quotes     every quote marked "checked" is word for word in the saved page, and on the
             page of the PDF that the ledger names
  numbers    every number in a confirmed claim is shown by a quoted line
  fixes      every number in a suggested fix, reason or hint is shown by a quoted line;
             if the source is only a summary, new numbers pass but are marked in the report
  scope      the quoted line is about the same region, and no forecast or upper limit
  context    a year or date that counts for a claim is not lost when the sentence is split,
             and the year of a past event is not hung on a claim about the present
  sums       every derived number is recomputed from quoted numbers
  status     every status has the evidence it needs, and no more than that; "behind a paywall"
             needs the publisher's page and two different searches for the same data in the open
  age        receipts older than --max-age days are reported

What it cannot check: whether the source is right, and whether the quoted line
means what the claim says. That part stays with the person who publishes.

Read-only: this script never writes or changes any file.
Standard library only, Python 3.9+, no network access.

Exit codes: 0 = everything holds, 1 = findings, 2 = error.
"""

import argparse
import datetime
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import receipts_clauses  # noqa: E402
import receipts_extract  # noqa: E402
import receipts_numbers  # noqa: E402
import receipts_quote_check as quote_check  # noqa: E402
import receipts_scope  # noqa: E402

PAYWALL = "behind a paywall"
STATUSES = ("confirmed", "differs", "outdated", PAYWALL, "no source found", "not checkable")
SOURCED = ("confirmed", "differs", "outdated")
EVIDENCE = ("checked", "read", "summary")
RANKS = ("primary", "secondary")
ORIGINS = ("web", "user_file")
MAX_CLAIMS = 15
MAX_QUOTE_WORDS = 25
TABLE_ROW = "a quoted line looks like a row of a table, but no second line shows year, unit or region"
UNIT = re.compile(r"%|\b(?:per|percent|percentage|prozent|thousands?|tausend|millions?|millionen|mio|billions?|milliarden|"
                  r"mrd|euros?|EUR|USD|dollars?|units?|einheit|number|anzahl|kg|tonnes?|tonnen|km|years|jahre|hours|"
                  r"stunden|index)\b|[\u20ac$\u00a3]", re.IGNORECASE)
ROW_WORDS = 8  # a label such as "Enterprises with 10 or more employees using AI" fits
YEARS = re.compile(r"(?:1[5-9]|20)\d\d(?:[-/\u2013](?:\d\d){1,2})?")
# "4 512" is one value, but "655 688 709" is most likely three
THOUSANDS = re.compile(r"(?<![\d.,])(?:\d{1,2}(?:[ \u00a0\u202f]\d{3})+|\d{3}[ \u00a0\u202f]\d{3}(?!\s\d{3}))(?![\d.,]*\d)")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WEB_ADDRESS = re.compile(r"^https?://[^\s/]+\.[^\s/]+")


class LedgerError(Exception):
    """The ledger cannot be used at all (exit code 2)."""


def load_ledger(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except OSError as error:
        raise LedgerError("cannot read %s: %s" % (path, error.strerror or error))
    except UnicodeDecodeError:
        raise LedgerError("%s is not UTF-8 text" % path)
    except ValueError as error:
        raise LedgerError("%s is not valid JSON: %s" % (path, error))
    if not isinstance(data, dict) or not isinstance(data.get("claims"), list):
        raise LedgerError('%s needs an object with a "claims" list' % path)
    for key in ("claims", "set_aside", "later"):
        entries = data.get(key, [])
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            raise LedgerError('"%s" must be a list of objects' % key)
    for claim in data["claims"]:
        context = claim.get("context") or []
        if not isinstance(context, str) and not (
                isinstance(context, list) and all(isinstance(c, str) for c in context)):
            raise LedgerError('"context" must be a string or a list of strings')
        for key in ("sources", "tried", "hints", "derived"):
            entries = claim.get(key, [])
            if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
                raise LedgerError('"%s" must be a list of objects in every claim' % key)
        if not isinstance(claim.get("blocked") or {}, dict):
            raise LedgerError('"blocked" must be an object')
        for source in claim.get("sources", []) + claim.get("hints", []):
            quotes = source.get("quotes", [])
            if not isinstance(quotes, list) or not all(isinstance(q, str) for q in quotes):
                raise LedgerError('"quotes" must be a list of strings')
    return data


def context_of(claim):
    """The "context" of a claim as a list: one passage or several."""
    context = claim.get("context") or []
    return [_text(c) for c in ([context] if isinstance(context, str) else context) if _text(c)]


def locate(text, passage):
    """All places (start, end) where a passage stands in a text, ignoring only whitespace and typography."""
    page, positions = quote_check.normalize_with_map(text)
    wanted = quote_check.normalize(passage)
    found = []
    start = page.find(wanted) if wanted else -1
    while start != -1:
        found.append((positions[start], positions[start + len(wanted) - 1] + 1))
        start = page.find(wanted, start + 1)
    return found


def is_summary_only(claim):
    sources = claim.get("sources") or []
    return claim.get("status") in SOURCED and bool(sources) and all(
        s.get("evidence") == "summary" for s in sources)


def rests_on_summary(claim):
    """True if at least one source of the claim is only a summary of its page."""
    return claim.get("status") in SOURCED and any(
        s.get("evidence") == "summary" for s in claim.get("sources") or [])


def is_user_file(source):
    """True if the user supplied the document. It has a file name instead of an address."""
    return source.get("origin") == "user_file"


def bare_name(path):
    """The file name without its folders. A folder can hold the name of a person or a project."""
    return re.split(r"[\\/]", _text(path).rstrip("\\/"))[-1]


def _tokens(line):
    line = THOUSANDS.sub(lambda m: re.sub(r"\s", "", m.group(0)), line.strip())
    return [t for t in re.split(r"[\s;|]+" if re.search(r"[\s;|]", line) else ",", line) if t]


def is_table_row(line):
    """True if a quoted line looks like a row of a table: values side by side and hardly any words around them.

    It knows only the pattern. Years do not count as values, so "2024 450.4 million" is no row.
    """
    run = best = 0
    words = after = 0  # after: words behind the longest run of values
    for raw in _tokens(line):
        token = raw.strip("()[],.:*")
        if re.fullmatch(r"\(\d\)", raw):
            continue  # a footnote mark
        if re.search(r"\d", token) and not re.search(r"[^\W\d_]{2}", token):
            run += not YEARS.fullmatch(token)
            if run > best:
                best, after = run, 0
            if raw.endswith(","):
                run = 0  # a list in a sentence
        elif re.search(r"[^\W\d_]{2}", token):
            run = 0
            words += 1
            after += 1
    return best >= 2 and after <= 1 and words <= ROW_WORDS


def row_without_header(claim):
    """True if a quoted table row has no second line that shows year, unit or region."""
    quotes = [q for s in claim.get("sources") or [] for q in s.get("quotes") or []]
    rows = [q for q in quotes if is_table_row(q)]
    headers = [q for q in quotes if receipts_numbers.find_dates(q)[0] or q not in rows and (
        UNIT.search(q) or receipts_scope.regions(q))]
    return any(all(header == row for header in headers) for row in rows)


def counts(ledger):
    return {status: sum(1 for c in ledger["claims"] if c.get("status") == status) for status in STATUSES}


def headline(ledger):
    n = counts(ledger)
    return ("%d claims checked: %d confirmed, %d differ, %d outdated, %d behind a paywall, %d no source found, "
            "%d not checkable" % (len(ledger["claims"]), n["confirmed"], n["differs"], n["outdated"], n[PAYWALL],
                                  n["no source found"], n["not checkable"]))


def _parse_date(value):
    if isinstance(value, str) and DATE.match(value):
        try:
            return datetime.date(*map(int, value.split("-")))
        except ValueError:
            return None
    return None


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def different_searches(tried):
    """How many searches differ in their words. Order, case and punctuation do not make a new one."""
    searches = {frozenset(re.findall(r"\w+", _text(attempt.get("query")).lower())) for attempt in tried or []}
    return len(searches - {frozenset()})


class Verifier:
    def __init__(self, ledger, base, text=None, pages=True, max_age=None, today=None):
        self.ledger = ledger
        self.base = base
        self.text = text
        self.pages = pages
        self.max_age = max_age
        self.today = today or datetime.date.today()
        self.findings = []
        self.notes = []
        self.stats = {"quotes_checked": 0, "quotes_read": 0, "summary_only": 0, "candidates": None,
                      "candidates_set_aside": 0, "pdf_pages_unchecked": 0}
        self._from_summary = {}
        self._cache = {}
        self._matched = set()

    def add(self, code, where, message):
        self.findings.append({"code": code, "where": where, "message": message})

    def run(self):
        claims = self.ledger["claims"]
        if len(claims) > MAX_CLAIMS:
            self.add("limit", "ledger", "%d claims in one pass; the limit is %d. Move the rest to \"later\"."
                     % (len(claims), MAX_CLAIMS))
        if _parse_date(self.ledger.get("checked_on")) is None:
            self.add("date", "ledger", '"checked_on" must be a date like 2026-01-31')
        seen = set()
        for position, claim in enumerate(claims, start=1):
            where = "claim %s" % claim.get("id", position)
            if claim.get("id") in seen or not isinstance(claim.get("id"), int):
                self.add("id", where, "every claim needs its own number as id")
            seen.add(claim.get("id"))
            self.check_claim(where, claim)
        if self.text is None:
            self.notes.append("The original text was not given, so coverage was not checked.")
        else:
            self.check_coverage()
        if self.stats["summary_only"]:
            self.notes.append("%d claim(s) rest on a summary, not on page text." % self.stats["summary_only"])
        return self

    def mark_summary(self, entry, field, where, numbers):
        """Numbers taken from a summary pass, but the report has to say so."""
        if numbers:
            self._from_summary[id(entry), field] = numbers
            self.notes.append("%s, %s: %s" % (where, field, self.summary_mark(entry, field)))

    def summary_mark(self, entry, *fields):
        """The mark for new numbers in these fields that only a summary shows, or an empty string."""
        numbers = [raw for field in fields for raw in self._from_summary.get((id(entry), field), [])]
        quoted = ['"%s"' % raw for raw in dict.fromkeys(numbers)]
        if len(quoted) > 1:
            quoted = [", ".join(quoted[:-1]) + " and " + quoted[-1], ""]
        return "%s %s from a summary, check the page" % (quoted[0], "are" if quoted[1:] else "is") if quoted else ""

    # --- one claim ---

    def check_claim(self, where, claim):
        status = claim.get("status")
        if not _text(claim.get("claim")):
            self.add("claim", where, "the wording of the claim is missing")
        if status not in STATUSES:
            self.add("status", where, "unknown status %r; use one of: %s" % (status, ", ".join(STATUSES)))
            return
        sources = claim.get("sources") or []
        if status in SOURCED:
            if not sources:
                self.add("evidence", where, '"%s" needs a source that was opened. Without one the status is '
                         '"no source found".' % status)
                return
            for number, source in enumerate(sources, start=1):
                self.check_source("%s, source %d" % (where, number), source)
            if is_summary_only(claim):
                self.stats["summary_only"] += 1
        elif sources:
            self.add("evidence", where, '"%s" cannot have a source. List opened pages under "tried".' % status)
        if status != "confirmed" and not _text(claim.get("reason")):
            self.add("reason", where, 'a short "reason" is missing')
        if status == "no source found" and not any(
                _text(t.get("query")) or t.get("opened") or t.get("failed") for t in claim.get("tried") or []):
            self.add("tried", where, 'show the work: list searches and opened pages under "tried"')
        if status == PAYWALL:
            self.check_blocked(where, claim)
        elif claim.get("blocked"):
            self.add("blocked", where, '"blocked" belongs only to the status "%s"' % PAYWALL)
        if status in ("differs", "outdated") and not _text(claim.get("fix")):
            self.add("fix", where, 'a suggested "fix" is missing')
        for number, hint in enumerate(claim.get("hints") or [], start=1):
            self.check_hint("%s, hint %d" % (where, number), hint)
        if row_without_header(claim):
            self.notes.append("%s: %s. Quote the header as well." % (where, TABLE_ROW))
        self.check_numbers(where, claim)

    def check_blocked(self, where, claim):
        """The locked source must be known, and the same data must have been searched for in the open."""
        blocked = claim.get("blocked") or {}
        missing = [key for key in ("url", "title", "publisher", "retrieved") if not _text(blocked.get(key))]
        if missing:
            self.add("blocked", where, 'name the locked source under "blocked": %s missing. If no page of the publisher '
                     'shows that it exists, the status is "no source found".' % ", ".join(missing))
        if _text(blocked.get("url")) and not WEB_ADDRESS.match(_text(blocked.get("url"))):
            self.add("blocked", where, "needs the full URL of the publisher's page")
        if _text(blocked.get("retrieved")):
            self.check_retrieved(where, blocked)
        if self.pages and _text(blocked.get("page_file")) and _text(blocked.get("title")):
            page = self.load(where, blocked)
            if page and not quote_check.find_quote(page["title"] + "\n" + page["text"], blocked["title"])["found"]:
                self.add("blocked", where, 'the title "%s" is not on the saved page of the publisher' % blocked["title"])
        searches = different_searches(claim.get("tried"))
        if searches < 2:
            self.add("tried", where, 'needs at least two different searches under "tried", found %d: one with the words '
                     'of the claim, one with what the locked page shows openly, such as the number of people asked, '
                     'the period, the countries or who commissioned it' % searches)

    def check_retrieved(self, where, source):
        retrieved = _parse_date(source.get("retrieved"))
        if retrieved is None:
            self.add("date", where, '"retrieved" must be a date like 2026-01-31')
        elif retrieved > self.today + datetime.timedelta(days=1):
            self.add("date", where, "retrieval date %s is in the future" % retrieved)
        elif self.max_age is not None and (self.today - retrieved).days > self.max_age:
            self.add("age", where, "retrieved %d days ago (limit %d); open the page again"
                     % ((self.today - retrieved).days, self.max_age))

    def check_hint(self, where, hint):
        """A hint is a small claim of its own: it needs a text, a source and a quote."""
        if not _text(hint.get("text")):
            self.add("hint", where, 'the "text" of the hint is missing')
        self.check_source(where, hint)
        quotes, titles = self.evidence_text({"sources": [hint]})
        dates = "\n".join([titles, _text(hint.get("published")), _text(hint.get("retrieved"))])
        missing = receipts_numbers.missing(_text(hint.get("text")), quotes, dates)
        if hint.get("evidence") == "summary":
            self.mark_summary(hint, "text", where, missing)
            return
        for raw in missing:
            self.add("number", where, '"%s" is in the hint, but in none of its quoted lines' % raw)

    def check_origin(self, where, source):
        """A web page needs its address. A file from the user needs its name and publisher, and gets no address."""
        if source.get("origin", "web") not in ORIGINS:
            self.add("source", where, '"origin" must be web or user_file')
        elif not is_user_file(source):
            if not WEB_ADDRESS.match(_text(source.get("url"))):
                self.add("source", where, "needs the full URL of the opened page")
            if source.get("file_name"):
                self.add("source", where, '"file_name" is only for a file from the user, with "origin": "user_file"')
        else:
            if not bare_name(source.get("file_name")):
                self.add("source", where, 'a file from the user needs its "file_name"')
            elif bare_name(source["file_name"]) != source["file_name"].strip():
                self.add("source", where, '"file_name" must be the name of the file only, without folders')
            if not _text(source.get("publisher")):
                self.add("source", where, 'a file from the user needs its "publisher", as named in the document')
            if source.get("url"):
                self.add("source", where, 'a file from the user has no "url". If you opened the page at that address, '
                         "make it a source of its own.")
            if source.get("evidence") == "summary":
                self.add("evidence", where, 'read the file itself; "summary" is only for web pages')

    def check_source(self, where, source):
        self.check_origin(where, source)
        if not _text(source.get("title")):
            self.add("source", where, "needs the page title")
        if source.get("rank") not in RANKS:
            self.add("source", where, '"rank" must be primary or secondary')
        self.check_retrieved(where, source)
        published = _parse_date(source.get("published"))
        if published and published > self.today + datetime.timedelta(days=1):
            self.add("date", where, "publication date %s is in the future" % published)
        evidence = source.get("evidence")
        quotes = source.get("quotes") or []
        number = source.get("pdf_page")
        if number is not None:
            if not isinstance(number, int) or isinstance(number, bool) or number < 1:
                self.add("pdf_page", where, '"pdf_page" must be a whole number, counted from 1')
            elif evidence != "checked" or not self.pages:
                self.stats["pdf_pages_unchecked"] += 1
        if evidence not in EVIDENCE:
            self.add("evidence", where, '"evidence" must be checked, read or summary')
            return
        if source.get("scan") and evidence != "read":
            self.add("evidence", where, '"scan" means that you read the line on an image of the page. The evidence is "read".')
        if evidence == "summary":
            if quotes:
                self.add("quote", where, "a summary is not a quotation; leave \"quotes\" empty")
            return
        if not quotes:
            self.add("quote", where, "needs the exact line from the page")
        for number, quote in enumerate(quotes):
            # the first quote is the line with the number, so "pdf_page" is its page
            self.check_quote(where, source, evidence, quote, number == 0)

    def load(self, where, source):
        """The saved page of a source, or None and a finding if it cannot be read."""
        path = os.path.join(self.base, _text(source.get("page_file")))
        if path not in self._cache:
            try:
                self._cache[path] = quote_check.load_page(path)
            except quote_check.PageError as error:  # the report shows findings, but never a full path
                self._cache[path] = str(error).replace(path, bare_name(path))
        page = self._cache[path]
        if isinstance(page, str):
            self.add("page", where, page)
            return None
        return page

    def check_pdf_page(self, where, source, pages):
        """Compare "pdf_page" with the pages on which the quote really stands."""
        number = source.get("pdf_page")
        there = "PDF page %s" % ", ".join(map(str, pages))
        if number is None:
            if pages:
                self.notes.append('%s: the quote stands on %s. If the text comes from a PDF, add it as "pdf_page".'
                                  % (where, there))
        elif not pages:
            self.add("pdf_page", where, "the saved text has no page breaks, so the page cannot be checked. Convert the "
                     'whole PDF with pdftotext, or leave "pdf_page" out.')
        elif number not in pages:
            self.add("pdf_page", where, "the quote is not on PDF page %s, but on %s" % (number, there))

    def check_quote(self, where, source, evidence, quote, first=False):
        words = len(quote.split())
        if words > MAX_QUOTE_WORDS:
            self.add("quote", where, "the quote has %d words; the limit is %d" % (words, MAX_QUOTE_WORDS))
        if not quote_check.normalize(quote):
            self.add("quote", where, "the quote is empty")
            return
        if evidence == "read":
            self.stats["quotes_read"] += 1
            return
        if not self.pages:
            return
        name = _text(source.get("page_file"))
        if not name:
            self.add("page", where, 'evidence "checked" needs the saved page in "page_file"')
            return
        page = self.load(where, source)
        if page is None:
            return
        expected = _text(source.get("page_sha256"))
        if expected and expected.lower() != page["sha256"]:
            self.add("page", where, "the saved page changed since the check (SHA-256 differs)")
        result = quote_check.find_quote(page["text"], quote)
        if result["found"]:
            self._matched.add((name, quote_check.normalize(quote)))
            self.stats["quotes_checked"] = len(self._matched)
            if first:
                self.check_pdf_page(where, source, result["pdf_pages"])
        else:
            message = 'quote not on the page: "%s" (%s)' % (quote, result["reason"])
            if result["closest"]:
                message += '; closest: "%s"' % result["closest"]
            gap = quote_check.missing_text(page["text"])
            if gap:
                message += "; %s" % gap
            self.add("quote", where, message)

    # --- numbers ---

    def evidence_text(self, claim):
        """Return (quoted lines, titles). Titles only count if they really are on the page."""
        parts, titles = [], []
        for source in claim.get("sources") or []:
            if source.get("evidence") == "summary":
                continue
            parts += list(source.get("quotes") or [])
            title = _text(source.get("title"))
            page = self._cache.get(os.path.join(self.base, _text(source.get("page_file"))))
            if source.get("evidence") == "read" or not self.pages or (
                    isinstance(page, dict) and title
                    and quote_check.find_quote(page["title"] + "\n" + page["text"], title)["found"]):
                titles.append(title)
        return "\n".join(parts), "\n".join(titles)

    def check_numbers(self, where, claim):
        status = claim.get("status")
        evidence, titles = self.evidence_text(claim)
        derived = self.check_derivations(where, claim, evidence)
        known = evidence + "\n" + "\n".join(derived)
        wording = "\n".join(context_of(claim) + [_text(claim.get("claim"))])
        if status in SOURCED:
            known_dates = [titles] + [_text(s.get(k)) for s in claim.get("sources") or []
                                      for k in ("published", "retrieved")]
            missing = receipts_numbers.missing(
                _text(claim.get("reason")), known + "\n" + wording, "\n".join(known_dates), words=False)
            if rests_on_summary(claim):
                self.mark_summary(claim, "reason", where, missing)
                missing = []
            for raw in missing:
                self.add("number", where, '"%s" is in the reason, but neither in a quoted line nor in the claim '
                         "(is the unit missing?)" % raw)
        if status == "confirmed" and not is_summary_only(claim):
            for raw in receipts_numbers.missing(wording, known, titles):
                self.add("number", where, '"%s" is in the claim, but in no quoted line. Quote the line that '
                         "shows it, or change the status." % raw)
        fix = _text(claim.get("fix"))
        if fix:
            if status not in SOURCED:
                known, titles = wording, ""
            missing = receipts_numbers.missing(fix, known, titles)
            if rests_on_summary(claim):
                # what the author already wrote is not new; the rest can only come from the summary
                new = receipts_numbers.changed(fix, wording)
                self.mark_summary(claim, "fix", where, [raw for raw in missing if raw in new])
                missing = []
            for raw in missing:
                self.add("number", where, '"%s" is in the suggested fix, but has no receipt' % raw)
        if status in SOURCED and not _text(claim.get("scope_note")):
            quotes = [q for s in claim.get("sources") or [] for q in s.get("quotes") or []]
            for sentence in ([wording] if status == "confirmed" else []) + ([fix] if fix else []):
                for message in receipts_scope.mismatches(sentence, quotes):
                    self.add("scope", where, message)

    def check_derivations(self, where, claim, evidence):
        accepted = []
        entries = claim.get("derived") or []
        factors = {}  # operand as written -> scales it is quoted with
        for number in receipts_numbers.find_numbers(evidence)[0]:
            for value, _ in number.values:
                factors.setdefault(abs(value / number.factor), set()).add(number.factor)
        for entry in entries:
            expression, result = _text(entry.get("calculation")), _text(entry.get("result"))
            try:
                value, operands = receipts_numbers.calculate(expression)
            except ValueError as error:
                self.add("sum", where, "cannot check %r: %s" % (expression, error))
                continue
            quoted = [o for o in operands if o not in (1, 100)]
            unknown = [str(o) for o in quoted if abs(o) not in factors]
            if unknown or not quoted:
                self.add("sum", where, "%s in %r is in no quoted line" % (", ".join(unknown) or "nothing", expression))
                continue
            shared = set.intersection(*(factors[abs(o)] for o in quoted))
            if not shared:
                self.add("sum", where, "%r mixes different units (for example thousand and million)" % expression)
                continue
            stated = receipts_numbers.find_numbers(result)[0]
            allowed = {abs(value)} | {abs(value) * factor for factor in shared}
            if len(stated) != 1 or not any(
                    abs(a - abs(v)) * 2 <= step for v, step in stated[0].values for a in allowed):
                self.add("sum", where, "%s = %s, not %r" % (expression, _short(value), result))
                continue
            accepted.append(result)
        return accepted

    # --- coverage ---

    def check_coverage(self):
        spans = []

        def cover(entry, where):
            passage = _text(entry.get("claim") or entry.get("text"))
            found = locate(self.text, passage)
            spans.extend(found)
            if passage and not found:
                self.add("claim", where, 'not word for word in the text: "%s"' % passage)
            return found

        candidates = receipts_extract.extract(self.text)
        bounds = list(receipts_extract.sentences(self.text))
        owners = [("claim %s" % claim.get("id", position), place)
                  for position, claim in enumerate(self.ledger["claims"], start=1)
                  for place in locate(self.text, _text(claim.get("claim")))]
        owners += [("a claim kept for later", place) for entry in self.ledger.get("later", [])
                   for place in locate(self.text, _text(entry.get("claim") or entry.get("text")))]
        for position, claim in enumerate(self.ledger["claims"], start=1):
            where = "claim %s" % claim.get("id", position)
            found = cover(claim, where)
            for context in context_of(claim):
                places = locate(self.text, context)
                if not places:
                    self.add("context", where, 'the context is not word for word in the text: "%s"' % context)
                # it accounts for the words it copies, but only in the sentence of its own claim
                spans.extend(place for place in places for start, end in bounds
                             if found and start <= found[0][0] < end and start <= place[0] < end)
            if claim.get("status") in SOURCED and found:
                self.check_context(where, claim, found[0], candidates, bounds, owners)
        for entry in self.ledger.get("set_aside", []):
            text = _text(entry.get("text"))
            found = cover(entry, "set aside")
            if len(found) > 1 or len(text.split()) < 2:
                self.add("set_aside", "set aside", '"%s" is too short to say which passage is meant; copy more of '
                         "the sentence" % text)
            if len(_text(entry.get("why"))) < 4:
                self.add("reason", "set aside", 'say why this is not a claim: "%s"' % text)
            self.stats["candidates_set_aside"] += sum(
                1 for item in candidates if any(a <= item["start"] and item["end"] <= b for a, b in found))
        for entry in self.ledger.get("later", []):
            cover(entry, "later")
        self.stats["candidates"] = len(candidates)
        for item in candidates:
            if not any(a <= item["start"] and item["end"] <= b for a, b in spans):
                self.add("coverage", "text %d:%d" % (item["line"], item["column"]),
                         '"%s" (%s) is in no claim and was not set aside. Sentence: "%s"'
                         % (" ".join(item["snippet"].split()), item["type"], item["sentence"]))

    def check_context(self, where, claim, span, candidates, bounds, owners):
        """A claim split from its sentence keeps the dates that count for it, and takes no other claim's date."""
        if not receipts_numbers.find_numbers(_text(claim.get("claim")))[0]:
            return
        start, end = next((b for b in bounds if b[0] <= span[0] < b[1]), span)
        roles = []  # (date, its role for this claim, the claim it stands in)
        for item in candidates:
            if item["type"] != "date" or not start <= item["start"] < end or span[0] <= item["start"] < span[1]:
                continue
            if not receipts_numbers.find_dates(item["snippet"])[0]:
                continue
            owner, place = next(((name, p) for name, p in owners if p[0] <= item["start"] and item["end"] <= p[1]
                                 and (p[1] <= span[0] or span[1] <= p[0])), (None, None))
            role = receipts_clauses.MISSING if owner is None else receipts_clauses.role(
                self.text[start:end], *((x - start, y - start) for x, y in (span, (item["start"], item["end"]), place)))
            roles.append((item, role, owner))
        context = context_of(claim)
        if not receipts_numbers.find_dates(" ".join([_text(claim.get("claim"))] + context))[0]:
            for item, role, _ in roles:
                if role == receipts_clauses.MISSING:
                    self.add("context", where, 'the sentence says "%s", but the claim does not. Add those words '
                             'as "context".' % item["snippet"])
                    return
        for item, role, owner in roles:
            if role != receipts_clauses.FOREIGN:
                continue
            for passage in context:
                places = locate(self.text, passage)
                if any(a <= item["start"] and item["end"] <= b for a, b in places) and all(
                        start <= a < end for a, _ in places):
                    self.add("context", where, '"%s" dates %s, not this claim. Take it out of the "context".'
                             % (item["snippet"], owner))


def _short(value):
    return format(value.quantize(receipts_numbers.Decimal("0.0001")).normalize(), "f")


def verify(ledger, base, text=None, pages=True, max_age=None, today=None):
    return Verifier(ledger, base, text, pages, max_age, today).run()


def load_text(ledger, base, path=None):
    """Read the original text from --text or from "text_file" in the ledger."""
    if path is None:
        name = _text(ledger.get("text_file"))
        if not name:
            return None
        path = os.path.join(base, name)
    try:
        return receipts_extract.read_input(path)
    except OSError as error:
        raise LedgerError("cannot read the text %s: %s" % (path, error.strerror or error))
    except UnicodeDecodeError:
        raise LedgerError("the text %s is not UTF-8" % path)


def summary_line(result):
    quotes = result.stats["quotes_checked"]
    parts = ["%d quote%s matched word for word against saved pages" % (quotes, "" if quotes == 1 else "s")]
    if not result.pages:
        parts = ["quotes not compared with their pages"]
    if result.stats["quotes_read"]:
        parts.append("%d read on the page but not matched by script" % result.stats["quotes_read"])
    unchecked = result.stats["pdf_pages_unchecked"]
    if unchecked:
        parts.append("%d PDF page number%s not checked" % (unchecked, "" if unchecked == 1 else "s"))
    if result.stats["candidates"] is not None and not any(f["code"] == "coverage" for f in result.findings):
        total, aside = result.stats["candidates"], result.stats["candidates_set_aside"]
        parts.append("all %d hits of the extractor accounted for (%d in claims, %d set aside)" % (
            total, total - aside, aside))
    return "; ".join(parts)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="receipts_verify.py",
        description="Check a receipts ledger: coverage, quotes, numbers, fixes, sums, status and age.",
        epilog="Exit codes: 0 = everything holds, 1 = findings, 2 = error.",
    )
    parser.add_argument("ledger", help="the ledger file, usually receipts.json")
    parser.add_argument("--text", help="the original text (default: \"text_file\" in the ledger)")
    parser.add_argument("--no-pages", action="store_true",
                        help="do not compare quotes with saved pages (when the pages are not kept)")
    parser.add_argument("--max-age", type=int, metavar="DAYS", help="report sources retrieved more than DAYS ago")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    base = os.path.dirname(os.path.abspath(args.ledger))
    try:
        ledger = load_ledger(args.ledger)
        text = load_text(ledger, base, args.text)
        result = verify(ledger, base, text, not args.no_pages, args.max_age)
    except LedgerError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"ok": not result.findings, "headline": headline(ledger), "findings": result.findings,
                          "notes": result.notes, "stats": result.stats}, indent=2, ensure_ascii=False))
    else:
        for finding in result.findings:
            print("[%s] %s: %s" % (finding["code"], finding["where"], finding["message"]))
        for note in result.notes:
            print("note: %s" % note)
        print("%s%s" % ("\n" if result.findings or result.notes else "", headline(ledger)))
        if result.findings:
            print("LEDGER NOT OK: %d finding%s" % (len(result.findings), "" if len(result.findings) == 1 else "s"))
        else:
            print("LEDGER OK: %s" % summary_line(result))
    return 1 if result.findings else 0


if __name__ == "__main__":
    sys.exit(main())
