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
