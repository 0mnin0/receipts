#!/usr/bin/env python3
"""Turn a verified receipts ledger into a report.

Formats:
  md     the report in the format of references/report-format.md
  short  only the claims where something is to be done, for a short text
  svg    the same result as a till receipt, for a slide or a post

The ledger is checked first with receipts_verify.py. If anything does not
hold, nothing is rendered; the findings go to standard error. With
--allow-unverified the output is rendered anyway and names every open finding
at the top. That is meant for findings that are demonstrably wrong.

The result goes to standard output. Read-only: this script never writes or
changes any file. Standard library only, Python 3.9+, no network access.

Exit codes: 0 = rendered, 1 = ledger has findings, 2 = error.
"""

import argparse
import os
import re
import sys
from html import escape

sys.dont_write_bytecode = True  # leave no __pycache__ in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import receipts_extract  # noqa: E402
import receipts_verify as rv  # noqa: E402

LOCKED = ("The source exists, but the part with the number is locked. This does not confirm the number. "
          "If you have the document, add the file and run the check again.")
NOTHING = "No checkable claims found, so nothing was looked up. This says nothing about whether the text is right."
SUPPLIED = "from a file you supplied"
CLOSING = "Checked on %s. Sources can change; open the links before you publish."


def cell(value):
    """Make a string safe for one Markdown table cell."""
    return " ".join(str(value).split()).replace("|", "\\|")


def label(claim):
    return claim["status"] + (" (summary only)" if rv.is_summary_only(claim) else "")


def key(source):
    """What makes two entries the same source: the address, or the name of the user's file."""
    return rv.bare_name(source["file_name"]) if rv.is_user_file(source) else source["url"]


def cite(source, pages=()):
    """The line to copy. pages: the pages of the PDF that are quoted, in the numbering of the file."""
    parts = []
    if source.get("publisher"):
        parts.append(source["publisher"].strip().rstrip("."))
    parts.append('"%s"' % source["title"].strip())
    published = str(source.get("published") or "").strip()
    if rv.is_user_file(source):
        published = "".join(re.findall(r"\d{4}", published)[:1])
    if published:
        parts.append(published)
    if pages:
        parts.append("PDF page%s %s" % ("" if len(pages) == 1 else "s", ", ".join(map(str, sorted(pages)))))
    if rv.is_user_file(source):  # no address is known, and none is made up
        return ", ".join(parts)
    return "%s, %s (retrieved %s)" % (", ".join(parts), source["url"].strip(), source["retrieved"])


def pdf_page(source):
    return "PDF page %s" % source["pdf_page"] if source.get("pdf_page") else ""


def link(source):
    if rv.is_user_file(source):
        return "%s, %s (%s)" % (cell(source["title"]), cell(key(source)), SUPPLIED)
    title = cell(source["title"]).replace("[", "\\[").replace("]", "\\]")
    return "[%s](<%s>)" % (title, source["url"].strip().replace("|", "%7C").replace(">", "%3E"))


def source_cell(claim):
    lines = [", ".join(filter(None, (
        link(source), pdf_page(source),
        "%s %s" % ("opened" if rv.is_user_file(source) else "retrieved", source["retrieved"]), source["rank"])))
        for source in claim.get("sources") or []]
    if claim["status"] == rv.PAYWALL:
        blocked = claim["blocked"]
        lines.append("locked: %s, %s, page opened %s%s" % (
            link(blocked), cell(blocked["publisher"]), blocked["retrieved"],
            "" if blocked.get("page_file") else " (title not matched by script)"))
    return "<br>".join(lines) or "-"


def read_mark(source):
    """What to say about a quote that no script has matched."""
    if source["evidence"] != "read":
        return ""
    return " (read from a scan, check the page)" if source.get("scan") else " (not matched by script)"


def quote_cell(claim):
    lines = []
    for source in claim.get("sources") or []:
        if source["evidence"] == "summary":
            lines.append("no exact line: the tool returned a summary")
        for quote in source.get("quotes") or []:
            lines.append('"%s"' % cell(quote) + read_mark(source))
    return "<br>".join(lines) or "-"


def claim_cell(claim):
    """The claim as in the text; words taken from elsewhere in the text stand in brackets."""
    context = " ... ".join(rv.context_of(claim))
    return cell(("[%s] " % context if context else "") + claim["claim"])


def bracket(mark):
    return " (%s)" % mark if mark else ""


def fix_cell(claim, result):
    mark = result.summary_mark(claim, "fix")
    return cell(claim.get("fix") or "-") + ("<br>(%s)" % cell(mark) if mark else "")


def before_after(claim, text):
    """The whole sentence before and after the fix, or claim and fix if the text is not at hand."""
    places = rv.locate(text, claim["claim"]) if text else []
    if places:
        start, end = places[0]
        for a, b in receipts_extract.sentences(text):
            if a <= start and end <= b:
                fix, rest = claim["fix"].strip(), text[end:b]
                if rest[:1] in tuple(".,;:!?") and fix.endswith(rest[:1]):
                    fix = fix[:-1]
                return tuple(" ".join(s.split()) for s in (text[a:b], text[a:start] + fix + rest))
    return " ".join(claim["claim"].split()), " ".join(claim["fix"].split())


def set_aside(ledger):
    entries = ledger.get("set_aside") or []
    if not entries:
        return []
    return ["", "## Set aside, not a claim", ""] + [
        '- "%s": %s' % (" ".join(e.get("text", "").split()), " ".join(e.get("why", "").split())) for e in entries]


def open_findings(result):
    return "%d open finding%s" % (len(result.findings), "" if len(result.findings) == 1 else "s")


def findings_block(result):
    return ["**Script check not passed, %s:**" % open_findings(result), ""] + [
        "- %s (%s): %s" % (" ".join(f["where"].split()), f["code"], " ".join(f["message"].split()))
        for f in result.findings] + [""]


def ids(claims):
    return ", ".join("#%d" % c["id"] for c in claims)


def shortened(text, width=80):
    """The author's words, cut at a space if they are long."""
    lines = wrap(text, width)
    return lines[0] + (" ..." if lines[1:] else "")


def locked_block(claims):
    locked = [c for c in claims if c["status"] == rv.PAYWALL]
    return ["**Behind a paywall (%s):** %s" % (ids(locked), LOCKED), ""] if locked else []


def render_short(ledger, result, text=None):
    """Only what needs a decision. What limits the check is named here as well, not only in the full report."""
    claims = ledger["claims"]
    out = ["# Receipts, short form", "", rv.headline(ledger), ""]
    if not claims and not result.findings:
        return "\n".join(out + [NOTHING]) + "\n"
    if result.findings:
        out += findings_block(result)
    for claim in claims:
        if claim["status"] in ("confirmed", "not checkable"):
            continue
        fixed = claim["status"] in rv.SOURCED
        before, after = before_after(claim if fixed else dict(claim, fix=claim["claim"]), text)
        out += ["**#%d, %s:** %s" % (claim["id"], label(claim), before)]
        if fixed:
            out.append("- Corrected: %s%s" % (after, bracket(result.summary_mark(claim, "fix"))))
            out += ["- Source: %s" % ", ".join(filter(None, (link(s), pdf_page(s)))) for s in claim["sources"]]
        else:
            out.append("- Why: %s" % " ".join(claim["reason"].split()))
        if claim["status"] == rv.PAYWALL:
            out.append("- Locked: %s, %s" % (link(claim["blocked"]), " ".join(claim["blocked"]["publisher"].split())))
        out.append("")
    out += locked_block(claims)

    def having(test):
        return [c for c in claims if any(test(s) for s in c.get("sources") or [])]

    names = {"confirmed": "Confirmed", "not checkable": "Not checkable"}
    for status, name in names.items():
        listed = ["#%d %s" % (c["id"], shortened(c["claim"])) for c in claims if c["status"] == status]
        if listed:
            out += ["%s: %s" % (name, "; ".join(listed)), ""]
    limits = []
    for claim in claims:
        if rv.is_summary_only(claim):
            limits.append("- #%d rests on a summary of the page, not on its text. Check the line yourself: %s" % (
                claim["id"], ", ".join(link(s) for s in claim["sources"])))
    scans = having(lambda s: s["evidence"] == "read" and s.get("scan"))
    unmatched = having(lambda s: s["evidence"] == "read" and not s.get("scan"))
    if scans:
        limits.append("- Read from a scan, check the page: %s" % ids(scans))
    if unmatched:
        limits.append("- Quote not matched by script: %s" % ids(unmatched))
    if not result.pages and having(lambda s: s["evidence"] == "checked"):
        limits.append("- Quotes not compared with their pages in this run: %s" % ids(
            having(lambda s: s["evidence"] == "checked")))
    later = len(ledger.get("later") or [])
    if later:
        limits.append("- Not checked in this pass: %d more claim%s" % (later, "" if later == 1 else "s"))
    more = [c for c in claims if c.get("hints") or c.get("scope_note") or rv.row_without_header(c)]
    if more:
        limits.append("- Notes in the full report: %s" % ids(more))
    if limits:
        out += ["Please note:", ""] + limits + [""]
    return "\n".join(out + [CLOSING % ledger.get("checked_on", "[DATE]")]) + "\n"


def render_md(ledger, result, text=None):
    claims = ledger["claims"]
    out = ["# Receipts", "", rv.headline(ledger), ""]
    if not claims and not result.findings:
        return "\n".join(out + [NOTHING] + set_aside(ledger)) + "\n"
    if result.findings:
        out += findings_block(result)
    else:
        out += ["Script check passed: %s." % rv.summary_line(result), ""]
    summary_only = sum(1 for c in claims if rv.is_summary_only(c))
    if summary_only:
        out += ["%d of the claims rest on a summary of the page, not on its text. Open the link and check the line yourself."
                % summary_only, ""]
    if any(s["rank"] == "secondary" for c in claims for s in c.get("sources") or []) and any(
            c.get("sources") and all(s["rank"] == "secondary" for s in c["sources"]) for c in claims):
        out += ["Only a secondary source was found for %s." % ids(
            [c for c in claims if c.get("sources") and all(s["rank"] == "secondary" for s in c["sources"])]), ""]
    out += ["| # | claim | status | source | exact line from source | suggested fix |", "|---|---|---|---|---|---|"]
    for claim in claims:
        out.append("| %s | %s | %s | %s | %s | %s |" % (
            claim["id"], claim_cell(claim), label(claim), source_cell(claim), quote_cell(claim),
            fix_cell(claim, result)))
    changed = [c for c in claims if c["status"] in ("differs", "outdated")]
    if changed:
        out += ["", "## Before / After"]
        for claim in changed:
            before, after = before_after(claim, text)
            out += ["", "**#%d, %s**" % (claim["id"], label(claim)), "",
                    "- Before: %s" % before,
                    "- After: %s" % after,
                    "- Why: %s" % " ".join(claim["reason"].split())]
            mark = result.summary_mark(claim, "fix", "reason")
            if mark:
                out.append("- Note: %s" % mark)
            for entry in claim.get("derived") or []:
                out.append("- Sum: %s = %s" % (entry.get("calculation"), entry.get("result")))
    derived = [c for c in claims if c not in changed and c.get("derived")]
    if derived:
        out += ["", "## Sums", ""]
        out += ["- #%d: %s = %s" % (c["id"], e.get("calculation"), e.get("result")) for c in derived for e in c["derived"]]
    notes = ["- #%d: %s%s" % (c["id"], " ".join(c["reason"].split()), bracket(result.summary_mark(c, "reason")))
             for c in claims if c["status"] == "confirmed" and c.get("reason")]
    notes += ["- #%d, scope: %s" % (c["id"], " ".join(c["scope_note"].split())) for c in claims if c.get("scope_note")]
    for claim in claims:
        for hint in claim.get("hints") or []:
            quotes = " ".join('"%s"' % " ".join(q.split()) for q in hint.get("quotes") or [])
            notes.append("- #%d: %s Source: %s%s" % (
                claim["id"], " ".join(hint["text"].split()), ", ".join(filter(None, (link(hint), pdf_page(hint)))),
                ": " + quotes + read_mark(hint) if quotes else bracket(result.summary_mark(hint, "text") or "summary only")))
    notes += ["- #%d: %s. Check them on the page." % (c["id"], rv.TABLE_ROW) for c in claims if rv.row_without_header(c)]
    if notes:
        out += ["", "## Good to know", ""] + notes
    open_claims = [c for c in claims if c["status"] not in rv.SOURCED]
    if open_claims:
        out += ["", "## No receipt", ""]
        for claim in open_claims:
            line = "- #%d, %s: %s" % (claim["id"], claim["status"], " ".join(claim["reason"].split()))
            tried = []
            for attempt in claim.get("tried") or []:
                if attempt.get("query"):
                    tried.append("searched `%s`" % " ".join(attempt["query"].replace("`", "'").split()))
                tried += ["opened <%s>" % url for url in attempt.get("opened") or []]
                tried += ["could not open <%s>" % url for url in attempt.get("failed") or []]
            out.append(line + (" Tried: %s." % "; ".join(tried) if tried else ""))
        out += ([""] + locked_block(claims))[:-1]
    if ledger.get("later"):
        out += ["", "## Not checked in this pass", ""]
        out += ["- %s" % " ".join(e.get("text", "").split()) for e in ledger["later"]]
    out += set_aside(ledger)
    cited, pages = {}, {}
    for source in [s for c in claims for s in c.get("sources") or []]:
        name = key(source)
        if name not in cited or len(cite(source)) > len(cite(cited[name])):
            cited[name] = source  # the entry that says most about the same source
        if source.get("pdf_page"):
            pages.setdefault(name, set()).add(source["pdf_page"])
    lines = [cite(source, pages.get(name, ())) for name, source in cited.items()]
    if lines:
        out += ["", "## Cite as", "", "```text"] + lines + ["```"]
    out += ["", CLOSING % ledger.get("checked_on", "[DATE]")]
    return "\n".join(out) + "\n"


# --- till receipt -----------------------------------------------------------

WIDTH = 480
MARGIN = 30
PAPER, INK, FAINT = "#fbfaf6", "#1d1d1b", "#6b6a64"
COLORS = {"confirmed": "#1b6b3a", "differs": "#b3261e", "outdated": "#8a5a00",
          "behind a paywall": "#1f5a8c", "no source found": "#5b2a86", "not checkable": "#5f5e58"}


def wrap(text, width):
    lines, line = [], ""
    for word in " ".join(text.split()).split(" "):
        while len(word) > width:
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:width - 1] + "-")
            word = word[width - 1:]
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    return lines + ([line] if line else [])


def host(source):
    """Where the source is from, for the narrow till receipt."""
    if rv.is_user_file(source):
        return "your file: " + key(source)
    url = source["url"]
    return re.sub(r"^https?://(?:www\.)?([^/?#]+).*$", r"\1", url.strip().lower(), flags=re.DOTALL)


def render_svg(ledger, result, _text=None):
    items = []
    y = 58

    def text(x, content, size=13, color=INK, anchor="start", weight="normal", spacing=None):
        items.append('<text x="%s" y="%s" font-size="%s" fill="%s" text-anchor="%s" font-weight="%s"%s>%s</text>' % (
            x, y, size, color, anchor, weight, ' letter-spacing="%s"' % spacing if spacing else "", escape(content, quote=False)))

    def rule():
        items.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-dasharray="3 4"/>' % (
            MARGIN, y, WIDTH - MARGIN, y, FAINT))

    middle, right = WIDTH // 2, WIDTH - MARGIN
    text(middle, "RECEIPTS", 26, anchor="middle", weight="bold", spacing=6)
    y += 22
    text(middle, "no source, no number", 12, FAINT, "middle")
    y += 18
    text(middle, "checked on %s" % ledger.get("checked_on", ""), 12, FAINT, "middle")
    y += 20
    rule()
    for claim in ledger["claims"]:
        color = COLORS.get(claim["status"], INK)
        lines = wrap(claim.get("label") or claim["claim"], 50)
        if len(lines) > 3:
            lines = lines[:3]
            lines[2] = lines[2][:47].rstrip(" ,.;:") + "..."
        y += 24
        text(MARGIN, "%02d" % claim["id"], 12, FAINT)
        for number, line in enumerate(lines):
            if number:
                y += 17
            text(MARGIN + 28, line)
        y += 18
        origins = (claim.get("sources") or []) + ([claim["blocked"]] if claim["status"] == rv.PAYWALL else [])
        origin = ", ".join(dict.fromkeys(host(s) for s in origins)) or "-"
        text(MARGIN + 28, origin if len(origin) < 34 else origin[:31] + "...", 11, FAINT)
        text(right, label(claim).upper(), 12, color, "end", "bold")
    y += 20
    rule()
    n = rv.counts(ledger)
    for status in rv.STATUSES:
        y += 20
        text(MARGIN, status, 13, COLORS[status])
        text(right, str(n[status]), 13, COLORS[status], "end", "bold")
    y += 12
    rule()
    y += 26
    text(MARGIN, "CLAIMS CHECKED", 15, weight="bold")
    text(right, str(len(ledger["claims"])), 15, anchor="end", weight="bold")
    y += 26
    if result.findings:
        text(middle, "CHECK NOT PASSED: %s" % open_findings(result).upper(), 13, COLORS["differs"], "middle", "bold")
        places = list(dict.fromkeys("%s: %s" % (f["where"], f["code"]) for f in result.findings))
        for line in places[:8] + (["and %d more" % (len(places) - 8)] if places[8:] else []):
            y += 15
            text(middle, line, 11, FAINT, "middle")
    else:
        for line in [part for piece in re.split(r"; | (?=\()", rv.summary_line(result)) for part in wrap(piece, 62)]:
            text(middle, line, 11, FAINT, "middle")
            y += 15
        y -= 15
    y += 24
    text(middle, "Sources can change; open the links before you publish.", 11, FAINT, "middle")
    height = y + 34
    teeth = "".join(" L%d %d" % (x, height - (0 if i % 2 else 10))
                    for i, x in enumerate(range(WIDTH, -1, -12)))
    head = rv.headline(ledger)
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
        'aria-label="%s" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, \'DejaVu Sans Mono\', monospace">'
        % (WIDTH, height, WIDTH, height, escape(head)),
        "<title>%s</title>" % escape(head),
        '<path d="M0 0 H%d V%d%s Z" fill="%s"/>' % (WIDTH, height - 10, teeth, PAPER),
    ] + items + ["</svg>"]) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="receipts_render.py",
        description="Print a verified receipts ledger as a Markdown report, in short form or as an SVG till receipt.",
        epilog="Exit codes: 0 = rendered, 1 = ledger has findings, 2 = error.",
    )
    parser.add_argument("ledger", help="the ledger file, usually receipts.json")
    parser.add_argument("--format", choices=("md", "short", "svg"), default="md", help="output format (default: md)")
    parser.add_argument("--text", help="the original text (default: \"text_file\" in the ledger)")
    parser.add_argument("--no-pages", action="store_true", help="do not compare quotes with saved pages")
    parser.add_argument("--allow-unverified", action="store_true",
                        help="render even if the ledger has findings; the output names every one of them")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    base = os.path.dirname(os.path.abspath(args.ledger))
    try:
        ledger = rv.load_ledger(args.ledger)
        text = rv.load_text(ledger, base, args.text)
        result = rv.verify(ledger, base, text, not args.no_pages)
    except rv.LedgerError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    if result.findings:
        for finding in result.findings:
            print("[%s] %s: %s" % (finding["code"], finding["where"], finding["message"]), file=sys.stderr)
        if not args.allow_unverified:
            print("Nothing rendered: %d findings. Fix the ledger first." % len(result.findings), file=sys.stderr)
            return 1
    try:
        render = {"md": render_md, "short": render_short, "svg": render_svg}[args.format]
        print(render(ledger, result, text), end="")
    except (KeyError, TypeError, AttributeError) as error:
        print("error: the ledger is too incomplete to render (%s)" % error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
