"""Read and compare the numbers and dates in a sentence.

Used by receipts_verify.py. Understands 1,234.5 / 1.234,5 / 1 234,5, scale
words (million, bn, Mrd.), percent versus percentage points, and dates in the
common English, German and ISO spellings.

Standard library only, Python 3.9+, no network access, no file access.
"""

import ast
import re
from decimal import Decimal, InvalidOperation

I = re.IGNORECASE

SCALES = {
    "thousand": 3, "tausend": 3, "tsd": 3, "k": 3,
    "million": 6, "millions": 6, "millionen": 6, "mio": 6, "mn": 6, "m": 6,
    "billion": 9, "billions": 9, "bn": 9, "b": 9, "milliarde": 9, "milliarden": 9, "mrd": 9,
    "trillion": 12, "tn": 12, "billionen": 12,
}
WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    "zwei": 2, "drei": 3, "vier": 4, "f\u00fcnf": 5, "sechs": 6, "sieben": 7, "acht": 8,
    "neun": 9, "zehn": 10, "elf": 11, "zw\u00f6lf": 12, "zwanzig": 20, "drei\u00dfig": 30,
}
MONTHS = {}
for _number, _names in enumerate((
        "january jan januar j\u00e4nner", "february feb februar", "march mar m\u00e4rz", "april apr",
        "may mai", "june jun juni", "july jul juli", "august aug", "september sep sept",
        "october oct oktober okt", "november nov", "december dec dezember dez"), start=1):
    for _name in _names.split():
        MONTHS[_name] = _number
MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b\.?"
YEAR = r"((?:1[5-9]|20)\d\d)"

DATE_PATTERNS = [
    (re.compile(r"(?<![\d.])(\d{4})-(\d{2})-(\d{2})(?!\d)"), "ymd"),
    (re.compile(r"(?<![\d.])(\d{1,2})\.\s?(\d{1,2})\.\s?" + YEAR + r"(?!\d)"), "dmy"),
    (re.compile(r"(?<![\d.])(\d{1,2})(?:st|nd|rd|th|\.)?\s(?:of\s)?" + MONTH + r"(?:,?\s" + YEAR + r"(?!\d))?", I), "dMy"),
    (re.compile(r"\b" + MONTH + r"\s(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:,?\s" + YEAR + r"(?!\d))?", I), "Mdy"),
    (re.compile(r"\b" + MONTH + r"\s" + YEAR + r"(?!\d)", I), "My"),
    (re.compile(r"(?<![\w.,\u20ac$\u00a3])" + YEAR + r"(?![\d%]|[.,]\d|\s?(?:%|percent|million|billion|euro))", I), "y"),
]
NUMBER = re.compile(
    r"(?<![\w.,#])(?P<sign>[-+\u2212])?(?P<cur>[\u20ac$\u00a3]\s?)?"
    r"(?P<num>\d{1,3}(?:[ \u00a0\u202f\u2009'\u2019]\d{3})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)*)"
    r"(?:[\s\u00a0\u202f-]?(?P<scale>thousand|millions?|billions?|trillion|tausend|tsd|millionen|mio|"
    r"milliarden?|mrd|billionen|mn|bn|tn|[kmb])\b\.?)?"
    r"(?:[\s\u00a0\u202f-]?(?P<unit>percentage[\s-]points?|prozentpunkte?|pp\b|%|per\s?cent|percent|prozent))?", I)
WORD_NUMBER = re.compile(r"\b(" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")\b"
                         r"(?:\s(?P<scale>thousand|million|billion|trillion|millionen|milliarden)\b)?"
                         r"(?:\s(?P<unit>percentage\spoints?|percent|per\scent|prozent))?", I)
ABOUT = re.compile(r"\b(?:about|around|roughly|approximately|some|circa|ca\.?|rund|etwa|ungef\u00e4hr)\s*$|~\s*$", I)
ABOVE = re.compile(r"\b(?:over|more than|above|at least|upwards of|\u00fcber|mehr als|mindestens)\s*$", I)
BELOW = re.compile(r"\b(?:under|less than|below|nearly|almost|just under|close to|unter|weniger als|fast|knapp|beinahe)\s*$", I)


class Number:
    """One number: possible values, rounding step, unit and how it is hedged."""

    def __init__(self, raw, values, unit, hedge, start, factor):
        self.raw = " ".join(raw.split())
        self.values = values  # list of (value, step), scale words already applied
        self.factor = factor  # 1000000 for "450.4 million", 1 without a scale word
        self.unit = unit
        self.hedge = hedge
        self.start = start

    def __repr__(self):
        return "Number(%r)" % self.raw


def _readings(token):
    """All sensible readings of a digit string as (Decimal, decimals)."""
    token = re.sub(r"[ \u00a0\u202f\u2009'\u2019]", "", token)
    dots, commas = token.count("."), token.count(",")
    texts = []
    if dots and commas:
        decimal_mark = "." if token.rfind(".") > token.rfind(",") else ","
        other = "," if decimal_mark == "." else "."
        texts.append(token.replace(other, "").replace(decimal_mark, "."))
    elif dots + commas > 1:
        texts.append(token.replace(".", "").replace(",", ""))
    elif dots + commas == 1:
        texts.append(token.replace(",", "."))
        if re.match(r"^[1-9]\d{0,2}[.,]\d{3}$", token):
            texts.append(token.replace(".", "").replace(",", ""))
    else:
        texts.append(token)
    readings = []
    for text in texts:
        try:
            readings.append((Decimal(text), len(text.partition(".")[2])))
        except InvalidOperation:
            continue
    return readings


def _unit(text):
    if not text:
        return None
    text = text.lower()
    return "pp" if "point" in text or "punkt" in text or text == "pp" else "percent"


def _hedge(before):
    for name, pattern in (("about", ABOUT), ("above", ABOVE), ("below", BELOW)):
        if pattern.search(before):
            return name
    return None


def find_dates(text):
    """Return (dates, text with the dates blanked). A date is (year, month, day, raw)."""
    dates = []

    def take(kind):
        def replace(match):
            groups = match.groups()
            year = month = day = None
            if kind == "ymd":
                year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
            elif kind == "dmy":
                day, month, year = int(groups[0]), int(groups[1]), int(groups[2])
            elif kind == "dMy":
                day, month, year = int(groups[0]), MONTHS[groups[1].lower()], groups[2] and int(groups[2])
            elif kind == "Mdy":
                month, day, year = MONTHS[groups[0].lower()], int(groups[1]), groups[2] and int(groups[2])
            elif kind == "My":
                month, year = MONTHS[groups[0].lower()], int(groups[1])
            else:
                year = int(groups[0])
            if (month and not 1 <= month <= 12) or (day and not 1 <= day <= 31):
                return match.group(0)
            dates.append((year or None, month, day, match.group(0)))
            return " " * len(match.group(0))
        return replace

    for pattern, kind in DATE_PATTERNS:
        text = pattern.sub(take(kind), text)
    return dates, text


def split_rows(text):
    """In a CSV row such as "Italy,2025,87897260" the commas separate cells, not digits."""
    lines = []
    for line in text.split("\n"):
        if (line.count(",") > 1 and not re.search(r",\s", line) and re.search(r"[^\d\s],|,[^\d\s]", line)) \
                or re.search(r"\d,\d{5}", line):
            line = line.replace(",", " ; ")
        lines.append(line)
    return "\n".join(lines)


def find_numbers(text, words=True):
    """Return (numbers, dates) found in a text. words=False ignores spelled-out numbers."""
    dates, rest = find_dates(split_rows(text))
    numbers = []

    def add(match, readings, sign, raw_number):
        scale = (match.group("scale") or "").lower().rstrip(".")
        power = Decimal(10) ** SCALES.get(scale, 0)
        if scale in ("m", "b", "k") and not match.group(0).lower().replace(" ", "").endswith(scale):
            power = Decimal(1)
        hedge = _hedge(rest[max(0, match.start() - 20):match.start()])
        values = []
        for value, decimals in readings:
            step = Decimal(1).scaleb(-decimals)
            if hedge and not decimals and value:
                zeros = len(str(int(value))) - len(str(int(value)).rstrip("0"))
                step = Decimal(10) ** zeros
            values.append((sign * value * power, step * power))
        numbers.append(Number(match.group(0), values, _unit(match.group("unit")), hedge, match.start(), power))

    def number(match):
        sign = -1 if match.group("sign") in ("-", "\u2212") else 1
        add(match, _readings(match.group("num")), sign, match.group("num"))
        return " " * len(match.group(0))

    remaining = NUMBER.sub(number, rest)
    for match in WORD_NUMBER.finditer(remaining) if words else ():
        add(match, [(Decimal(WORDS[match.group(1).lower()]), 0)], 1, match.group(1))
    numbers.sort(key=lambda n: n.start)
    return numbers, dates


def same_number(claimed, seen):
    """True if the number in the claim is the seen number, allowing for honest rounding."""
    if claimed.unit and seen.unit and claimed.unit != seen.unit:
        return False
    for value, step in claimed.values:
        for other, _ in seen.values:
            if value == other:
                return True
            if value * other < 0:
                # "fell by 3 %" against "-3 %": compare the size, the wording carries the direction
                other = -other
                if value == other:
                    return True
            if claimed.hedge == "above" and value <= other <= value + max(step, value / 10):
                return True
            if claimed.hedge == "below" and value - max(step, value / 10) <= other <= value:
                return True
            if abs(value - other) * 2 <= step:
                return True
    return False


def same_date(claimed, seen_dates):
    """True if every part of the claimed date is shown by the seen dates."""
    year, month, day, _ = claimed
    if month is None:
        return any(d[0] == year for d in seen_dates)
    for d in seen_dates:
        if d[1] == month and (day is None or d[2] == day):
            if year is None or d[0] == year:
                return True
            if d[0] is None and any(other[0] == year for other in seen_dates):
                return True
    return False


def missing(claim, evidence, titles="", words=True):
    """Numbers and dates in the claim that the evidence does not show, as raw strings.

    A page title may show a year or date. It never counts as evidence for a number.
    """
    numbers, dates = find_numbers(claim, words)
    seen_numbers, seen_dates = find_numbers(evidence)
    seen_dates = seen_dates + find_dates(titles)[0]
    result = [n.raw for n in numbers if not any(same_number(n, s) for s in seen_numbers)]
    result += [d[3] for d in dates if not same_date(d, seen_dates)]
    return result


def changed(text, original):
    """Numbers and dates in the text that do not stand in the original, as raw strings. No rounding here."""
    numbers, dates = find_numbers(text)
    old_numbers, old_dates = find_numbers(original)
    old = {(value, number.unit) for number in old_numbers for value, _ in number.values}
    result = [n.raw for n in numbers if not any((value, n.unit) in old for value, _ in n.values)]
    return result + [d[3] for d in dates if not same_date(d, old_dates)]


# --- small, safe calculator for derived numbers -----------------------------

def calculate(expression):
    """Evaluate + - * / and brackets. Returns (result, operands). Raises ValueError."""
    operands = []

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = Decimal(ast.get_source_segment(expression, node).replace("_", ""))
            operands.append(value)
            return value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div) and right != 0:
                return left / right
        raise ValueError("only numbers, + - * / and brackets are allowed")

    if len(expression) > 200:
        raise ValueError("the expression is too long")
    try:
        return walk(ast.parse(expression.strip(), mode="eval")), operands
    except (SyntaxError, InvalidOperation, RecursionError):
        raise ValueError("not a valid calculation")
