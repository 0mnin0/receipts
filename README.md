# receipts

Every number in your text gets its receipt.

`receipts` is an Agent Skill that checks the claims in a text before you publish it: it opens a source for each one, quotes the exact line and says whether your sentence holds.

<img src="examples/year-end-post/receipt.svg" alt="Till receipt listing the checked claims of the example post with a status for each" width="420">

*Real output for the [example post](examples/year-end-post/INPUT.md) in this repo, which has mistakes built in.*

## Why

Texts at the end of the year are full of numbers. We think one wrong number costs more trust than ten right ones earn, and that a reader should be able to follow every figure back to where it came from. That is an attitude, not a statistic.

## What it does

1. Lists every checkable claim in your text: numbers, dates, rankings, quotes, studies.
2. Opens at least one source per claim, the original publisher first, and quotes the line word for word.
3. Compares the scope, not only the digits: region, year, unit, result or forecast.
4. Gives each claim one of six statuses and suggests a corrected sentence.
5. Prints a report with "Cite as" lines to copy. Your text stays as it is until you say yes.

| Status | Meaning |
|---|---|
| confirmed | The source says the same, with the same scope. |
| differs | The source says something else, or it is about something else. |
| outdated | It was right, and the same source has published a newer figure. |
| behind a paywall | The source exists, but the part with the number is locked. This does not confirm the number. |
| no source found | No opened page supports it. |
| not checkable | Opinion, forecast without a source, or your own experience. |

## No source, no number

A language model can invent a source that looks real. So this skill does not ask you to trust the model:

- Only text from a page opened in the same session may be quoted. If no page opens, the status is "no source found". Nothing is filled in from memory.
- If a tool returns only a summary of a page, the report says so in the status, as in "differs (summary only)", marks every new number "from a summary, check the page" and asks you to check the line yourself. `WebFetch` in Claude Code [usually does that](https://code.claude.com/docs/en/tools-reference#webfetch-tool-behavior), so there the skill saves the page with `curl` and quotes from the file.
- Without web search or a way to open pages, the skill stops and explains how to switch them on.
- The model writes its results into a ledger, and a script without network access checks that ledger. The report is only printed if it passes. If a finding is demonstrably wrong, the report can still be printed, but then it names every open finding at the top:

| The script checks that | Example of what it stops |
|---|---|
| every quote is word for word on the saved page | one digit changed, "4.1 %" cut out of "14.1 %", a lost minus sign |
| every number in a confirmed claim, fix, reason or hint is in a quoted line, or marked as taken from a summary | a corrected figure that comes from nowhere |
| each claim keeps the year that counts for it, and takes no other claim's year | the year of the first climb read as the year of the height |
| the quoted line is about the same region, and is no forecast or upper limit | the euro area rate used as the EU rate |
| calculated numbers add up from quoted numbers | a wrong sum, million mixed up with billion |
| no candidate in the text was skipped | a claim dropped because no source turned up |

The test suite bends a correct ledger in 46 ways, from an invented quote to a claim that quietly disappears, and expects the script to catch each one ([tests/test_verify.py](tests/test_verify.py)).

What no script can check: whether the source itself is right, and whether the quoted line really means what your sentence says. The links are there so that you can look.

## PDFs and paywalls

- **A locked page stays locked.** The skill does not get around paywalls: no archive copies, no caches, no one else's login. It looks for the same data in a source open to everyone, with at least two different searches: one with the words of the claim, one with what the locked page shows openly, such as the number of people asked, the period or the countries. Often the original publisher has put the same survey online. If nothing turns up, the status is "behind a paywall". That needs a page of the publisher that shows the report; a study nobody can find stays "no source found".
- **You have the document?** Add the file and run the check again. Quotes are matched against it word for word. The report shows the file name with "from a file you supplied", and "Cite as" makes up no address. In Claude Code the file stays on your machine, in the Claude app it stays in the chat. The skill puts no text from it into a web search. As with everything you give Claude, the model does read it.
- **Page numbers are those of the file.** "PDF page 34" is the 34th page of the PDF. The number printed on the page can differ.
- **Scans need your eyes.** If a PDF has no text, the script says so. Claude may be able to read the page as an image, but no script can match that quote. The report marks it "read from a scan, check the page".
- **Tables are recognized only by their pattern.** If a quoted row comes without the line that shows year, unit or region, you get a note, not an error. No script can tell whether the number was taken from the right column.

## Installation

**Claude Code**, with the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add 0mnin0/receipts
```

Or copy the folder `skills/receipts` to `~/.claude/skills/` (all your projects) or to `.claude/skills/` in one project.

**Claude app**

1. Download [dist/receipts.zip](dist/receipts.zip).
2. Switch on "Code execution and file creation" under Settings > Capabilities. Skills need it.
3. Open "Plugins" in the sidebar, click "Add", then "Upload plugin", and choose the zip. If your sidebar shows "Customize" instead: Customize > Skills > "+" > "Create skill" > "Upload a skill".
4. Switch on web search: "+" in the chat, then "Web search". Newer versions of the app have no such switch; Claude searches when it helps.

The menus change from time to time. Current steps: [using skills](https://support.claude.com/en/articles/12512180-using-skills-in-claude), [web search](https://support.claude.com/en/articles/10684626-enabling-and-using-web-search).

In Claude Code every quote is matched against the saved page. In the Claude app, Claude reads the page text in the conversation; the script then checks everything except the match with the page, and the report marks those quotes.

## Quickstart

> Check every number in this post before I publish it: ...

Other requests that work: "Where is this number from?", "Fact-check this newsletter", "Find sources for this draft", "Check this against the PDF I attached", "Re-check the receipts from last month".

For a short text, ask for a "quick check". The check is the same, but the report shows only the claims where something is to be done.

## Example

From the [full report](examples/year-end-post/EXAMPLE-RUN.md) of a real run on the example post. The table is shortened: four of ten rows, without the source column.

> 10 claims checked: 4 confirmed, 2 differ, 1 outdated, 0 behind a paywall, 1 no source found, 2 not checkable

| # | claim | status | exact line from source | suggested fix |
|---|---|---|---|---|
| 4 | life expectancy at birth in the EU was 83.5 years in 2024 | differs | "In 2024, life expectancy at birth in the EU was 81.5 years, indicating a 0.1-year increase from 2023." | life expectancy at birth in the EU was 81.5 years in 2024 |
| 7 | In October 2026, the EU unemployment rate was 6.6 percent | differs | "The EU unemployment rate was 6.2% in October 2026, stable compared with September 2026 and up from 6.0% in October 2025." | In October 2026, the EU unemployment rate was 6.2 percent |
| 8 | 20 percent of EU enterprises with 10 or more employees use AI technologies | outdated | "In 2026, 32.5% of EU enterprises with 10 or more employees used AI technologies, up from 20.0% in 2025 and 13.5% in 2024." | 32.5 percent of EU enterprises with 10 or more employees used AI technologies in 2026 |
| 9 | A recent study found that posts with a linked source earn 47 percent more trust from readers | no source found | - | - |

Number 7 is the kind of mistake that slips through: 6.6 percent is a real Eurostat figure for that month, but for the euro area, not for the EU.

The run found every mistake built into the text. That is one short text with well documented figures, not a measure of how often the skill is right. What did not go well is [listed there, too](examples/year-end-post/EXAMPLE-RUN.md#what-did-not-go-well). A second run on a shorter text is in [examples/short-note](examples/short-note/EXAMPLE-RUN.md).

## Scripts

All scripts are in `skills/receipts/scripts/`. They need Python 3.9 or newer and nothing else, make no network calls and never write a file. Exit codes: 0 = clean, 1 = something found, 2 = error. Each has `--help`, and the first three have `--json`.

```bash
python3 receipts_extract.py post.md
python3 receipts_quote_check.py page.html "the exact line"
python3 receipts_verify.py receipts.json --text post.md
python3 receipts_render.py receipts.json --format short
python3 receipts_render.py receipts.json --format svg > receipt.svg
```

- `receipts_extract.py` lists candidate claims with line, column and type, in English and German texts. `-` reads from standard input.
- `receipts_quote_check.py` looks for a quote in a saved page (text or HTML). It ignores only differences in whitespace, line breaks, quotation marks and dashes, and shows the closest passage if the quote is not there. In the text of a PDF it also names the page.
- `receipts_verify.py` checks the [ledger](skills/receipts/references/ledger.md). `--max-age 90` also lists sources opened more than 90 days ago.
- `receipts_render.py` prints the report, its short form or the till receipt above, from a ledger that passed.

**In a pipeline:** copy [examples/ci-gate/receipts.yml](examples/ci-gate/receipts.yml) into your own repository. A pull request then fails when a text has a number without a receipt, or when someone changes a number after the check.

## What this is not

- Not a replacement for legal advice or for an editor.
- Not a promise that a source is right. It shows what the source says and where.
- Not a tool for rating other people's posts in public. It is meant for your own texts, before they go out.

## License

[MIT](LICENSE)

---

Built by Armin Mujic, OMNINO (https://omnino.cc). Use it, change it, share it.
