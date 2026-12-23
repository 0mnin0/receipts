# Scope questions and traps

Most wrong numbers in published texts are real numbers in the wrong place. Before a claim is
"confirmed", all of these have to match between claim and source.

## Seven scope questions

1. **What** is counted? People, households, companies, cases, orders?
2. **Who** is included? All adults, or users of one product? Who was left out?
3. **Where?** EU or Europe, euro area or EU, country or region, today's borders or earlier ones?
4. **When?** Which year, quarter or reference day? Calendar year or financial year?
5. **Which unit?** Percent or percentage points, million or billion, per person or in total?
6. **Compared with what?** Previous month, same month a year ago, or a base year?
7. **How sure?** Result, estimate, provisional figure, target or forecast?

If one answer differs, the status is "differs", even when the digits are the same. Quote a line
that shows the scope, not only the digits.

The verifier catches three of these by their wording: another region, a forecast instead of a
result, and an upper limit instead of a value. It knows only common words. The other questions are
yours to answer.

## Common traps

All examples are made up.

| Trap | In the text | In the source | Status |
|---|---|---|---|
| Points and percent | "up 2 percent" | from 4 % to 6 %, which is 2 percentage points or 50 percent | differs |
| Region swapped | "Europeans" | EU residents only | differs |
| Year swapped | "in 2025" | figures for 2023, published in 2025 | differs |
| Forecast as fact | "reached 5 million" | "is expected to reach 5 million" | differs |
| Target as fact | "cuts emissions by half" | "aims to halve emissions" | differs |
| Upper limit as rule | "fines of 6 percent" | "fines of up to 6 percent" | differs |
| Sample as everyone | "half of all companies" | half of 300 surveyed customers | differs |
| Average and typical | "the typical wage" | mean, pulled up by a few high values | differs |
| Total and growth | "sales grew to 10 percent" | growth of 10 percent | differs |
| Nominal and real | "wages rose 4 percent" | before inflation | confirmed only if the text says so |
| Billion | English "billion" | German or French source with "Billion/billion", which is a thousand times more | differs |
| Per year or in total | "over ten years" | per year | differs |
| Cause and link | "leads to" | "is associated with" | differs |
| Law passed or in force | "has applied since May" | adopted in May, applies from a later date | differs |
| Quote cut short | "It works" | "It works only if ..." | differs |
| New edition exists | last year's figure in the present tense | the same series has a newer value | outdated |
| Revised later | first estimate | revised value in a later release | outdated |

## Outdated or simply another year?

- Text in the present tense or without a year ("the EU has ..."), newer figure available:
  **outdated**.
- Text names the year and the number is right for that year: **confirmed**. Add the newer figure
  under `hints`.
- Text names a year and the number belongs to another one: **differs**.

## Rounding

Rounding is fine if it is honest: 13.4 percent may be "13 percent" or "about 13 percent", but not
"almost 15 percent". The verifier accepts normal rounding and flags the rest.

## Numbers you calculate yourself

"Doubled", "twice as many" or "0.8 points more" often stand on no page. Quote both starting
values and record the sum under `derived` in the ledger. The verifier recomputes it.
