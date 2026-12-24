"""Decide which claim a date belongs to when one sentence holds several claims.

Used by receipts_verify.py. The year at the start of "In 2024, the network had 1,140 stations and
carried 9 million riders" counts for both claims. The year in "Austria has 9.2 million residents,
and Vienna passed the two million mark in 2023" counts for Vienna only.

It reads word patterns in English and German, not grammar. Where they do not settle it, the answer
is MISSING rather than silence if the two claims share a clause, and EITHER if they do not.

Standard library only, Python 3.9+, no network access, no file access.
"""

import re

import receipts_numbers

MISSING = "missing"  # the date counts for this claim too, so the claim must carry it
EITHER = "either"    # it stands in another clause; the claim may carry it or not
FOREIGN = "foreign"  # it dates a past event, this claim describes the present: it must not carry it

TIME_WORDS = set((
    "in at on by of the end beginning start middle mid early late as since until till from to between and but during "
    "back already fiscal financial calendar year years quarter half month summer autumn winter spring first second "
    "third fourth throughout for "
    "im am ab bis seit von zum zur per ende anfang mitte zwischen und aber bereits schon jahr jahre jahres stand "
    "gesch\u00e4ftsjahr sommer herbst winter fr\u00fchling fr\u00fchjahr quartal halbjahr ersten zweiten dritten vierten "
    "w\u00e4hrend des der dem den").split())
DETERMINERS = set((
    "the a an this that these those its their his her our my your every each no most all many "
    "der die das ein eine dieser diese dieses jeder jede jedes sein seine ihr ihre unser unsere kein keine viele alle"
).split())
PRONOUNS = set("it they he she we i you es sie er wir ich ihr".split())

PRESENT = (r"is|are|has|have|does|do|can|may|must|kann|k\u00f6nnen|darf|muss|lives?|remains?|stands|exceeds|contains|includes|belongs|employs|weighs|owns|"
           r"sells|produces|costs(?=\s+(?:about|around|\D?\d))|"
           r"ist|sind|hat|haben|lebt|leben|z\u00e4hlt|betr\u00e4gt|liegt|liegen|kostet|umfasst|gilt|steht|stehen|"
           r"besitzt|misst|wiegt|nutzt|braucht|produziert|gibt|bleibt|geh\u00f6rt|geh\u00f6ren|stammt|reicht|kommt|"
           r"w\u00e4chst|enth\u00e4lt")
FUTURE = r"will|shall|wird|werden"
PAST = (r"was|were|had|did|rose|fell|grew|became|won|lost|sold|built|made|came|went|took|held|stood|ran|hit|led|saw|"
        r"began|got|gave|left|met|paid|spent|kept|sent|bought|brought|born|written|driven|taken|given|shown|"
        r"war|waren|hatten?|wurden?|stiegen?|stieg|sank(?:en)?|fiel(?:en)?|wuchs(?:en)?|lag(?:en)?|kam(?:en)?|gab(?:en)?|"
        r"ging(?:en)?|stand(?:en)?|verlor(?:en)?|gewann(?:en)?|betrug(?:en)?|bekam(?:en)?|(?:\u00fcber|unter)schritt(?:en)?|"
        r"begann(?:en)?|nahm(?:en)?|hielt(?:en)?|fand(?:en)?|traf(?:en)?|trug(?:en)?|blieb(?:en)?|erhielt(?:en)?|"
        r"schrieb(?:en)?|entstand(?:en)?|bestieg(?:en)?|bestand(?:en)?")
ENDINGS = r"[a-z]{2,}ed|[a-z\u00e4\u00f6\u00fc\u00df]{2,}te|[a-z\u00e4\u00f6\u00fc\u00df]+[b-df-hj-np-tv-ze]ten"
NOT_VERBS = set((
    "need indeed speed hundred exceed succeed proceed feed seed united "
    "alte gute heute bitte bekannte gesamte letzte zweite dritte vierte f\u00fcnfte sechste siebte achte neunte zehnte "
    "k\u00f6nnte sollte m\u00fcsste m\u00f6chte weite breite rote note site route minute private climate estimate rate state date "
    "alten halten gelten letzten rechten gesamten bekannten zweiten dritten vierten f\u00fcnften zehnten achten unten "
    "hinten warten m\u00f6chten k\u00f6nnten sollten often").split())
VERB = re.compile(r"(?<![\w-])(?:(?P<future>" + FUTURE + r")|(?P<present>" + PRESENT + r")|(?P<past>" + PAST
                  + r")|(?P<ending>" + ENDINGS + r"))(?![\w-])")
# "The bridge spans 1,280 metres", "Die Firma beschaeftigt 300 Leute": any verb form right before a number
BEFORE_NUMBER = re.compile(
    r"^\W*(?:(?:the|a|an|this|our|its|their|der|die|das|unser|unsere|ein|eine|dieser|diese|dieses)\s+[\w-]+|[A-Z\u00c4\u00d6\u00dc][\w-]+)"
    r"(?:\s+[\w-]+)*?\s+(?!(?:seit|mit|fast|nicht|jetzt|erst|insgesamt|selbst|dort|weit|was|as|across|versus|plus|"
    r"cost|hit|cut|shut|put|set|spent|lost|built|kept|sent|bought|left|met|brought|caught|felt|meant|dealt)\b)"
    r"(?P<verb>[a-z\u00e4\u00f6\u00fc\u00df]{2,}[st])\s+(?:(?:about|around|nearly|almost|over|roughly|some|more than|less than|up to|only|just|"
    r"rund|etwa|fast|\u00fcber|knapp|mehr als|weniger als|bis zu|nur)\s+)?[\u20ac$\u00a3]?\d", re.I)
GERMAN_PERFECT = re.compile(
    r"^(?:hat|haben|ist|sind)$|(?:\w*ge\w+|be\w+|ver\w+|er\w+|ent\w+|zer\w+|\u00fcber\w+|\w+ier)(?:t|en)$")

MARK = re.compile(r"(?<!\d)[,:]|[,:](?!\d)|[;()]|\s[\u2013\u2014-]\s|\u2014")
CONJUNCTION = re.compile(r"\b(?:and|or|but|yet|while|whereas|und|oder|aber|doch|sondern)\b", re.I)
COMPARISON = re.compile(r"\b(?:(?:up|down) from|compared (?:with|to)|versus|vs|against|gegen\u00fcber|verglichen mit|"
                        r"im vergleich zu|(?:after|nach)(?=\s+\d))\b", re.I)
ANCHOR = re.compile(r"\b(?:since|seit|until|till|bis|from|back to|aus dem jahre?)\s(?:the\s|zum\s|dem\s|ende\s|anfang\s)?$", re.I)
EVENT = re.compile(r"(?:first|erstmals|zuerst|which|who|whose|where)\b", re.I)


def tense(text):
    """Tense of the first verb in a passage: "present", "past", "future" or None."""
    before_number = BEFORE_NUMBER.match(text)
    for match in VERB.finditer(text):
        if before_number and before_number.start("verb") < match.start():
            break
        word = match.group(0)
        if match.group("ending") and (word in NOT_VERBS or re.search(r"[s\u00df]te$", word)
                                      or re.search(r"\b(?:an?|the|de[rnms]|die|das|eine?)\s$", text[:match.start()], re.I)):
            continue
        if match.group("present"):
            last = re.findall(r"[^\W\d_]+", text)[-1]
            if word in ("hat", "haben", "ist", "sind") and last != word and last.islower() and GERMAN_PERFECT.search(last):
                return "past"  # "hat 9 Millionen Menschen befoerdert"
            return "present"
        return "future" if match.group("future") else "past"
    return "present" if before_number else None


def _words(text):
    return re.findall(r"[^\W\d_]+", text)


def _only_time(text):
    """True for "In", "At the end of", "Seit Anfang": words that can lead to a date and nothing else."""
    return all(word.lower() in TIME_WORDS for word in _words(receipts_numbers.find_dates(text)[1]))


def _is_date(text):
    dates, rest = receipts_numbers.find_dates(text)
    return bool(dates) and not re.search(r"\d", rest) and _only_time(rest)


def _starts_clause(after, pronouns):
    """Does the text after "and" bring its own subject and verb, or its own date in front?"""
    words = _words(after)
    if not words and not receipts_numbers.find_dates(after)[0]:
        return False
    head = re.match(r"\W*(?:[^\W\d_]+\W+){0,5}?(?=\d)", after)
    if head and _only_time(head.group(0)) and receipts_numbers.find_dates(after[head.end():head.end() + 20])[0]:
        return True
    if not words or not re.match(r"\W*[^\W\d_]", after):
        return False
    first = words[0]
    subject = first[0].isupper() or first.lower() in DETERMINERS or (pronouns and first.lower() in PRONOUNS)
    return subject and tense(after[after.index(first) + len(first):]) is not None


def breaks(sentence, pronouns=True):
    """Positions where a clause with a content of its own begins."""
    marks = [(m.start(), m.end(), m.group(0).strip()) for m in MARK.finditer(sentence)]
    joints = [m for m in CONJUNCTION.finditer(sentence)]
    stops = sorted([m[0] for m in marks] + [m.start() for m in joints] + [len(sentence)])
    found = {m.start() for m in COMPARISON.finditer(sentence)}

    def upto_next(position):
        return sentence[position:next(stop for stop in stops if stop >= position)]

    for match in joints:
        between_dates = _is_date(upto_next(match.end())) and re.search(r"\d\s*$", sentence[:match.start()])
        if not between_dates and (match.group(0).lower() in ("while", "whereas")
                                  or _starts_clause(upto_next(match.end()), pronouns)):
            found.add(match.start())

    # a date alone between two marks, as in ", in 2024," or "(2024)", is no clause
    edges = [(0, 0, "")] + marks + [(len(sentence), len(sentence), "")]
    glued = set()
    for left, right in zip(edges, edges[1:]):
        inner = sentence[left[1]:right[0]]
        if not _is_date(inner):
            continue
        if right[2] != ";":
            glued.add(right[0])
        opens = CONJUNCTION.match(inner.strip()) or right[2] == ":" or left[2] in (";", ":")
        if left[2] != ";" and (not opens or right[0] == len(sentence)):
            glued.add(left[0])
    for start, end, mark in marks:
        if start in glued:
            continue
        rest = sentence[end:].lstrip()
        if mark == "," and CONJUNCTION.match(rest):
            continue  # the word after the comma decides
        if mark == "," and not (tense(upto_next(end)) or EVENT.match(rest)):
            continue  # a list: "1,140 stations, 300 trains and 9 million riders in 2024"
        found.add(start)
    return sorted(found)


def role(sentence, claim, date, owner):
    """Does a date that stands in another claim count for this claim too?

    claim, date and owner are (start, end) in the sentence. owner is the claim that holds the date.
    """
    own = sentence[claim[0]:claim[1]]
    after_date = date[1] <= claim[0]
    opening = after_date and _only_time(sentence[sentence.rfind(";", 0, date[0]) + 1:date[0]])
    if tense(own) == "present":
        other = tense(sentence[owner[0]:owner[1]])
        if other == "past":
            return EITHER if opening else FOREIGN
        if other == "future" or (other is None and not opening and not receipts_numbers.find_numbers(
                sentence[owner[0]:owner[1]], words=False)[0]):
            return EITHER  # no known verb, and not of the kind "Austria 9.2 million in 2024" either
    if opening:
        return MISSING
    if ANCHOR.search(sentence[:date[0]]):
        return EITHER  # "and belongs to the city since 2019": a starting point of the other claim
    first, last = (date[1], claim[0]) if after_date else (claim[1], date[0])
    if any(first <= position <= last for position in breaks(sentence, pronouns=not after_date)):
        return EITHER
    return MISSING
