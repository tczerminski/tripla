# Tripla: John 1:1-18 in columns

A reader for learning Koine Greek, inspired by Origen's Hexapla. The name is Greek τριπλᾶ, "threefold", after its three columns.
Reply to the author in Polish. Documentation is in English.
Show code in the conversation only when the author asks for it.

## Status
A working mockup in a single file, `index.html`: plain HTML, CSS and JS, with no dependencies except Google Fonts.

## The author's decisions
- The interface is in English, including the parsing, meanings and notes (terms as in Mounce). The conversation stays in Polish.
- Exactly three columns: Greek, a chosen language (Polish or English), the author's own translation.
- The look is approved; don't change it without asking: ecru like a page of an old book, sepia, rubric red, the Cardo typeface. One light palette, in dark mode too.
- Pointing at a word highlights its counterpart and draws a thread to it.
- Own words are linked to Greek ones with the "Link" button on the bottom bar. The app does not mark unlinked Greek words.
- The whole translation is hidden by default; the eye icon shows and hides each verse. Word meanings are turned on separately and are hidden again every time the page opens. The app must not give hints before the author's own attempt.

## The whole Gospel
The Gospel of John is in `data/john/` as data, one JSON file per chapter. No teacher has checked it yet.
- `python3 tools/john/build.py` writes the JSON. Never edit the JSON or `sources/` by hand; correct `links-pl/`, `links-en/corrections.tsv`, `hints/`, `meanings.tsv` and `topics.txt`.
- A hint points at a difficulty and never translates the verse. Where grammar touches doctrine it asks and does not decide. `checked` is set only after a teacher's review.
- Content is judged by measured language-model judges, not by the tests. Decisions are in `docs/adr/`, terms in `docs/glossary.md`, surprises in `docs/gotchas.md`.
- Tests: `uv run --no-project --with pytest --with pytest-cov --with hypothesis pytest`, with 100% branch coverage of `tools/john/`.

## Data and licences
| File in `data/` | Source | Licence |
|---|---|---|
| nestle1904-jan1.tsv | github.com/biblicalhumanities/Nestle1904 (morph) | text in the public domain, parsing CC0 1.0 |
| ubg-jan1.txt | Uwspółcześniona Biblia Gdańska, (c) 2018 Fundacja Wrota Nadziei; file from github.com/scrollmapper/bible_databases | CC BY-ND 4.0: don't change words or punctuation, keep the notice |
| bsb-jan1.tsv | Berean Standard Bible | public domain |
| bsb-powiazania-jan1.json, sblgnt-jan1.tsv | github.com/Clear-Bible/Alignments | CC BY 4.0, credit as the README does (MACULA formula, SBLGNT copyright) |
| ubg-powiazania-jan1.txt | made by Claude, not checked by the teacher | - |
| john/sources/ | the same sources for the whole Gospel, see its README | as above |
| john/ (the rest) | generated, or made by Claude and not checked by a teacher | texts and links inside keep the licences above |

The Biblia Warszawska and the NIV are under copyright. Don't put their text in the code or download it from websites.
Possible routes: the publisher's permission, API.Bible (NIV, non-commercial), or text the user pastes into their own browser.

## Data model
Greek is the axis. `T[v]` has `gr`: `[word, "lemma|form|meaning|note"]`, plus `pl` and `en`: `"words=numbers/..."`,
where the numbers point to the verse's Greek words (from 1) and an empty value means no counterpart.
Don't edit `const T` by hand. Change the files in `data/` or the `G` and `NOTE` dictionaries in the script, then run `python3 tools/build_data.py`.
The script checks the result against the UBG text and prints the Greek words that have no counterpart. Those messages are expected.
User state: localStorage, key `prolog-jana-v1`. Keep it compatible, because it holds the author's translation.
`mine[v]` is the verse's text, and `links[v][n]` holds the Greek word numbers for its n-th word (e.g. `"4,5"`, empty = not linked).
The third column is a text field with a mirror, `.own p`, laid over it: both must have the same typeface, line height and line breaks.
At a new address the storage will be empty: the translation is carried over with the "Copy my translation" button.

## Next
1. The teacher's corrections to the UBG links and the hints.
2. A new reader in Go, templ and htmx that uses these files; later a space shared by student and teacher. Tripla stays free of charge.
   The Septuagint later: its numbering differs, and in places so does its text.

This is a side project with limited time. Suggest small steps.
