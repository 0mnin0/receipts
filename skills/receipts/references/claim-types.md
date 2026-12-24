# What counts as a claim

A claim is a statement someone else could check. One sentence can hold several. Take the
author's exact words, and enough of them that the claim makes sense alone: "up 4 percent" is not
a claim, "Exports were up 4 percent in 2025" is.

All examples in this file are made up.

| Type | What to look for | Examples |
|---|---|---|
| number | Counts, amounts, shares written as words | "The network has 1,200 stations." / "One in five parcels is returned." / "Every second company uses it." |
| percent | Shares and rates | "The rate stood at 6.3 percent." / "38% of households own a bike." |
| money | Amounts in any currency | "The programme costs EUR 40 million." / "A ticket was $12." |
| growth | Change over time | "Sales rose 7 percent." / "Output doubled." |
| date | Dates, years, time references | "The rule has applied since 2019." / "The vote was last week." |
| ranking | First, largest, only, #1, nobody else | "It is the largest port in the region." / "They were the first to do it." / "Nobody else offers this." |
| quote | Words in quotation marks | "The mayor called it \"a turning point\"." / "\"Nobody expected this\", the report says." |
| attribution | Said by, according to | "According to the ministry, the plan is on track." / "The agency said it would appeal." |
| study | Study, survey, poll, report, research | "A study found that short meetings work better." / "Surveys show that most people agree." |

`receipts_extract.py` knows these types in English and German. It works with patterns, so it
finds candidates, not claims.

## The extractor misses

Read the text once more for claims without a number or a keyword:

- **Cause and effect:** "Remote work made teams slower." Check that the source shows a cause, not
  only that two things happened together.
- **Trends without a figure:** "More and more people cancel their subscriptions."
- **Hidden rankings:** "You will not find this anywhere." "The others are still catching up."
- **Rules and rights:** "Companies must report this every year." Check the legal text.
- **Pictures, charts and hashtags** that carry a number.

## What does not count

- **Opinions:** "This was a good year for design." / "The new logo looks better."
- **Advice:** "Start with your headline." / "Do less, but finish it."
- **The author's own experience and own figures:** "I learned a lot from my team." / "We hired
  three people." Nobody can look these up. If the author publishes them, the author vouches for
  them.
- **Forecasts without a source:** "Next year will be harder." A forecast with a named source is
  a claim: check that the source made that forecast.

Two ways to deal with them:

- **"not checkable"** if a reader could take the sentence for a fact, for example an opinion with a
  year, a number or a comparison in it. It gets a row in the report.
- **Set aside**, with a short reason, for everything else: numbering, a product name, a figure of
  speech, thanks, advice.

## One sentence, several claims

Split a sentence so that every checkable statement gets its own row. Short trend claims ("We also
live longer") count too. Keep the author's words. If a part loses its year or region, copy those
words from the sentence into `context` (one passage or several):

> In 2024, the network had 1,140 stations and carried 9 million riders.

| claim | context |
|---|---|
| In 2024, the network had 1,140 stations | |
| carried 9 million riders | In 2024 |

If the middle of a sentence cannot stand alone, use the whole sentence as the claim.
