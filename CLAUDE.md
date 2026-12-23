# Tripla: the Gospel of John in columns

A reader for learning Koine Greek, inspired by Origen's Hexapla. The name is Greek τριπλᾶ, "threefold", after its three columns.
Reply to the author in Polish. Documentation is in English.
Show code in the conversation only when the author asks for it.

## Status
A working mockup in a single file, `index.html`, with the whole Gospel of John: plain HTML, CSS and JS, with no dependencies except Google Fonts. It must keep working opened from disk.

## The author's decisions
- The interface is in English, including the parsing, meanings and hints (terms as in Mounce). The conversation stays in Polish.
- Exactly three columns: Greek, a chosen language (Polish or English), the author's own translation.
- The look is approved; don't change it without asking: ecru like a page of an old book, sepia, rubric red, the Cardo typeface. One light palette, in dark mode too.
- The book and the chapter stand in the middle of the header, between the arrows: `‹ John 6 ›`.
- Pointing at a word highlights its counterpart and draws a thread to it.
- The author's own translation is plain text: its words are not linked to the Greek (ADR 0008). The links of the UBG and the BSB stay.
- The whole translation is hidden by default; the eye icon shows and hides each verse. Word meanings are turned on separately and are hidden again every time the page opens. Hints are closed until asked for, verse by verse, and light only Greek words. The app must not help before the author's own attempt.
- "Check yourself" holds two exercises on the words of the open chapter and one on its sentences. Every answer that a form allows is right, not only the one of the verse; a rare further parsing can still count as wrong (ADR 0009).
- "Find the backbone" asks for the main verb of a sentence, then for the kind of up to three links. Answers come before explanations, a wrong answer gets its own reason, a wrong sentence comes back once after two others, and every kind in the data is right. No points, streaks or badges (ADR 0011). The translation comes only at the end of a sentence, after the last answer: whole verses, with what belongs to other sentences dimmed (ADR 0016).
- What goes wrong in an exercise comes back in "Today's review" on later days, after 1, 3, 7 and 21 days, until it is known. At most ten items a day: up to 3 sentences, 3 forms and 4 words, then more words and forms. Right answers in the exercises change nothing. The number in the header is the only reminder of it (ADR 0012).
- "✓ Correct" is green and "✗ Incorrect" red, always with the sign. The exercises do not say who prepared them; the footer and the README do.
- A right and a wrong answer have a quiet sound each, off by default, with one switch under the exercises. No melody and nothing at the end of a round. A sound never says anything that is not also on the page (ADR 0015).

## The whole Gospel
The Gospel of John is in `data/john/` as data, one JSON file per chapter. No teacher has checked it yet.
- `python3 tools/john/build.py` writes the JSON; `python3 tools/build_data.py` then writes it into `index.html`. Never edit the JSON or `sources/` by hand; correct `links-pl/`, `links-en/corrections.tsv`, `hints/`, `backbone/`, `meanings.tsv` and `topics.txt`.
- A hint points at a difficulty and never translates the verse. Where grammar touches doctrine it asks and does not decide. `checked` is set only after a teacher's review.
- Content is judged by measured language-model judges, not by the tests. Decisions are in `docs/adr/`, terms in `docs/glossary.md`, surprises in `docs/gotchas.md`.
- Tests: `uv run --no-project --with pytest --with pytest-cov --with hypothesis --with playwright==1.62.0 pytest`, with 100% branch coverage of `tools/`. `tests/page/` drives the real page in Chromium.

## Data and licences
The `*-jan1*` files are the data of the first page, John 1:1-18. Only the tests read them now, as an independent reference.

| File in `data/` | Source | Licence |
|---|---|---|
| nestle1904-jan1.tsv | github.com/biblicalhumanities/Nestle1904 (morph) | text in the public domain, parsing CC0 1.0 |
| ubg-jan1.txt | Uwspółcześniona Biblia Gdańska, (c) 2018 Fundacja Wrota Nadziei; file from github.com/scrollmapper/bible_databases | CC BY-ND 4.0: don't change words or punctuation, keep the notice |
| bsb-jan1.tsv | Berean Standard Bible | public domain |
| bsb-powiazania-jan1.json, sblgnt-jan1.tsv | github.com/Clear-Bible/Alignments | CC BY 4.0, credit as the README does (MACULA formula, SBLGNT copyright) |
| john/sources/syntax.tsv | made from the syntax trees of github.com/Clear-Bible/macula-greek | CC BY 4.0, credit as above |
| ubg-powiazania-jan1.txt | made by Claude, not checked by the teacher | - |
| john/sources/ | the same sources for the whole Gospel, see its README | as above |
| john/ (the rest) | generated, or made by Claude and not checked by a teacher | texts and links inside keep the licences above |

The Biblia Warszawska and the NIV are under copyright. Don't put their text in the code or download it from websites.
Possible routes: the publisher's permission, API.Bible (NIV, non-commercial), or text the user pastes into their own browser.

## Data model
In the page Greek is the axis. `J[chapter][verse]` (both from 0) has `gr`: `[word, "lemma|form|meaning"]`, plus `pl` and `en`: `"words=numbers/..."`,
where the numbers point to the verse's Greek words (from 1) and an empty value means no counterpart; BSB has no 5:4, so its `en` is `null`. `h` holds the hints: `[kind, numbers, text]`.
Don't edit `const J` or `const Z` by hand: they are generated from `data/john/`. `T` is the open chapter.
`Z[chapter]` holds the sentences, each `[first word, main verbs, clauses, verbs]`. A word is one number, verse * 100 + its number in the verse; with the chapter, the first word gives the `id`.
A clause is `[depth, runs]`, and under a linking word `[depth, runs, link, kinds]` or `[depth, runs, link, kinds, note]`. `runs` holds the first and last word of each unbroken run; `kinds` is a text of digits: 0 purpose, 1 result, 2 reason, 3 content, 4 condition, 5 time, 6 comparison.
A verb is `[word, why]`: 0 relative, 1 participle, 2 infinitive, 3 pointer, and from 101 on the linking word that opens its clause. `checked` is not in the page.
In the chapter's JSON `sentences` follows `verses`, made with the labels of `data/john/backbone/NN.tsv` (ADR 0010). The page has them as `Z`. A word is `[verse, number]`. A sentence has `id` (the place of its first word), `main` (its main verbs), `clauses` (`words`, `depth`, and under a linking word of its own `link`, `kinds`, `note`, `checked`) and `verbs` (every other verb form and `why` it is not a main verb). `why` is `link`, `relative`, `participle`, `infinitive` or `pointer` (ἰδού, ἴδε, δεῦτε, δεῦρο beside another main verb). Keep the ids stable: a reader's record points at them.
Its structure comes from `sources/syntax.tsv`, which `tools/john/syntax.py` makes by rules and corrections by place. A full stop always ends a sentence. The build refuses a `syntax.tsv` that does not fit the Greek text. The kinds are written for each place by Claude models and not checked by a teacher. In 61 of 619 places more than one kind is right.
User state: localStorage, one record per chapter, `tripla-john-N` (N from 1 to 21), `tripla-lang` for the language (ADR 0006), `tripla-review` for the reviews (ADR 0012), `tripla-saved` for the day of the last copy in a file (ADR 0013), `tripla-place` for the verse where the reader stopped (ADR 0014), and `tripla-sound`, `on` or absent, for the sounds (ADR 0015). The last three are not work. Keep `tripla-john-N` compatible, because it holds the author's translation. The page does not touch `prolog-jana-v1`, the key of the first page.
In a record `open` lists the opened verses (from 0). In the page `S` is the state of the open chapter, and `S.open[v]` is true or false. A change marks its verse in `S.text` or `S.eyes`, then calls `save()`, which is `store()` and `notice()`.
`mine[v]` is the verse's text. Records and files of older pages also have `links`: they are ignored, and the next save of the chapter drops them.
At a new address the storage will be empty: the work is carried over with "My work", by saving it to a file and opening the file there (ADR 0007).
A file holds `mine` of every chapter with text and the reviews (`review.items`), never the opened verses, the language, the sound or the count of the day. A file without `review` leaves the reviews here alone (ADR 0013). Opening one replaces the whole work or changes nothing, and stores it with `store()`, like any other change. It replaces only the work that the reader was asked about or has a copy of: `offer()` compares `work()` before it goes on. What waits (reading, saving, sharing) checks `live(t)` before it touches the dialog. `parse()` refuses a file with anything wrong in it. Keep files of version 1 readable, because they may be the only copy.

`tripla-review` has `items`, by id (`w:` + dictionary form, `f:` + chapter:verse:word, `s:` + sentence id) the step (0 to 3) and the day of the next review, and `today`, a day and how many items were answered on it. Change it only through `mark()`, which applies a change to what the storage holds at that moment. An id that the data does not have is passed over and stays.
The exercises ask about the chapter `E`, never `C` or `T`: in a review it is the chapter of the item, and the open one stays as it is. `review()` gives an exercise a single item as `one`.

What a teacher may correct in the exercises is in three lists in the page: `RULES` (what else a form can be, one line for each rule), `SYNONYMS` (words that never meet in one round of pairs) and `LEFT_OUT` (words that are not taken apart).
A correction starts with the tests: `tests/forms_by_hand.py`, where forms are written out without rules, then `tests/grammar.py`.

## Next
1. The teacher's corrections to the UBG links, the hints and the rules of the forms.
2. A new reader in Go, templ and htmx that uses these files; later a space shared by student and teacher. Tripla stays free of charge.
   The Septuagint later: its numbering differs, and in places so does its text.

This is a side project with limited time. Suggest small steps.
