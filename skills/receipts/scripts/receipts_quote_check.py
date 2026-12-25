#!/usr/bin/env python3
"""Check that a quote appears word for word in the saved text of a page.

Only whitespace, line breaks, typographic quotation marks and dashes are
treated as equal. Everything else has to match exactly, including every digit.

A match is rejected when it is cut in a way that changes the meaning of a
number: "4.1 %" inside "14.1 %", "5 %" inside "-5 %", or "449" when the page
says "449 million".

Reads plain text and saved HTML (tags are removed first). Convert a PDF to
text before checking it, for example with: pdftotext -layout file.pdf page.txt
pdftotext ends every page with a form feed. If the text has them, the script also
prints the page: "PDF page 34" is the 34th page of the file, not the printed number.

Read-only: this script never writes or changes any file.
Standard library only, Python 3.9+, no network access.

With --find, it prints the lines of the page that contain some words. Use it to
locate the exact line before you quote it.

Exit codes: 0 = quote found, 1 = quote not found, 2 = error.
"""

import argparse
import collections
import difflib
import hashlib
import json
import re
import sys
from html.parser import HTMLParser

MAX_BYTES = 40 * 1024 * 1024
BLANK_PAGE = 5  # a PDF page with fewer words has no text of its own, at most a page number or a stamp
SCAN = 10  # a PDF with fewer words per page is probably a scan
CONTEXT = 90

SINGLE_QUOTES = "\u2018\u2019\u201a\u201b\u2032\u00b4`"
DOUBLE_QUOTES = "\u201c\u201d\u201e\u201f\u2033\u00ab\u00bb"
DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"
CHARS = {}
CHARS.update({ord(c): "'" for c in SINGLE_QUOTES})
CHARS.update({ord(c): '"' for c in DOUBLE_QUOTES})
CHARS.update({ord(c): "-" for c in DASHES})
INVISIBLE = "\u200b\u2060\ufeff"

UNIT_AFTER = re.compile(
    r"\s?(?:%|per\s?cent|percentage|prozent|thousand|million|billion|trillion|mio|mrd|milli|bn\b|mn\b)", re.IGNORECASE)
ELLIPSIS = re.compile(r"\[\s*(?:\.\.\.|\u2026)\s*\]|\.\.\.|\u2026")


class PageError(Exception):
    """The page file cannot be used (exit code 2)."""


# --- HTML to text -----------------------------------------------------------

class _TextFromHTML(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg", "head"}
    BLOCK = {
        "address", "article", "aside", "blockquote", "br", "caption", "dd", "details", "div", "dl",
        "dt", "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5",
        "h6", "header", "hr", "li", "main", "nav", "ol", "option", "p", "pre", "section", "select",
        "summary", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.title = []
        self.depth = 0
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "body":
            self.depth = 0
        elif tag in self.SKIP:
            self.depth += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in self.SKIP:
            self.depth = max(0, self.depth - 1)
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        elif not self.depth:
            self.parts.append(data)


def html_to_text(source):
    """Return (title, text) of an HTML document. Script and style are dropped."""
    parser = _TextFromHTML()
    parser.feed(source)
    parser.close()
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" ?\n[ \n]*", "\n", text).strip()
    return " ".join("".join(parser.title).split()), text


def looks_like_html(source, path=""):
    head = source[:2000].lstrip().lower()
    return (path.lower().endswith((".html", ".htm", ".xhtml"))
            or head.startswith(("<!doctype html", "<html"))
            or ("<html" in head and "<head" in source[:20000].lower()))


def load_page(path):
    """Read a saved page. Returns a dict with text, title, sha256 and words."""
    try:
        with open(path, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
    except OSError as error:
        raise PageError("cannot read %s: %s" % (path, error.strerror or error))
    if len(data) > MAX_BYTES:
        raise PageError("%s is larger than %d MB" % (path, MAX_BYTES // (1024 * 1024)))
    if data[:5] == b"%PDF-":
        raise PageError("%s is a PDF. Convert it first, for example: pdftotext -layout file.pdf page.txt" % path)
    try:
        source = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        match = re.search(rb"charset=[\"']?([\w-]+)", data[:4000])
        try:
            source = data.decode(match.group(1).decode("ascii") if match else "cp1252")
        except (LookupError, UnicodeDecodeError):
            raise PageError("%s is not readable text" % path)
    if "\x00" in source:
        raise PageError("%s looks like a binary file" % path)
    title = ""
    if looks_like_html(source, path):
        title, source = html_to_text(source)
    return {"text": source, "title": title, "sha256": hashlib.sha256(data).hexdigest(),
            "words": len(source.split())}


# --- matching ---------------------------------------------------------------

def normalize_with_map(text):
    """Normalise text and return (normalised, positions in the original)."""
    out = []
    positions = []
    for index, char in enumerate(text):
        if char in INVISIBLE:
            continue
        if char.isspace():
            if out and out[-1] == " ":
                continue
            char = " "
        else:
            char = CHARS.get(ord(char), char)
        out.append(char)
        positions.append(index)
    return "".join(out), positions


def normalize(text):
    return normalize_with_map(text)[0].strip()


def page_at(page_text, position):
    """The page of the PDF at a position in its text, counted from 1, or None if the text has no page breaks."""
    return page_text.count("\f", 0, position) + 1 if "\f" in page_text else None


def _ranges(numbers):
    """[1, 2, 3, 7] as "1-3, 7"."""
    parts = []
    for number in numbers:
        if parts and parts[-1][1] == number - 1:
            parts[-1][1] = number
        else:
            parts.append([number, number])
    return ", ".join("%d" % a if a == b else "%d-%d" % (a, b) for a, b in parts)


def missing_text(page_text):
    """Why a line may be missing from the text of a PDF: it is a scan, or some pages have no text. Else None."""
    if "\f" not in page_text:
        return None
    pages = page_text.split("\f")
    if len(pages) > 1 and not pages[-1].strip():
        pages.pop()  # the form feed after the last page
    words = [len(page.split()) for page in pages]
    if sum(words) < SCAN * len(pages):
        return ("the PDF has almost no text: %d word%s on %d page%s. It is probably a scan. Look at the page as an "
                'image; if you can read the line there, the evidence is "read", with "scan": true'
                % (sum(words), "" if sum(words) == 1 else "s", len(pages), "" if len(pages) == 1 else "s"))
    blank = [number for number, count in enumerate(words, start=1) if count < BLANK_PAGE]
    if blank:
        return "PDF page%s %s ha%s no text or hardly any. If the line should be there, look at the page as an image" % (
            "" if len(blank) == 1 else "s", _ranges(blank), "s" if len(blank) == 1 else "ve")
    return None


def _cut(page, start, end):
    """Explain why the match page[start:end] is cut mid-number or mid-word, or return None."""
    first, last = page[start], page[end - 1]
    before = page[start - 1] if start else " "
    before2 = page[start - 2] if start > 1 else " "
    after = page[end] if end < len(page) else " "
    after2 = page[end + 1] if end + 1 < len(page) else " "
    if (first.isdigit() and (before.isdigit() or (before in ".," and before2.isdigit()))) or (
            last.isdigit() and (after.isdigit() or (after in ".," and after2.isdigit()))):
        return "the quote cuts a longer number in half"
    if first.isdigit() and before == "-" and not before2.isalnum() and before2 not in ")%":
        return "the quote drops a minus sign"
    if (first.isalpha() and before.isalpha()) or (last.isalpha() and after.isalpha()):
        return "the quote cuts a word in half"
    if last.isdigit() and UNIT_AFTER.match(page[end:end + 14]):
        return "the quote drops the unit that follows the number"
    return None


def _closest(page, quote):
    """Return (passage, differences) for the passage most similar to the quote."""
    words = page.split(" ")
    wanted = quote.split(" ")
    size = len(wanted)
    if size < 3 or not words:
        return None
    counts = collections.Counter(words)
    anchors = sorted((w for w in set(wanted) if w in counts), key=lambda w: counts[w])[:4]
    if not anchors:
        return None
    index = collections.defaultdict(list)
    for position, word in enumerate(words):
        if word in anchors:
            index[word].append(position)
    target = collections.Counter(wanted)
    best = (0, 0)
    for anchor in anchors:
        offset = wanted.index(anchor)
        for position in index[anchor][:400]:
            start = max(0, position - offset)
            score = sum((collections.Counter(words[start:start + size]) & target).values())
            if score > best[0]:
                best = (score, start)
    if best[0] < max(3, size * 0.5):
        return None
    found = words[best[1]:best[1] + size]
    changes = []
    for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, wanted, found, autojunk=False).get_opcodes():
        if tag != "equal":
            changes.append({"quote": " ".join(wanted[a1:a2]), "page": " ".join(found[b1:b2])})
    return " ".join(found), changes


def find_quote(page_text, quote):
    """Look for a quote. Returns a dict with found, reason, position, context, closest.

    "pdf_pages" lists every page of the PDF on which the quote stands. A quote that
    runs across a page break counts for the page on which it starts.
    """
    result = {"found": False, "reason": None, "position": None, "line": None, "pdf_pages": [],
              "context": None, "closest": None, "differences": []}
    needle = normalize(quote)
    page, positions = normalize_with_map(page_text)
    if not needle:
        result["reason"] = "the quote is empty"
        return result
    problem = None
    start = page.find(needle)
    while start != -1:
        end = start + len(needle)
        problem = _cut(page, start, end)
        left, right = max(0, start - CONTEXT), min(len(page), end + CONTEXT)
        context = ("..." if left else "") + page[left:right].strip() + ("..." if right < len(page) else "")
        if problem is None:
            origin = positions[start]
            number = page_at(page_text, origin)
            if not result["found"]:
                result.update(found=True, reason=None, position=origin,
                              line=page_text.count("\n", 0, origin) + 1, context=context)
            if number is None:
                return result
            if number not in result["pdf_pages"]:
                result["pdf_pages"].append(number)
        elif not result["found"]:
            result["context"] = context
        start = page.find(needle, start + 1)
    if result["found"]:
        return result
    if problem:
        result["reason"] = problem
        return result
    result["reason"] = "not in the page text"
    if ELLIPSIS.search(quote):
        result["reason"] = "the quote contains an ellipsis; quote one unbroken passage, or two separate ones"
    near = _closest(page, needle)
    if near:
        result["closest"], result["differences"] = near
    return result


def pages_and_lines_with(page_text, words, limit=20):
    """(page of the PDF or None, line) for lines with all the words, in any case. Long lines are cut."""
    wanted = normalize(words).lower().split()
    found = []
    position = 0
    for line in re.split("[\n\f]", page_text):
        plain = normalize(line)
        lower = plain.lower()
        if wanted and all(word in lower for word in wanted):
            start = max(0, lower.index(wanted[0]) - 200)
            cut = plain[start:start + 500]
            found.append((page_at(page_text, position),
                          ("..." if start else "") + cut + ("..." if start + 500 < len(plain) else "")))
        position += len(line) + 1
    return found[:limit]


def lines_with(page_text, words, limit=20):
    """Lines of the page that contain all the words, in any case. Long lines are cut around the first word."""
    return [line for _, line in pages_and_lines_with(page_text, words, limit)]


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="receipts_quote_check.py",
        description="Check that a quote appears word for word in the saved text of a page.",
        epilog="Exit codes: 0 = quote found, 1 = quote not found, 2 = error.",
    )
    parser.add_argument("page", help="saved page: plain text or HTML")
    parser.add_argument("quote", nargs="?", help="the quote, in quotation marks")
    parser.add_argument("--find", metavar="WORDS", help="print the lines of the page that contain all these words")
    parser.add_argument("--json", action="store_true", help="print JSON, including the SHA-256 of the file")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        page = load_page(args.page)
    except PageError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    gap = missing_text(page["text"])
    if args.find:
        found = pages_and_lines_with(page["text"], args.find)
        lines = [line for _, line in found]
        if args.json:
            data = {"page": args.page, "title": page["title"], "lines": lines}
            if page_at(page["text"], 0):
                data["pdf_pages"] = [number for number, _ in found]
            if gap and not found:
                data["note"] = gap
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print("title: %s" % (page["title"] or "-"))
            print("\n".join("- %s%s" % ("PDF page %d: " % number if number else "", line) for number, line in found)
                  or "No line contains: %s" % args.find)
            if gap and not found:
                print("  note: %s" % gap)
        return 0 if lines else 1
    if not normalize(args.quote or ""):
        print("error: the quote is empty", file=sys.stderr)
        return 2
    result = find_quote(page["text"], args.quote)
    if args.json:
        if not page_at(page["text"], 0):
            del result["pdf_pages"]
        if gap and not result["found"]:
            result["note"] = gap
        result.update(page=args.page, title=page["title"], sha256=page["sha256"], page_words=page["words"])
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif result["found"]:
        print("FOUND (%sline %d of the page text)" % (
            "PDF page %s; " % ", ".join(map(str, result["pdf_pages"])) if result["pdf_pages"] else "", result["line"]))
        print("  context: %s" % result["context"])
    else:
        print("NOT FOUND: %s" % result["reason"])
        if result["context"]:
            print("  context: %s" % result["context"])
        if result["closest"]:
            print("  closest: %s" % result["closest"])
            for change in result["differences"]:
                print("  quote has \"%s\", page has \"%s\"" % (change["quote"], change["page"]))
        if gap:
            print("  note: %s" % gap)
        elif page["words"] < 60:
            print("  note: the page text has only %d words. It may be a cookie or error page." % page["words"])
    return 0 if result["found"] else 1


if __name__ == "__main__":
    sys.exit(main())
