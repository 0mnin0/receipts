"""Which claim does a date belong to when a sentence holds several? All sentences are made up or common knowledge."""

import unittest

import helpers  # noqa: F401  (puts the scripts on the path)

import receipts_clauses as rc

# sentence with the claim in [ ] and the other claim, which holds the date, in { }; the date
COUNTS_FOR_BOTH = [
    ("{In 2024, the network had 1,140 stations} and [carried 9 million riders].", "2024"),
    ("{In 2024, the network had 1,140 stations}, and [the trains carried 9 million riders].", "2024"),
    ("{The network had 1,140 stations in 2024}, and [it carried 9 million riders].", "2024"),
    ("[The network had 1,140 stations] and {carried 9 million riders in 2024}.", "2024"),
    ("[The network had 1,140 stations], 300 trains and {9 million riders in 2024}.", "2024"),
    ("[The network had 1,140 stations] and {a budget of 3 million in 2024}.", "2024"),
    ("{The network had, in 2024, 1,140 stations} and [carried 9 million riders].", "2024"),
    ("{The network had 1,140 stations (2024)} and [carried 9 million riders].", "2024"),
    ("{As of 2024, the network has 1,140 stations} and [carries 9 million riders].", "2024"),
    ("[Imports were 5 billion] and {exports 4 billion in 2024}.", "2024"),
    ("The plan worked; {in 2024, the network had 1,140 stations} and [carried 9 million riders].", "2024"),
    ("{2024 hatte das Netz 1.140 Stationen} und [bef\u00f6rderte 9 Millionen Fahrg\u00e4ste].", "2024"),
    ("{Im Jahr 2024 hatte das Netz 1.140 Stationen}, und [die Bahnen bef\u00f6rderten 9 Millionen Fahrg\u00e4ste].", "2024"),
    ("[Das Netz hatte 1.140 Stationen] und {bef\u00f6rderte 2024 9 Millionen Fahrg\u00e4ste}.", "2024"),
    ("[Das Netz hat 1.140 Stationen] und {9 Millionen Fahrg\u00e4ste im Jahr 2024}.", "2024"),
]
PAST_EVENT_NEXT_TO_THE_PRESENT = [
    ("[Austria has about 9.2 million residents], and {Vienna passed the two million mark in 2023}.", "2023"),
    ("{Vienna passed the two million mark in 2023}, and [Austria has about 9.2 million residents].", "2023"),
    ("[Mount Everest is 8,849 metres high], {first climbed in 1954 by Edmund Hillary and Tenzing Norgay}.", "1954"),
    ("[The bridge spans 1,280 metres] and {opened in 1937}.", "1937"),
    ("[\u00d6sterreich hat rund 9,2 Millionen Einwohner] und {Wien \u00fcberschritt 2023 die Zwei-Millionen-Marke}.", "2023"),
    ("[Der Mount Everest ist 8.849 Meter hoch] und {wurde 1954 erstmals von Edmund Hillary bestiegen}.", "1954"),
    ("[Die Stadt hat 600.000 Einwohner], {1950 lebten dort nur 200.000}.", "1950"),
]
IN_A_CLAUSE_OF_ITS_OWN = [
    ("[Austria had about 9.2 million residents], and {Vienna passed the two million mark in 2023}.", "2023"),
    ("[Austria had about 9.2 million residents], and {in 2023, Vienna passed the two million mark}.", "2023"),
    ("[Mount Everest was measured at 8,849 metres], {first climbed in 1954 by Edmund Hillary}.", "1954"),
    ("{The tower, built in 1954}, [was 300 metres high].", "1954"),
    ("[The rate was 6.2%], {up from 6.0% in 2025}.", "2025"),
    ("[The error rate was 12.4%] ({2023: 14.1%}).", "2023"),
    ("[The network has 1,140 stations] and {will have 1,500 in 2030}.", "2030"),
    ("[Der Tunnel ist 57 Kilometer lang] und {seit 2016 in Betrieb}.", "2016"),
]


def role(marked, date):
    spans = {}
    for left, right in ("[]", "{}"):
        plain = marked.translate({ord(c): None for c in ("{}" if left == "[" else "[]")})
        start = plain.index(left)
        spans[left] = (start, plain.index(right) - 1)
    sentence = marked.translate({ord(c): None for c in "[]{}"})
    start = sentence.index(date, spans["{"][0])
    return rc.role(sentence, spans["["], (start, start + len(date)), spans["{"])


class Roles(unittest.TestCase):
    def check(self, cases, expected):
        for marked, date in cases:
            with self.subTest(sentence=marked):
                self.assertEqual(role(marked, date), expected)

    def test_a_date_that_counts_for_both_is_missing(self):
        self.check(COUNTS_FOR_BOTH, rc.MISSING)

    def test_a_past_event_does_not_date_a_claim_about_the_present(self):
        self.check(PAST_EVENT_NEXT_TO_THE_PRESENT, rc.FOREIGN)

    def test_a_date_in_a_clause_of_its_own_is_neither_demanded_nor_refused(self):
        self.check(IN_A_CLAUSE_OF_ITS_OWN, rc.EITHER)

    def test_tense(self):
        for text, expected in (("Austria has 9.2 million residents", "present"), ("The hall holds 900 people", "present"),
                               ("Vienna passed the mark", "past"), ("an estimated 450 million people live here", "present"),
                               ("Das Netz hat 9 Millionen Menschen bef\u00f6rdert", "past"), ("It will have 1,500", "future"),
                               ("Austria 9.2 million", None)):
            with self.subTest(text=text):
                self.assertEqual(rc.tense(text), expected)


if __name__ == "__main__":
    unittest.main()
