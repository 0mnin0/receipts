import unittest
from decimal import Decimal

import helpers  # noqa: F401  (sets the import path)
from receipts_numbers import calculate, missing


class SameNumber(unittest.TestCase):
    def test_same_value_in_another_spelling(self):
        for claim, line in (
                ("450 million people", "450.4 million"), ("rose 13%", "13.1 %"), ("1 234 567", "1,234,567"),
                ("EUR 3.4 billion", "3,4 Mrd. Euro"), ("EUR 35 million", "35 000 000 EUR"),
                ("1.2 billion", "1,200 million"), ("about 450 million", "449.2 million"), ("nearly 6%", "5.9 %"),
                ("over 440 million", "449.3 million"), ("fell by 3%", "\u22123.0 %"), ("three countries", "3 countries"),
                ("87.9 million in 2025", "Italy,2025,87897260"), ("80.0 million", "2025,79995357"),
                ("on 1 August 2024", "2024-08-01"), ("August 1, 2024", "1 August 2024"), ("in 2024", "31.12.2024")):
            with self.subTest(claim=claim, line=line):
                self.assertEqual(missing(claim, line), [])

    def test_different_value_unit_scale_or_date(self):
        for claim, line in (
                ("449 million", "450.4 million"), ("13.2%", "13.1 %"), ("5 percent", "5 percentage points"),
                ("5 billion", "5 million"), ("450 million", "449.2 million"), ("in 2025", "in 2024"),
                ("1 August 2024", "2 August 2024"), ("over 500 million", "449.3 million"), ("almost 15%", "13.4 %"),
                ("449.2 million", "449 million"), ("80 percent", "no number here")):
            with self.subTest(claim=claim, line=line):
                self.assertEqual(len(missing(claim, line)), 1)


class Calculator(unittest.TestCase):
    def test_result(self):
        self.assertEqual(calculate("(6 - 4) / 4 * 100")[0], Decimal(50))
        self.assertEqual(calculate("450.4 - 449.2")[0], Decimal("1.2"))

    def test_only_arithmetic(self):
        for bad in ("__import__('os')", "2 ** 9999", "a + 1", "1 / 0", "", "1 if 1 else 2", "[1]", "1" * 300):
            with self.subTest(expression=bad[:20]):
                self.assertRaises(ValueError, calculate, bad)


if __name__ == "__main__":
    unittest.main()
