# Real run on the short note

This is the output of one real run of the skill on [INPUT.md](INPUT.md), made on 2026-12-23.

- **Set-up:** Claude Code in a cloud container. A fresh agent got the skill, unpacked from the zip, and the request "Fact-check this before it goes out". It was also told which folders to use, that the network is limited and that nobody would answer questions. It was not told that the text has mistakes built in.
- **Network:** the container could reach Eurostat and few other sites. Pages that did not open are listed in the report as such.
- **Nothing was edited.** The model wrote [receipts.json](receipts.json); `receipts_render.py` printed the report from it. In the copy of the ledger in this folder, only the path to the text was changed. After the run, a few messages of the scripts and lines in the references were reworded; the report below was printed with the final scripts, and once more for version 1.1.0, which counts one more status in the head line.
- **Not in the repo:** the saved pages, because they belong to their publishers. To check the ledger without them: `python3 skills/receipts/scripts/receipts_verify.py examples/short-note/receipts.json --no-pages`

---

## The report

4 claims checked: 2 confirmed, 2 differ, 0 outdated, 0 behind a paywall, 0 no source found, 0 not checkable

Script check passed: 5 quotes matched word for word against saved pages; all 6 hits of the extractor accounted for (6 in claims, 0 set aside).

| # | claim | status | source | exact line from source | suggested fix |
|---|---|---|---|---|---|
| 1 | In 2024, 3.55 million babies were born in the EU | confirmed | [EU fertility rate at 1.34 live births per woman in 2024](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260306-1>), retrieved 2026-12-23, primary | "In 2024, 3.55 million babies were born in the EU, a 3.3% decrease from the 3.67 million in 2023." | - |
| 2 | [In 2024 ... in the EU] the total fertility rate stood at 1.54 live births per woman | differs | [EU fertility rate at 1.34 live births per woman in 2024](<https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260306-1>), retrieved 2026-12-23, primary | "The total fertility rate for 2024 was 1.34 live births per woman in the EU, down from 1.38 in 2023." | the total fertility rate stood at 1.34 live births per woman |
| 3 | In 2025, Spain was the most popular destination in the EU for international tourists | confirmed | [Tourism statistics](<https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Tourism_statistics>), retrieved 2026-12-23, primary | "In 2025, Spain was the most popular tourism destination in the EU for international tourists, with 329 million nights spent in tourist accommodation establishments." | - |
| 4 | [In 2025, Spain ... for international tourists] with 392 million nights spent in tourist accommodation | differs | [Tourism statistics](<https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Tourism_statistics>), retrieved 2026-12-23, primary | "In 2025, Spain was the most popular tourism destination in the EU for international tourists, with 329 million nights spent in tourist accommodation establishments." | with 329 million nights spent in tourist accommodation |

### Before / After

**#2, differs**

- Before: In 2024, 3.55 million babies were born in the EU, and the total fertility rate stood at 1.54 live births per woman.
- After: In 2024, 3.55 million babies were born in the EU, and the total fertility rate stood at 1.34 live births per woman.
- Why: Eurostat reports 1.34 for the EU in 2024, not 1.54. It looks like a typing error in one digit.

**#4, differs**

- Before: In 2025, Spain was the most popular destination in the EU for international tourists, with 392 million nights spent in tourist accommodation.
- After: In 2025, Spain was the most popular destination in the EU for international tourists, with 329 million nights spent in tourist accommodation.
- Why: Eurostat reports 329 million nights by international tourists in Spain in 2025, not 392 million. Two digits look swapped.

### Good to know

- #1: Eurostat has since published a figure for 2025: 3.46 million live births. Source: [Population and population change statistics](<https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Population_and_population_change_statistics>): "In 2025 as in previous years, the number of deaths (4.81 million) continued to outnumber those of live births (3.46 million) in the EU"
- #1: Eurostat's database marks that 2025 figure as provisional (flag "p"). Source: [demo_gind, live births, EU27_2020 (data file)](<https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/demo_gind/A.LBIRTH.EU27_2020/?format=SDMX-CSV&startPeriod=2023>): "ESTAT:DEMO_GIND(1.0),27/10/26 23:00:00,A,LBIRTH,EU27_2020,2025,3459677,p,"

### Set aside, not a claim

- "Two numbers from Europe that surprised me.": introduction and personal reaction, no checkable statement

### Cite as

```text
Eurostat, "EU fertility rate at 1.34 live births per woman in 2024", 2026-03-06, https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20260306-1 (retrieved 2026-12-23)
Eurostat, "Tourism statistics", 2026-12-22, https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Tourism_statistics (retrieved 2026-12-23)
```

Checked on 2026-12-23. Sources can change; open the links before you publish.

---

## Quote check

Every quote in the report was checked once more, one by one, with `receipts_quote_check.py` against the page saved during the run: 6 of 6 found word for word.

| claim | page | quote | result |
|---|---|---|---|
| #1 | EU fertility rate at 1.34 live births per woman in 2024 | "In 2024, 3.55 million babies were born in the EU, a 3.3% decrease from the 3.67 million in 2023." | found |
| #1 (hint) | Population and population change statistics | "In 2025 as in previous years, the number of deaths (4.81 million) continued to outnumber those of live births (3.46 million) in the EU" | found |
| #1 (hint) | demo_gind, live births, EU27_2020 (data file) | "ESTAT:DEMO_GIND(1.0),27/10/26 23:00:00,A,LBIRTH,EU27_2020,2025,3459677,p," | found |
| #2 | EU fertility rate at 1.34 live births per woman in 2024 | "The total fertility rate for 2024 was 1.34 live births per woman in the EU, down from 1.38 in 2023." | found |
| #3 | Tourism statistics | "In 2025, Spain was the most popular tourism destination in the EU for international tourists, with 329 million nights spent in tourist accommodation establishments." | found |
| #4 | Tourism statistics | "In 2025, Spain was the most popular tourism destination in the EU for international tourists, with 329 million nights spent in tourist accommodation establishments." | found |

## What was built in, and what was found

| Built into the text | Expected | Result |
|---|---|---|
| Wrong figure: a fertility rate of 1.54 instead of 1.34 | differs | found (#2) |
| Swapped digits: 392 million nights instead of 329 million | differs | found (#4) |

The other two claims are correct and were confirmed. The verifier objected once: the reason for #4 said "392" without "million". The model added the unit and ran it again.
