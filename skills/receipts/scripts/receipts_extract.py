#!/usr/bin/env python3
"""Find candidate claims in a text: numbers, dates, rankings, quotes, studies.

The patterns follow references/claim-types.md and cover English and German.
The script aims to miss nothing, so it also lists harmless hits. Whoever runs
the check decides which candidates are real claims.

Code blocks, URLs, HTML comments and list numbering are skipped.

Read-only: this script never writes or changes any file.
Standard library only, Python 3.9+, no network access.

Exit codes: 0 = no candidates, 1 = candidates found, 2 = error.
"""

import argparse
import json
import re
import sys

I = re.IGNORECASE

# --- building blocks -------------------------------------------------------

NUM = (
    r"(?:\d{1,3}(?:[ \u00a0\u202f\u2009'\u2019]\d{3})+(?:[.,]\d+)?(?!\d)"
    r"|\d+(?:[.,]\d+)*)"
)
WORD_NUM = (
    r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
    r"forty|fifty|sixty|seventy|eighty|ninety|hundred|"
    r"zwei|drei|vier|f\u00fcnf|sechs|sieben|acht|neun|zehn|zwanzig|drei\u00dfig|vierzig|"
    r"f\u00fcnfzig|sechzig|siebzig|achtzig|neunzig|hundert)"
)
ONE_NUM = r"(?:one|ein|eine|einer|jeder|" + WORD_NUM + r")"
SCALE = (
    r"(?:thousand|million|billion|trillion|mn|bn|tn|"
    r"tausend|tsd\.?|millionen|mio\.?|milliarden?|mrd\.?|billionen)"
)
ORDINAL_DE = r"(?:zweite|dritte|vierte|f\u00fcnfte|sechste|siebte|achte|neunte|zehnte|zwanzigste|hundertste)[nrsm]?"
CURRENCY_SIGN = r"[\u20ac$\u00a3\u00a5]"
CURRENCY_WORD = (
    r"(?:euros?|dollars?|pounds?|francs?|cents?|yen|EUR|USD|GBP|CHF|JPY|SEK|NOK|DKK|PLN|"
    r"franken|" + CURRENCY_SIGN + r")"
)
MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan\.?|feb\.?|mar\.?|apr\.?|jun\.?|jul\.?|aug\.?|sept?\.?|oct\.?|nov\.?|dec\.?|"
    r"januar|j\u00e4nner|februar|m\u00e4rz|mai|juni|juli|oktober|dezember)"
)
YEAR = r"(?:1[5-9]\d\d|20\d\d)"
L = r"(?<![\w.,#])"  # left edge of a number: not inside a word or a longer number
R = r"(?![\w])"

GROWTH_WORDS = (
    r"(?:grew|grow[ns]?|growing|growth|rose|ris(?:e|es|en|ing)|increas(?:e|ed|es|ing)|jump(?:ed|s)?|"
    r"climb(?:ed|s)?|surg(?:e|ed|es)|gain(?:ed|s)?|(?<!made )(?<!make )(?<!makes )(?<!making )up|higher|more than doubled|"
    r"fell|fall(?:s|en|ing)?|drop(?:ped|s)?|declin(?:e|ed|es|ing)|decreas(?:e|ed|es)|shr[aiu]nk|"
    r"down|lower|cut|reduc(?:e|ed|es|tion)|"
    r"wuchs(?:en)?|gewachsen|wachstum|stieg(?:en)?|gestiegen|anstieg|plus|zugenommen|"
    r"sank(?:en)?|gesunken|fiel(?:en)?|gefallen|r\u00fcckgang|minus|abgenommen)"
)

# --- numeric patterns: the first one that claims a span wins ----------------

NUMERIC = [
    ("money", re.compile(
        CURRENCY_SIGN + r"\s?" + NUM + r"(?:\s?(?:" + SCALE + r"|[kKmMbB]))?" + R, I)),
    ("money", re.compile(
        L + r"(?:EUR|USD|GBP|CHF|JPY|SEK|NOK|DKK|PLN)\s?" + NUM + r"(?:\s?" + SCALE + r")?" + R)),
    ("money", re.compile(
        L + r"(?:" + NUM + r"|" + WORD_NUM + r")(?:[\s\u00a0-]?" + SCALE + r")?[\s\u00a0-]?"
        + CURRENCY_WORD + r"(?!\w)", I)),
    ("percent", re.compile(
        L + r"[-+\u2212]?(?:" + NUM + r"|" + WORD_NUM + r")[\s\u00a0\u202f-]?"
        r"(?:%|per\s?cent(?:age[\s-]points?)?|percentage[\s-]points?|pp\b|basis points?|"
        r"prozent(?:punkte?)?)", I)),
    ("growth", re.compile(
        r"\b(?:doubled|tripled|quadrupled|halved|(?:two|three|four|five|ten)fold|"
        r"verdoppelt|verdreifacht|vervierfacht|halbiert)\b", I)),
    ("growth", re.compile(
        L + r"(?:" + NUM + r"(?:x|-?fold|-?fach)" + R + r"|(?:" + NUM + r"|" + WORD_NUM +
        r")\s(?:times|mal)\s(?:more|as|higher|faster|larger|bigger|the|so|mehr|h\u00f6her)\b)", I)),
    ("date", re.compile(L + r"\d{4}-\d{2}-\d{2}" + R)),
    ("date", re.compile(L + r"\d{1,2}\.\s?\d{1,2}\.\s?(?:19|20)\d\d" + R)),
    ("date", re.compile(L + r"\d{1,2}/\d{1,2}/(?:19|20)\d\d" + R)),
    ("date", re.compile(
        L + r"\d{1,2}(?:st|nd|rd|th|\.)?\s(?:of\s)?" + MONTH + r"(?:,?\s" + YEAR + r")?" + R, I)),
    ("date", re.compile(
        r"\b" + MONTH + r"\s\d{1,2}(?:st|nd|rd|th)?(?:,?\s" + YEAR + r")?" + R, I)),
    ("date", re.compile(r"\b" + MONTH + r"\s" + YEAR + R, I)),
    ("date", re.compile(r"\b(?:Q[1-4]|H[12])[\s/]?(?:" + YEAR + r")?" + R)),
    ("date", re.compile(
        L + r"(?:" + NUM + r"|" + ONE_NUM + r"|a|a few)\s(?:days?|weeks?|months?|years?|decades?)\sago\b", I)),
    ("date", re.compile(r"\bvor\s(?:" + NUM + r"|" + ONE_NUM + r"|einem)\s"
                        r"(?:tag(?:en)?|wochen?|monat(?:en)?|jahr(?:en)?)\b", I)),
    ("date", re.compile(
        r"\b(?:(?:in|over|during|within)\s)?the\s(?:last|past)\s(?:(?:" + NUM + r"|" + WORD_NUM +
        r"|few)\s)?(?:days?|weeks?|months?|quarters?|years?|decades?|century)\b", I)),
    ("date", re.compile(
        r"\b(?:last|this|next)\s(?:week|month|quarter|year|decade|century|spring|summer|autumn|fall|winter)\b", I)),
    ("date", re.compile(
        r"\b(?:letzte[nrs]?|vergangene[nrs]?|diese[nrs]?|n\u00e4chste[nrs]?)\s"
        r"(?:woche|monat|quartal|jahr|jahrzehnt|sommer|winter)(?:s|es)?\b", I)),
    ("date", re.compile(r"\byesterday\b", I)),
    ("date", re.compile(L + YEAR + r"(?:[/\u2013-]\d{2,4})?s?" + R)),
    ("number", re.compile(
        L + ONE_NUM + r"\s(?:in|out of|of every|von)\s(?:" + ONE_NUM + r"|" + NUM + r")\b", I)),
    ("number", re.compile(
        L + NUM + r"\s(?:in|out of|von)\s" + NUM + R, I)),
    ("number", re.compile(
        r"\b(?:a\s|one\s|two\s|three\s|ein\s|zwei\s)?(?:half|third|thirds|quarters?|fifths?|tenths?|"
        r"drittel|viertel|f\u00fcnftel|h\u00e4lfte)\s(?:of|der|des|aller)\b", I)),
    ("number", re.compile(  # "every second company", "jedes zweite Unternehmen"; not "every second counts"
        r"\bevery\s(?:second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|twentieth|hundredth|"
        r"\d+(?:nd|rd|th)|(?<!unlike every )other)\b(?!\s(?:counts|of)\b)(?=\s\w)|"
        r"\bjede(?:[nrsm]|[*:_/]r)?\s(?:" + ORDINAL_DE + r"\b|\d+\.(?=\s\w))", I)),
    ("number", re.compile(
        r"\b(?:(?:one|" + NUM + r")\s(?:in|out\sof)\severy|(?:eine[smnr]|jede[nsm])\s(?:von|aus|unter))\s"
        r"(?:" + ONE_NUM + r"|" + NUM + r")\b", I)),
    ("number", re.compile(r"\b(?:hundreds|thousands|millions|billions|dozens|tausende|millionen)\s(?:of|von)\b", I)),
    ("number", re.compile(r"\b(?:the\s)?(?:vast\s)?majority\sof\b|\bmehrheit\sder\b", I)),
    ("number", re.compile(L + r"[-+\u2212]?" + NUM + r"(?:[\s\u00a0-]?" + SCALE + r")?(?:\+|\b)", I)),
    ("number", re.compile(r"\b(?:a\s|one\s|" + WORD_NUM + r"\s)(?:thousand|million|billion|trillion)\b", I)),
]

# --- word patterns: may overlap with the numeric ones -----------------------

SUPERLATIVE = (
    r"(?:largest|biggest|smallest|highest|lowest|fastest|slowest|oldest|newest|youngest|longest|"
    r"shortest|tallest|richest|poorest|strongest|weakest|cheapest|greatest|busiest|deadliest|"
    r"hottest|coldest|warmest|wettest|driest|safest|earliest|latest)"
)
SUPERLATIVE_DE = (
    r"(?:gr\u00f6\u00dfte|kleinste|h\u00f6chste|niedrigste|schnellste|langsamste|\u00e4lteste|"
    r"j\u00fcngste|l\u00e4ngste|k\u00fcrzeste|reichste|\u00e4rmste|st\u00e4rkste|schw\u00e4chste|"
    r"g\u00fcnstigste|teuerste|hei\u00dfeste|k\u00e4lteste|w\u00e4rmste|beliebteste|meiste)[nrms]?"
)

WORDS = [
    ("ranking", re.compile(r"\b" + SUPERLATIVE + r"\b(?!\s+(?:version|draft)\b)", I)),
    ("ranking", re.compile(r"\b" + SUPERLATIVE_DE + r"\b", I)),
    ("ranking", re.compile(
        r"(?:\b(?:the|its|our|their|his|her|world's|europe's|country's)|['\u2019]s)\s"
        r"(?:very\s|world's\s|europe's\s)?first\b(?!\s+(?:step|time|draft|half|quarter|place|thing|line)\b)", I)),
    ("ranking", re.compile(r"\bfirst\s(?:ever|in\sthe\sworld|in\seurope|of\sits\skind|country|company|to)\b", I)),
    ("ranking", re.compile(
        r"\b(?:the|our|its|their|his|her|my|your)\s(?:only|sole)\b|['\u2019]s\s(?:only|sole)\b|"
        r"\bonly\s(?:one|country|company|provider|we)\b", I)),
    ("ranking", re.compile(r"\b(?:de[rnms]|die|das)\serste[nrs]?\b|\bweltweit\serste[nrs]?\b", I)),
    ("ranking", re.compile(r"\b(?:(?:de[rnms]|die|das|als)\s)?einzige[nrsm]?\b|\bnur\swir\b", I)),
    ("ranking", re.compile(  # nobody else: a ranking without a superlative
        r"\b(?:nobody|no\s?one|none|nothing|nowhere)\selse\b|\bno\sother\s\w+|\bunlike\s(?:every|any|all)\sother\b|"
        r"\b(?:niemand|keiner|nirgends|nirgendwo|nichts)\s(?:sonst|ander(?:s|e[nrsm]?))\b|"
        r"\bsonst\s(?:niemand|keine?[nrsm]?|nirgends|nirgendwo)\b|\bkeine?[nrsm]?\sandere[nrsm]?\b|"
        r"\bau\u00dfer\suns\b", I)),
    ("ranking", re.compile(r"(?:#\s?1\b|\bno\.\s?1\b|\bnumber\sone\b|\bnummer\s(?:eins|1)\b|\btop\s\d+\b)", I)),
    ("ranking", re.compile(
        r"\b(?:the|world's|europe's)\s(?:most|least)\s\w+|\b(?:world|market)[\s-](?:leading|leader)\b|"
        r"\bleading\s(?:provider|company|brand|cause)\b|\bbest-selling\b|\bfastest-growing\b|"
        r"\bmarktf\u00fchrer\w*|\b(?:all-time|record)[\s-](?:high|low|year|number|sales|level)\b", I)),
    ("attribution", re.compile(
        r"\b(?:according\sto|laut|zufolge|nach\sangaben)\b", I)),
    ("attribution", re.compile(
        r"\b(?:said|told|announced|stated|claimed|warned|confirmed\sthat|says\sthat|"
        r"sagte|erkl\u00e4rte|teilte\smit|k\u00fcndigte\san)\b", I)),
    ("study", re.compile(
        r"\b(?:stud(?:y|ies)|surveys?|polls?|reports?|white\s?papers?|meta-analys[ie]s|census|"
        r"research(?:ers)?\s(?:show|shows|showed|found|finds|suggest|suggests|says|by|from)|"
        r"researchers|scientists|data\s(?:show|shows|from)|statistics|experts\s(?:say|agree)|"
        r"studien?|umfragen?|erhebung(?:en)?|forscher(?:innen)?|statistik(?:en)?)\b", I)),
]

QUOTED = re.compile(
    r"\u201c([^\u201c\u201d\n]{3,400})\u201d"      # "English" curly
    r"|\u201e([^\u201c\u201d\n]{3,400})[\u201c\u201d]"  # German low-high
    r"|\u00ab([^\u00ab\u00bb\n]{3,400})\u00bb"      # guillemets
    r"|\u00bb([^\u00ab\u00bb\n]{3,400})\u00ab"
    r"|(?<!\w)\"([^\"\n]{3,400})\"(?!\w)"
)

# --- parts of a text that hold no claims ------------------------------------

MASKS = [
    re.compile(r"\A---\n.*?\n---\n", re.DOTALL),
    re.compile(r"^(```+|~~~+).*?^\1[^\n]*$", re.DOTALL | re.MULTILINE),
    re.compile(r"<!--.*?-->", re.DOTALL),
    re.compile(r"`[^`\n]+`"),
    re.compile(r"(?<=\])\([^)\s]+(?:\s\"[^\"]*\")?\)"),
    re.compile(r"\b(?:https?://|www\.)[^\s<>)\]]+", I),
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
    re.compile(r"^[ \t]*(?:>[ \t]*)*(?:#{1,6}[ \t]+)?\d{1,3}[.)](?=[ \t])", re.MULTILINE),
]

SENTENCE_END = re.compile(r"(?<=[.!?])[\"'\u201d\u2019)]*\s+(?=[\"'\u201c\u201e(]?[A-Z\u00c4\u00d6\u00dc0-9#@])|\n\s*\n|\n(?=\s*(?:[-*+>#|]|\d+[.)]\s))")
ABBREVIATION = re.compile(r"(?:\b(?:e\.g|i\.e|approx|no|vs|mr|mrs|ms|dr|prof|st|mio|mrd|tsd|ca|bzw|z\.\s?b|nr)|\b\d{1,2})\.$", I)


def mask(text):
    """Blank out code, links and comments, keeping every offset the same."""
    for pattern in MASKS:
        text = pattern.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    return text


def sentences(text):
    """Yield (start, end) of rough sentences. Good enough to show context."""
    start = 0
    for match in SENTENCE_END.finditer(text):
        if "\n" not in match.group(0) and ABBREVIATION.search(text[max(0, match.start() - 12):match.start()]):
            continue
        if text[start:match.start()].strip():
            yield start, match.start()
        start = match.end()
    if text[start:].strip():
        yield start, len(text)


def hidden_comments(text):
    """Number of HTML comments. They are not checked, but they leak when raw text is pasted."""
    return len(MASKS[2].findall(text))


def _overlaps(span, spans):
    return any(span[0] < other[1] and other[0] < span[1] for other in spans)


def extract(text):
    """Return a list of candidates, sorted by position."""
    masked = mask(text)
    hits = []
    taken = []
    for kind, pattern in NUMERIC:
        for match in pattern.finditer(masked):
            raw = match.group(0)
            start = match.start() + (len(raw) - len(raw.lstrip()))
            end = start + len(raw.strip())
            if start == end or _overlaps((start, end), taken):
                continue
            taken.append((start, end))
            if kind == "percent":
                before = masked[max(0, start - 45):start]
                after = masked[end:end + 25]
                clause = re.split(r"[.;:!?\n]", before)[-1]
                if re.search(r"\b" + GROWTH_WORDS + r"\b", clause, I) or re.match(
                        r"[\s,]*(?:year[\s-]on[\s-]year|increase|decrease|growth|rise|drop|decline|"
                        r"more|less|fewer|higher|lower|wachstum|mehr|weniger|gestiegen|gesunken)\b", after, I):
                    kind_here = "growth"
                else:
                    kind_here = "percent"
            else:
                kind_here = kind
            hits.append((start, end, kind_here))
    for kind, pattern in WORDS:
        spans = [(h[0], h[1]) for h in hits if h[2] == kind]
        for match in pattern.finditer(masked):
            raw = match.group(0)
            start = match.start() + (len(raw) - len(raw.lstrip()))
            span = (start, start + len(raw.strip()))
            if not _overlaps(span, spans):
                spans.append(span)
                hits.append((span[0], span[1], kind))
    for match in QUOTED.finditer(masked):
        inner = next(group for group in match.groups() if group is not None)
        if len(inner.split()) >= 2:
            hits.append((match.start(), match.end(), "quote"))

    bounds = list(sentences(text))
    line_starts = [0] + [m.end() for m in re.finditer("\n", text)]
    results = []
    line = 0
    for start, end, kind in sorted(hits):
        while line + 1 < len(line_starts) and line_starts[line + 1] <= start:
            line += 1
        sentence = next((text[a:b] for a, b in bounds if a <= start < b), text[start:end])
        results.append({
            "line": line + 1,
            "column": start - line_starts[line] + 1,
            "start": start,
            "end": end,
            "type": kind,
            "snippet": text[start:end],
            "sentence": " ".join(sentence.split()),
        })
    return results


def read_input(path):
    """Read a UTF-8 file, or stdin when path is '-'. Raises OSError or UnicodeDecodeError."""
    if path == "-":
        data = sys.stdin.buffer.read()
    else:
        with open(path, "rb") as handle:
            data = handle.read()
    return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="receipts_extract.py",
        description="List candidate claims in a text (numbers, dates, rankings, quotes, studies).",
        epilog="Exit codes: 0 = no candidates, 1 = candidates found, 2 = error.",
    )
    parser.add_argument("file", help="text or Markdown file, or - to read from standard input")
    parser.add_argument("--json", action="store_true", help="print JSON, including the full sentence")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        text = read_input(args.file)
    except OSError as error:
        print("error: cannot read %s: %s" % (args.file, error.strerror or error), file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("error: %s is not UTF-8 text" % args.file, file=sys.stderr)
        return 2
    found = extract(text)
    comments = hidden_comments(text)
    if args.json:
        print(json.dumps({"file": args.file, "count": len(found), "hidden_comments": comments,
                          "candidates": found}, indent=2, ensure_ascii=False))
        return 1 if found else 0
    if comments:
        print("note: %d HTML comment(s) not checked. Remove them before you paste the raw text anywhere.\n" % comments)
    if not found:
        print("No candidate claims found. Read the text once more for claims without a number or keyword.")
    else:
        for item in found:
            print("%d:%d\t%s\t%s" % (item["line"], item["column"], item["type"],
                                     " ".join(item["snippet"].split())))
        print("\n%d candidates in %d sentences." % (len(found), len({i["sentence"] for i in found})))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
