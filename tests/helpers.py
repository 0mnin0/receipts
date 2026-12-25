"""Shared paths and helpers for the tests."""

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "receipts")
SCRIPTS = os.path.join(SKILL, "scripts")
EXAMPLES = os.path.join(ROOT, "examples")
EXTRACT, QUOTE, VERIFY, RENDER = (
    os.path.join(SCRIPTS, "receipts_%s.py" % name) for name in ("extract", "quote_check", "verify", "render"))

if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)


def run(script, *args, stdin=None):
    """Run a script with the current Python and return (exit_code, stdout, stderr)."""
    proc = subprocess.run([sys.executable, script] + list(args), input=stdin, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    return proc.returncode, proc.stdout, proc.stderr


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def write(directory, name, content):
    path = os.path.join(directory, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(content if isinstance(content, bytes) else content.encode("utf-8"))
    return path


# A made-up page, text and ledger. None of these numbers describes anything real.
PAGE = """<!DOCTYPE html>
<html><head><title>Network report 2024 | Example Agency</title><style>p { color: red }</style></head>
<body><h1>Network report 2024</h1>
<p>At the end of 2024, <b>1,140</b> stations were open to the public.</p>
<p>The error rate was 14.1&nbsp;% in 2023 and
12.4&nbsp;% in 2024. Traffic changed by \u22125 % on the so\u2011called \u201ccore\u201d network \u2013 a first.</p>
<table><tr><th>Year</th><th>Budget</th></tr><tr><td>2024</td><td>450.4 million</td></tr>
<tr><td>2023</td><td>449.2 million</td></tr></table>
<script>var hidden = "77 stations are secret";</script></body></html>
"""

TEXT = """The network had 1,200 stations at the end of 2024. The error rate was 12.4% in 2024.
The budget grew by 1.2 million. A new study found that 80 percent of riders are happy.
I think the new logo looks great. See part 2 for more.
"""


def ledger():
    """A fresh, valid ledger for TEXT and PAGE."""
    def source(*quotes):
        return {"url": "https://example.org/network-report", "title": "Network report 2024",
                "publisher": "Example Agency", "retrieved": "2026-01-31", "rank": "primary",
                "evidence": "checked", "page_file": "pages/1.html", "quotes": list(quotes)}
    return {
        "checked_on": "2026-01-31",
        "text_file": "text.md",
        "claims": [
            {"id": 1, "claim": "The network had 1,200 stations at the end of 2024", "status": "differs",
             "reason": "The report counts 1,140 open stations.",
             "fix": "The network had 1,140 stations at the end of 2024",
             "sources": [source("At the end of 2024, 1,140 stations were open to the public.")]},
            {"id": 2, "claim": "The error rate was 12.4% in 2024", "status": "confirmed",
             "sources": [source("The error rate was 14.1 % in 2023 and 12.4 % in 2024.")]},
            {"id": 3, "claim": "The budget grew by 1.2 million", "status": "confirmed",
             "derived": [{"calculation": "450.4 - 449.2", "result": "1.2 million"}],
             "sources": [source("2024 450.4 million", "2023 449.2 million")]},
            {"id": 4, "claim": "A new study found that 80 percent of riders are happy", "status": "no source found",
             "reason": "No opened page names this study.",
             "tried": [{"query": "study riders happy 80 percent", "opened": ["https://example.org/news"]}]},
            {"id": 5, "claim": "I think the new logo looks great", "status": "not checkable", "reason": "Opinion."},
        ],
        "set_aside": [{"text": "See part 2", "why": "reference to another post"}],
        "later": [],
    }


def write_case(directory, data=None, text=TEXT, page=PAGE):
    """Write ledger, text and page into directory; return the ledger path."""
    write(directory, "text.md", text)
    write(directory, "pages/1.html", page)
    return write(directory, "receipts.json", json.dumps(data if data is not None else ledger(), ensure_ascii=False))


def pdf(*pages):
    """A small real PDF with one line of text per entry. Every page is a list of lines; an empty list is a blank page."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               "<< /Type /Pages /Count %d /Kids [%s] >>" % (
                   len(pages), " ".join("%d 0 R" % (4 + 2 * i) for i in range(len(pages)))),
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for number, lines in enumerate(pages):
        text = "".join("BT /F1 11 Tf 60 %d Td (%s) Tj ET\n" % (
            760 - 20 * i, re.sub(r"([()\\\\])", r"\\\1", line)) for i, line in enumerate(lines))
        objects += ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R "
                    "/Resources << /Font << /F1 3 0 R >> >> >>" % (5 + 2 * number),
                    "<< /Length %d >>\nstream\n%sendstream" % (len(text), text)]
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += "%d 0 obj\n%s\nendobj\n" % (number, body)
    table = "".join("%010d 00000 n \n" % offset for offset in offsets)
    return ("%sxref\n0 %d\n0000000000 65535 f \n%strailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        out, len(objects) + 1, table, len(objects) + 1, len(out))).encode("latin-1")
