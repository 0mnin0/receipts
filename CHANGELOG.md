# Changelog

## 1.0.0 (unreleased)

First version, under review before release.

- Skill `receipts` in Agent Skills format: list claims, open sources, quote the exact line, give one of five statuses, suggest a fix.
- References for claim types, sources, scope traps, the ledger and the report format.
- `receipts_extract.py`: finds candidate claims in English and German texts.
- `receipts_quote_check.py`: checks that a quote is word for word on a saved page.
- `receipts_verify.py`: checks the whole ledger for coverage, quotes, numbers, sums, scope, status and age.
- `receipts_render.py`: prints the report, or a till receipt as SVG, only from a ledger that passed.
- Example texts with the real output of a run, a clean text and a template for a check in CI.
- `dist/receipts.zip` for the upload in the Claude app, built by `tools/package.py`.
- Unit tests and GitHub Actions CI on Python 3.9 and 3.13.

Changed after a fresh test run:

- Dates in a sentence with several claims: a date that belongs to another claim no longer causes a finding. If the year of a past event is added as `context` to a claim about the present, that is now a finding. A date that counts for the claim and is missing is still reported. New helper `receipts_clauses.py`.
- Sources with evidence `summary`: numbers the author already wrote are no longer reported in the fix. New numbers pass and are marked "from a summary, check the page" in the report. `SKILL.md` and `ledger.md` say that "differs (summary only)" is allowed.
- `receipts_extract.py` also finds "every second company", "one in every three", "nobody else", "no other", "unlike every other", "the sole", and in German "jedes zweite Unternehmen", "jeder Dritte", "eines von drei", "niemand sonst", "kein anderer", "als einziger", "nur wir".
- `SKILL.md` describes what to do with a finding that is demonstrably wrong. A report printed in spite of open findings now names each of them instead of a general warning.
