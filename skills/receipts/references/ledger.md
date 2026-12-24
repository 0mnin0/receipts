# The ledger: receipts.json

The ledger holds the result of the check. `receipts_verify.py` checks it, `receipts_render.py`
turns it into the report. Write it once; do not write the report by hand as well.

```json
{
  "checked_on": "2026-01-31",
  "text_file": "text.md",
  "claims": [
    {
      "id": 1,
      "claim": "The network had 1,200 stations in 2024",
      "label": "Stations in the network",
      "type": "number",
      "status": "differs",
      "reason": "1,200 is the planned number. 1,140 were open at the end of 2024.",
      "fix": "The network had 1,140 stations at the end of 2024",
      "sources": [
        {
          "url": "https://example.org/network-report",
          "title": "Network report 2024",
          "publisher": "Example Network Agency",
          "published": "2025-03-12",
          "retrieved": "2026-01-31",
          "rank": "primary",
          "evidence": "checked",
          "page_file": "pages/1.html",
          "quotes": ["At the end of 2024, 1,140 stations were open to the public."]
        }
      ]
    }
  ],
  "set_aside": [
    { "text": "Part 2", "why": "numbering" }
  ],
  "later": []
}
```

## Fields of a claim

| Field | Needed | Meaning |
|---|---|---|
| `id` | always | 1, 2, 3 ... |
| `claim` | always | The author's exact words, copied from the text. |
| `context` | if needed | Words from elsewhere in the text that the claim depends on, such as "In 2024". Copied exactly. One string, or a list: `["In 2024", "in the EU"]`. |
| `status` | always | `confirmed`, `differs`, `outdated`, `no source found` or `not checkable` |
| `reason` | all except confirmed | One sentence. Its numbers must be in a quote or in the claim itself, with their unit. The script does not check numbers written as words here, so do not write "two years less" without a `derived` entry. On a confirmed claim the field is optional and appears under "Good to know". |
| `fix` | differs, outdated | The words that replace exactly the words in `claim`, in the author's style. The report puts them into the full sentence, so check that it still reads well. |
| `sources` | confirmed, differs, outdated | At least one opened page. Must be empty for the other two. |
| `tried` | no source found | `[{"query": "...", "opened": ["https://..."], "failed": ["https://..."]}]`. Shows the work, and which pages did not open. |
| `hints` | optional | What the user should know although the status stays, such as a newer figure. `text` plus all fields of a source, with its own quote. |
| `scope_note` | optional | Why the scope matches although the verifier reports `scope`. The report prints it. Use it only if the finding is wrong, for example because the source uses two names for the same region. |
| `derived` | if you calculated | `[{"calculation": "(6 - 4) / 4 * 100", "result": "50 percent"}]`. Every number in it must be in a quote, except 1 and 100, so it does not work with a summary. |
| `label`, `type` | optional | Short name for the till receipt; type from `claim-types.md`. |

## Fields of a source

| Field | Needed | Meaning |
|---|---|---|
| `url`, `title`, `retrieved` | always | Full address, title as on the page (without the name of the website), date you opened it. |
| `rank` | always | `primary` or `secondary` |
| `evidence` | always | `checked`: quote matched against the saved page. `read`: you saw the page text itself, but there is no file. `summary`: a tool only told you about the page, see below. |
| `quotes` | checked, read | Exact lines, 25 words each at most. The first is the line with the number. Add a second one for year, unit or region if the first does not show it. |
| `page_file` | checked | Saved page, relative to the ledger. HTML or text. |
| `publisher`, `published`, `page_sha256` | optional | For the citation, and to notice a changed file. `published` is the date of the release or, on pages that are updated, of the last update. |

## When a tool returned only a summary

Set `evidence` to `summary` and leave `quotes` empty. `confirmed`, `differs` and `outdated` are all
allowed. Write the plain status, such as `differs`; the report turns it into "differs (summary only)"
if no source of the claim has page text.

- Numbers in `fix` that the author already wrote in this claim are not new and pass as they are.
- New numbers in `fix`, `reason` or a hint pass too, but the report marks each of them: "from a
  summary, check the page". Take them from the summary, never from memory. The script does not see the
  summary, so it cannot tell the difference. The mark is there because of that.

## Which claim a date belongs to

When a sentence holds several claims, each needs the dates that count for it, and only those.

| Sentence | Claim | `context` |
|---|---|---|
| In 2024, the network had 1,140 stations and carried 9 million riders. | carried 9 million riders | In 2024 |
| The network has 1,140 stations, and its first line opened in 1954. | The network has 1,140 stations | none: 1954 dates the first line |

The verifier decides this by word patterns: a date at the start or in the same clause counts for both
claims, a date in a clause of its own only for that one. If the claim describes the present and the
other one a past event, it also reports that year as wrong `context`. In between, it stays silent.

## Text without a claim, and later passes

- `set_aside`: passages that are no claim, found by the extractor or by reading, each with `why`.
  Copy enough words that the passage is unique in the text. The report lists them.
- `later`: claims beyond the limit of 15. They show up in the report as not checked.

## What the verifier reports

| Code | Meaning | Honest way out |
|---|---|---|
| `coverage` | A candidate in the text is in no claim and was not set aside. | Add the claim, or set it aside with a reason. |
| `claim` | The wording is not in the text. | Copy it exactly. |
| `quote` | The line is not on the saved page, is too long, or is cut mid-number. | Copy it from the page. If it is not there, the claim has no receipt. |
| `number` | A number has no quoted line that shows it. Page titles count for years, never for numbers. | Quote the line with the year or unit too, or change status or fix. |
| `scope` | The quoted line with that number is about another region, is a forecast, or gives an upper limit. | Usually the status is "differs". |
| `context` | The sentence gives a year that counts for this claim, but got lost when it was split. Or the `context` holds the year of another claim. | Add those words as `context`, or take them out. |
| `set_aside` | The passage is too short to be unique. | Copy more of the sentence. |
| `sum` | A calculation is wrong or uses unquoted numbers. | Correct it. |
| `evidence`, `tried`, `reason`, `fix`, `hint`, `source`, `page`, `date`, `status`, `id`, `limit` | Something required is missing or does not fit the status. | Complete it. |
| `age` | Retrieved longer ago than `--max-age`. | Open the page again. |

If a finding is demonstrably wrong, do not work around it. Step 6 in `SKILL.md` says what to do.
