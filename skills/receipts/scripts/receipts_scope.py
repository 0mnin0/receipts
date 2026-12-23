"""Compare the scope of a sentence with the scope of the quoted line that shows its number.

Used by receipts_verify.py. Catches three mix-ups that a check of the digits alone lets
through: another region, a forecast sold as a result, and an upper limit sold as a value.
It knows a fixed list of words, so silence does not prove that the scope matches.

Standard library only, Python 3.9+, no network access, no file access.
"""

import re

import receipts_numbers

I = re.IGNORECASE

COUNTRIES = (
    "Albania Algeria Argentina Australia Austria Bangladesh Belarus Belgium Bolivia Bosnia Brazil Bulgaria "
    "Cambodia Canada Chile China Colombia Croatia Cuba Cyprus Czechia Denmark Ecuador Egypt Estonia Ethiopia "
    "Finland France Germany Ghana Greece Hungary Iceland India Indonesia Iran Iraq Ireland Israel Italy Japan "
    "Kazakhstan Kenya Kosovo Kuwait Latvia Lebanon Liechtenstein Lithuania Luxembourg Malaysia Malta Mexico "
    "Moldova Monaco Montenegro Morocco Nepal Netherlands Nigeria Norway Pakistan Peru Philippines Poland "
    "Portugal Qatar Romania Russia Serbia Singapore Slovakia Slovenia Spain Sweden Switzerland Syria Taiwan "
    "Tanzania Thailand Tunisia Uganda Ukraine Uruguay Venezuela Vietnam").split()

REGIONS = [
    ("the euro area", re.compile(r"\beuro[\s-]?(?:area|zone)\b|\beuroraum\w*", I)),
    ("the EU", re.compile(r"\bEU(?:-?2[78])?\b|\beuropean union\b|\beurop\u00e4ische\w* union\b")),
    ("the EU", re.compile(r"\beuropean union\b", I)),
    ("Europe", re.compile(r"\beurope\b|\beuropeans\b|\beuropean\b(?!\s(?:union|commission|parliament|council|"
                          r"central|court|economic))|\beuropa\b", I)),
    ("the world", re.compile(r"\bworldwide\b|\bglobal(?:ly)?\b|\bthe world\b|\bweltweit\b", I)),
    ("the OECD", re.compile(r"\bOECD\b")),
    ("the G7", re.compile(r"\bG7\b")),
    ("the US", re.compile(r"\bU\.S\.|\bUSA?\b|\bUnited States\b|\bAmericans?\b")),
    ("the UK", re.compile(r"\bU\.K\.|\bUK\b|\bUnited Kingdom\b|\bBritain\b|\bBritish\b")),
    ("Germany", re.compile(r"\bGermans?\b|\bDeutschland\b|\bdeutsche\w*\b")),
    ("Austria", re.compile(r"\bAustrians?\b|\b\u00d6sterreich\w*\b")),
    ("Switzerland", re.compile(r"\bSwiss\b|\bSchweiz\w*\b")),
] + [(name, re.compile(r"\b%s\b" % name)) for name in COUNTRIES]

FORECAST = re.compile(
    r"\bexpected\b|\bforecasts?\b|\bprojected\b|\bprojections?\b|\bpredict(?:s|ed|ions?)\b|\baims?\sto\b|"
    r"\btargets?\sof\b|\bplans?\sto\b|\bplanned\b|\bgoal\sof\b|\bprognos\w+|\berwartet\w*", I)
OPEN_FUTURE = re.compile(FORECAST.pattern + r"|\bwill\b|\bcould\b|\bmay\b|\bmight\b|\bgoal\b|\btarget\b|\bplan\b|"
                         r"\bwird\b|\bk\u00f6nnte\w*|\bziel\b|\bsoll(?:en)?\b", I)
LIMIT = re.compile(r"\b(?:up\sto|as\smuch\sas|at\smost|a\smaximum\sof|no\smore\sthan|bis\szu|h\u00f6chstens)\s*(?:EUR\s*|"
                   r"[\u20ac$\u00a3]\s*)?$", I)
LIMIT_WORD = re.compile(r"\bup\sto\b|\bas\smuch\sas\b|\bat\smost\b|\bmaximum\b|\bno\smore\sthan\b|\bbis\szu\b|"
                        r"\bh\u00f6chstens\b|\bmaximal\b", I)


def regions(text):
    return {name for name, pattern in REGIONS if pattern.search(text)}


def mismatches(sentence, quotes):
    """Return plain-language findings for a sentence and the quoted lines behind it."""
    found = []
    here = regions(sentence)
    numbers, _ = receipts_numbers.find_numbers(sentence, words=False)
    for number in numbers:
        lines = []
        for quote in quotes:
            for seen in receipts_numbers.find_numbers(quote)[0]:
                if receipts_numbers.same_number(number, seen):
                    lines.append((quote, seen))
                    break
        if not lines:
            continue
        there = [regions(quote) for quote, _ in lines]
        if here and all(there) and not any(here & names for names in there):
            found.append('the sentence is about %s, but the quoted line with "%s" is about %s' % (
                " and ".join(sorted(here)), number.raw, " and ".join(sorted(set().union(*there)))))
        if all(FORECAST.search(quote) for quote, _ in lines) and not OPEN_FUTURE.search(sentence):
            found.append('the quoted line with "%s" is a forecast, plan or target, but the sentence states a result'
                         % number.raw)
        if all(LIMIT.search(quote[:seen.start]) for quote, seen in lines) and not LIMIT_WORD.search(sentence):
            found.append('the quoted line gives "%s" as an upper limit, but the sentence does not' % number.raw)
    return found
