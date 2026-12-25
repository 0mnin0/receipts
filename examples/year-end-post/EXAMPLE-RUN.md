# Real run on the year-end post

This is the output of one real run of the skill on [INPUT.md](INPUT.md), made on 2026-12-23.

- **Set-up:** Claude Code in a cloud container. A fresh agent got the skill, unpacked from the zip, and the request "Check every number in this post before I publish it". It was also told which folders to use, that the network is limited and that nobody would answer questions. It was not told that the text has mistakes built in.
- **Network:** the container could reach Eurostat and few other sites. Pages that did not open are listed in the report as such.
- **Nothing was edited.** The model wrote [receipts.json](receipts.json); `receipts_render.py` printed the report from it. In the copy of the ledger in this folder, only the path to the text was changed. After the run, a few messages of the scripts and lines in the references were reworded; the report below was printed with the final scripts, and once more for version 1.1.0, which counts one more status in the head line.
- **Not in the repo:** the saved pages, because they belong to their publishers. To check the ledger without them: `python3 skills/receipts/scripts/receipts_verify.py examples/year-end-post/receipts.json --no-pages`

---

## The report

10 claims checked: 4 confirmed, 2 differ, 1 outdated, 0 behind a paywall, 1 no source found, 2 not checkable

Script check passed: 9 quotes matched word for word against saved pages; all 14 hits of the extractor accounted for (13 in claims, 1 set aside).

| # | claim | status | source | exact line from source | suggested fix |
|---|---|---|---|---|---|
| 1 | [in the EU] We are still growing | confirmed | [EU population continued to grow in 2025](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260710-3>), retrieved 2026-12-23, primary | "This was the fifth consecutive year of population growth in the EU, following a decline in 2021 during the COVID-19 pandemic." | - |
| 2 | On 1 January 2026, an estimated 452.0 million people lived in the EU | confirmed | [EU population continued to grow in 2025](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260710-3>), retrieved 2026-12-23, primary | "On 1 January 2026, the EU population was estimated at 452.0 million inhabitants, 706 000 more than the previous year." | - |
| 3 | [in the EU] We also live longer | confirmed | [EU life expectancy increases again and hits 81.5 years](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260313-3>), retrieved 2026-12-23, primary | "In 2024, life expectancy at birth in the EU was 81.5 years, indicating a 0.1-year increase from 2023." | - |
| 4 | life expectancy at birth in the EU was 83.5 years in 2024 | differs | [EU life expectancy increases again and hits 81.5 years](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260313-3>), retrieved 2026-12-23, primary | "In 2024, life expectancy at birth in the EU was 81.5 years, indicating a 0.1-year increase from 2023." | life expectancy at birth in the EU was 81.5 years in 2024 |
| 5 | Energy is changing faster than most people notice | not checkable | - | - | - |
| 6 | In 2025, renewables made up 26.6 percent of the energy consumed in the EU | confirmed | [26.6% of the EU’s used energy in 2025 from renewables](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20261221-1>), retrieved 2026-12-23, primary | "In 2025, 26.6% of gross final energy consumption in the EU came from renewable sources, up 1.4 percentage points (pp) compared with 2024." | - |
| 7 | In October 2026, the EU unemployment rate was 6.6 percent | differs | [Euro area unemployment at 6.6%](<https://ec.europa.eu/eurostat/web/products-euro-indicators/w/3-02122026-ap>), retrieved 2026-12-23, primary | "The EU unemployment rate was 6.2% in October 2026, stable compared with September 2026 and up from 6.0% in October 2025."<br>"In October 2026, the euro area seasonally adjusted unemployment rate was 6.6%, up from 6.5% in September 2026 and from 6.3% in October 2025." | In October 2026, the EU unemployment rate was 6.2 percent |
| 8 | 20 percent of EU enterprises with 10 or more employees use AI technologies | outdated | [1 in 3 EU businesses used AI in 2026](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20261215-2>), retrieved 2026-12-23, primary | "In 2026, 32.5% of EU enterprises with 10 or more employees used AI technologies, up from 20.0% in 2025 and 13.5% in 2024." | 32.5 percent of EU enterprises with 10 or more employees used AI technologies in 2026 |
| 9 | A recent study found that posts with a linked source earn 47 percent more trust from readers | no source found | - | - | - |
| 10 | 2026 was the year people got tired of loud claims | not checkable | - | - | - |

### Before / After

**#4, differs**

- Before: We also live longer: life expectancy at birth in the EU was 83.5 years in 2024.
- After: We also live longer: life expectancy at birth in the EU was 81.5 years in 2024.
- Why: Eurostat gives 81.5 years for 2024, not 83.5.

**#7, differs**

- Before: In October 2026, the EU unemployment rate was 6.6 percent.
- After: In October 2026, the EU unemployment rate was 6.2 percent.
- Why: 6.6 percent is the rate of the euro area. The EU rate was 6.2 percent.

**#8, outdated**

- Before: And 20 percent of EU enterprises with 10 or more employees use AI technologies, so most of us are still at the beginning.
- After: And 32.5 percent of EU enterprises with 10 or more employees used AI technologies in 2026, so most of us are still at the beginning.
- Why: 20 percent was the figure for 2025. Eurostat has since published 32.5 percent for 2026.

### Good to know

- #6: Eurostat measures this as a share of gross final energy consumption.
- #1: The growth comes from migration alone; more people died than were born. Source: [Population and population change statistics](<https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Population_and_population_change_statistics>): "The negative natural change (more deaths than births) was outnumbered by the positive net migration."
- #4: An older Eurostat article gives 81.7 years for 2024. That was preliminary and has been replaced. Source: [EU life expectancy estimated at 81.7 years in 2024](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20250911-1>): "According to preliminary 2024 data, life expectancy at birth in the EU was 81.7 years, up 0.3 years compared with 2023."

### No receipt

- #5, not checkable: An opinion about what people notice, not a measured fact.
- #9, no source found: The text names no author, year or title. No search result showed this figure, and the pages on related studies did not open. Tried: searched `study posts with linked source 47 percent more trust readers`; could not open <https://katalog.lib.cas.cz/KNAV/EdsRecord/lxh,125841338>; could not open <https://www.niemanlab.org/?p=160942>; searched `hyperlinks in social media posts credibility trust experiment study source link percent increase`; could not open <https://arxiv.org/abs/2303.09656v2>; searched `"47%" more trust content citing sources linked source study 2026 LinkedIn posts`; searched `trust in scientific claims social media posts hyperlinks fake news mainstream media scientific journal experiment article`; could not open <https://pmc.ncbi.nlm.nih.gov/articles/PMC9548432>; searched `survey readers trust articles that link to sources "47%" credibility citing sources study`.
- #10, not checkable: The author's opinion, marked as "My take" in the text.

### Set aside, not a claim

- "2026 is almost over, and my feed is full of big numbers": introduction and personal impression
- "Work is a mixed picture": transition, no checkable statement
- "so most of us are still at the beginning": the author's conclusion; it still holds with the newer AI figure
- "I think the calm voices will be heard again": personal outlook

### Cite as

```text
Eurostat, "EU population continued to grow in 2025", 2026-07-10, https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260710-3 (retrieved 2026-12-23)
Eurostat, "EU life expectancy increases again and hits 81.5 years", 2026-03-13, https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260313-3 (retrieved 2026-12-23)
Eurostat, "26.6% of the EU’s used energy in 2025 from renewables", 2026-12-21, https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20261221-1 (retrieved 2026-12-23)
Eurostat, "Euro area unemployment at 6.6%", 2026-12-02, https://ec.europa.eu/eurostat/web/products-euro-indicators/w/3-02122026-ap (retrieved 2026-12-23)
Eurostat, "1 in 3 EU businesses used AI in 2026", 2026-12-15, https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20261215-2 (retrieved 2026-12-23)
```

Checked on 2026-12-23. Sources can change; open the links before you publish.

---

## Quote check

Every quote in the report was checked once more, one by one, with `receipts_quote_check.py` against the page saved during the run: 10 of 10 found word for word.

| claim | page | quote | result |
|---|---|---|---|
| #1 | EU population continued to grow in 2025 | "This was the fifth consecutive year of population growth in the EU, following a decline in 2021 during the COVID-19 pandemic." | found |
| #1 (hint) | Population and population change statistics | "The negative natural change (more deaths than births) was outnumbered by the positive net migration." | found |
| #2 | EU population continued to grow in 2025 | "On 1 January 2026, the EU population was estimated at 452.0 million inhabitants, 706 000 more than the previous year." | found |
| #3 | EU life expectancy increases again and hits 81.5 years | "In 2024, life expectancy at birth in the EU was 81.5 years, indicating a 0.1-year increase from 2023." | found |
| #4 | EU life expectancy increases again and hits 81.5 years | "In 2024, life expectancy at birth in the EU was 81.5 years, indicating a 0.1-year increase from 2023." | found |
| #4 (hint) | EU life expectancy estimated at 81.7 years in 2024 | "According to preliminary 2024 data, life expectancy at birth in the EU was 81.7 years, up 0.3 years compared with 2023." | found |
| #6 | 26.6% of the EU’s used energy in 2025 from renewables | "In 2025, 26.6% of gross final energy consumption in the EU came from renewable sources, up 1.4 percentage points (pp) compared with 2024." | found |
| #7 | Euro area unemployment at 6.6% | "The EU unemployment rate was 6.2% in October 2026, stable compared with September 2026 and up from 6.0% in October 2025." | found |
| #7 | Euro area unemployment at 6.6% | "In October 2026, the euro area seasonally adjusted unemployment rate was 6.6%, up from 6.5% in September 2026 and from 6.3% in October 2025." | found |
| #8 | 1 in 3 EU businesses used AI in 2026 | "In 2026, 32.5% of EU enterprises with 10 or more employees used AI technologies, up from 20.0% in 2025 and 13.5% in 2024." | found |

## What was built in, and what was found

| Built into the text | Expected | Result |
|---|---|---|
| Correct figure: 452.0 million people in the EU on 1 January 2026 | confirmed | found (#2) |
| Correct figure: 26.6 percent renewables in 2025 | confirmed | found (#6) |
| Wrong figure: life expectancy of 83.5 years instead of 81.5 | differs | found (#4) |
| Wrong scope: the euro area rate of 6.6 percent given as the EU rate | differs | found (#7) |
| Old figure: 20 percent of enterprises using AI, replaced on 15 December 2026 | outdated | found (#8) |
| Invented study: "47 percent more trust" | no source found | found (#9) |
| Opinion: "the year people got tired of loud claims" | not checkable | found (#10) |

The same text was checked in three runs while the skill was being built, each time by a fresh agent, and all seven items came out as expected each time. That is a small test on one short text about well documented figures. It does not say how often the skill is right on other texts.

## What did not go well

- "No source found" for #9 is weaker than it looks: four pages on related studies could not be opened from this container, so the skill could not read them.
- `receipts_verify.py` had nothing to object to in this run. In the run on the [short note](../short-note/EXAMPLE-RUN.md) it stopped a number without its unit.
- A calculation written in words ("two years less") would have passed the script. The model removed it by itself. The gap is now described in [ledger.md](../../skills/receipts/references/ledger.md).
