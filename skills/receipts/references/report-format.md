# Report format

`receipts_render.py` prints exactly this. If no script can run, write it by hand in the same
order, and add the line "No script has checked the quotes in this report."

1. **Head line**, always in this form, with zeros:
   `N claims checked: X confirmed, Y differ, Z outdated, U behind a paywall, W no source found, V not checkable`
2. **What the script checked:** how many quotes it matched, how many hits of the extractor are in
   claims or set aside, and how many claims rest on a summary or only on a secondary source. It also
   says if the page numbers of PDFs were not checked.
   If findings are still open (`--allow-unverified`), this line says how many, and a list names each
   one with claim, code and message.
3. **Table** with these six columns:

   | # | claim | status | source | exact line from source | suggested fix |
   |---|---|---|---|---|---|
   | 1 | The network had 1,200 stations in 2024 | differs | Network report 2024, https://example.org/network-report, retrieved 2026-01-31, primary | "At the end of 2024, 1,140 stations were open to the public." | The network had 1,140 stations at the end of 2024 |

   - claim: exactly as in the text; words taken from elsewhere in the text stand in brackets first
   - status: one of the six; with " (summary only)" if no page text was available, for example
     "differs (summary only)"
   - source: title, URL, retrieval date, primary or secondary; for a PDF also "PDF page 34", which is
     the page of the file and not the printed number, so always with the word "PDF"; for "behind a paywall" the word
     "locked", then title, URL, publisher and the date the page was opened; for a file from the user
     its title and name, never its folder, with "(from a file you supplied)"
   - exact line: "(not matched by script)" behind a quote that was only read, and "(read from a scan,
     check the page)" if it was read on the image of a page
   - suggested fix: new numbers that only a summary shows are marked behind the fix, as in
     `("1,140" is from a summary, check the page)`. The mark is not part of the fix.
4. **Before / After:** one block for every claim with the status differs or outdated: the whole
   sentence before and after the fix, and the reason. Numbers from a summary get a note here, too.
5. **Good to know:** hints on any claim, such as a newer figure, notes on confirmed claims, and a note if the
   quoted line looks like a row of a table without its header.
6. **No receipt:** for "behind a paywall", "no source found" and "not checkable", the reason and
   what was tried. If anything is behind a paywall, always with this sentence: "The source exists, but
   the part with the number is locked. This does not confirm the number. If you have the document, add
   the file and run the check again."
7. **Not checked in this pass** and **set aside**, if there is anything. The list can be longer than
   the number in line 2, because it also holds passages found by reading.
8. **Cite as:** all lines together, ready to copy, one per source behind a status. Hints carry their
   own link and are not repeated here. A locked source is not cited, because nobody has read it:
   `Publisher, "Title", date, URL (retrieved YYYY-MM-DD)`
   With a PDF, the page stands before the URL: `..., PDF page 34, URL (...)`. A file from the user has
   no address, and none is made up: `Publisher, "Title", year, PDF page 34`
9. **Last line:** `Checked on [DATE]. Sources can change; open the links before you publish.`

## Short form

Only on request, for example "quick check", "short version" or "nur kurz". `--format short` prints it.
The work behind it is the same. It holds, in this order:

1. The head line and, if there are any, the open findings.
2. One block for every claim that differs, is outdated, is behind a paywall or has no source: the
   sentence with its status, then the corrected sentence and the link or file with its PDF page. Without
   a fix, the reason stands there.
3. One line with all confirmed claims, and one with those that are not checkable.
4. What limits the check: claims that rest on a summary, quotes no script has matched, lines read from a
   scan, claims left for a later pass, and which claims have notes in the full report.
5. The last line, as in the full report.

## After the report

Say in one or two sentences what matters most, and offer to apply the fixes.
Change the text only after a clear yes, and only where the user agreed.
