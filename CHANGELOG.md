# Changelog

## 1.1.0 (2026-12-26)

Ledgers from 1.0.0 still work as they are.

- New status "behind a paywall": the source is known, but the part with the number is locked. It needs the publisher's page under `blocked` and at least two different searches for the same data in the open under `tried`: one with the words of the claim, one with what the locked page shows openly. The head line of the report counts it. Locked pages are never read by way of an archive copy, a cache, a proxy or someone else's login; `sources.md` now says so.
- A file from the user can be a source (`"origin": "user_file"`). Quotes are matched word for word. The report shows the file name only, and "Cite as" makes up no address.
- Page numbers for PDFs: `receipts_quote_check.py` prints "PDF page 34", the page of the file. The optional field `pdf_page` is checked by `receipts_verify.py` and shown in the report.
- If a PDF has no text or hardly any, the scripts say that it is probably a scan, and name single pages without text. A line read on the image of a page is marked "read from a scan, check the page".
- A note if a quoted line looks like a row of a table and no second line shows year, unit or region.
- Short form of the report: `receipts_render.py --format short`, for requests such as "quick check".

## 1.0.0 (2026-12-24)

First version.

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
