# Tripla

A reader for learning Koine Greek. It sets the Gospel of John in three columns: the Greek text, a Polish or English translation, and your own translation, which you write as you go.

The name is Greek τριπλᾶ, "threefold". It follows Origen's Hexapla, which set the Old Testament in six parallel columns.

## How it works

- **Point at a word** in any column and its counterpart lights up, with a thread drawn between the two. The bar at the bottom shows the Greek word's dictionary form and parsing.
- **Try it yourself first.** The published translation starts hidden, and the eye icon uncovers it one verse at a time. Word meanings are hidden too, every time the page opens.
- **Ask for a hint.** Many verses have one or more under your own translation: what to notice, and what to watch out for. A hint lights the Greek words it is about and never translates them.
- **Your translation stays with you.** It is saved only in your browser, and the bar warns you if the browser cannot save it. "Copy my translation" copies the text of the open chapter.
- **Check yourself.** Two exercises on the words of the open chapter, and one on its sentences. "Match the pairs" sets six Greek words beside eight meanings. "Take a word apart" asks about a form in its verse, one question at a time: part of speech, case, tense and so on. Many Greek forms can be more than one thing, so every answer that the form allows is right, and the page says what else it can be; a rare further parsing can still count as wrong.
- **Find the backbone.** A third exercise in "Check yourself", on whole sentences. First find the main verb, then say what each linking word brings in: a purpose, a result, a reason and so on. A wrong answer gets its own reason, and the sentence comes back later in the round. Where scholars read a link in more than one way, each of these answers is right. At the end the clauses stand under one another, each with what it does, and below them the translation, with the main verbs in red.
- **Review what went wrong.** A word, form or sentence that goes wrong in an exercise comes back the next day in "Today's review", from whatever chapter it is. Answered right, it comes again after 3, 7 and 21 days, and then it counts as known; a mistake takes it back to the start. A day asks for ten at most, and a small number in the header says how many there are.
- **Hear the result.** "Sound: off" under the exercises turns on a quiet sound for a right answer and another for a wrong one. The sounds are off until you ask for them, and say nothing that you cannot also see.
- **Keep a copy, or send it.** "My work" saves the translation of all chapters and your reviews to a file, and shares that file where the browser can. Chrome and Edge on a computer ask where to save it; other browsers put it among your downloads. Opening a file replaces your whole translation and your reviews, so the page first offers to save what you have. A file from an older version of the page has no reviews and leaves yours alone. If two weeks have passed without a copy, the end of a review reminds you. Published translations stay covered: the file does not say which verses you have opened.
- **Go to any place.** Choose a chapter at the top, or write it in the address: `index.html#6` opens chapter 6 and `index.html#6:44` scrolls to a verse. Without a place in the address the page opens where you stopped reading.

## Running it

Open `index.html` in a browser. There is nothing to install; only the fonts come from the network (Google Fonts).

## The data

`data/john/` holds the whole Gospel of John: one JSON file per chapter, with the Greek, its parsing and meanings, both translations with word links, and short hints on what to notice in a verse and what to beware of. The page holds a copy of it. After a correction, build the JSON and then the page with Python 3:

```sh
python3 tools/john/build.py
python3 tools/build_data.py
```

The first script lists the words that have no counterpart in a translation. Those lines are expected.

The data also holds the sentences of each chapter: which verb is the main one, which clauses hang on it, and what each linking word (ὅτι, ἵνα, εἰ and others) says, such as purpose or reason. "Find the backbone" asks about them.

The JSON and the data inside `index.html` are generated. Corrections go into the tables beside it: `links-pl/`, `links-en/corrections.tsv`, `hints/`, `backbone/`, `meanings.tsv` and `topics.txt`. See the [glossary](docs/glossary.md), the [gotchas](docs/gotchas.md) and the [decisions](docs/adr).

## Accuracy

The links between the Greek and the Polish text, the word meanings and the hints were prepared by Claude, an AI model, and no teacher has checked them yet. The same is true of the corrections to the English links, on the page and in `data/john/`, and of the rules in "Check yourself" that say what else a form can be. The kinds of link between clauses (purpose, reason and so on) are made by Claude too: several Claude models read each place independently, and their answers were compared with the words that the translators of the BSB and the UBG chose. In 61 of 619 places more than one kind is right, and the data gives them all. No teacher has checked the kinds, nor the rules that divide the text into sentences and clauses. Corrections are welcome.

## Sources and licences

The code is under the [MIT licence](LICENSE). It does not cover the Bible texts and alignment data in `data/`, nor their copies inside `index.html`. Those keep their own licences:

| Source | Used for | Licence |
|---|---|---|
| [Nestle 1904](https://github.com/biblicalhumanities/Nestle1904), morphology by Ulrik Sandborg-Petersen, based on the work of Maurice A. Robinson | Greek text and parsing | text in the public domain, morphology [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Uwspółcześniona Biblia Gdańska, © 2018 [Fundacja Wrota Nadziei](https://wrotanadziei.org/), from [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases) | Polish translation, text unchanged | [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) |
| [Berean Standard Bible](https://berean.bible/) | English translation | public domain |
| [Bible Word Alignments](https://github.com/Clear-Bible/Alignments), © 2022 Clear Bible, Inc. | links between the Greek and the English text, adjacent words merged; links corrected in some verses, on the page and in `data/john/` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| SBL Greek New Testament, © 2010 Society of Biblical Literature and Logos Bible Software, from the same repository | matching the alignment's word numbers to the Nestle 1904 text | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [MACULA Greek](https://github.com/Clear-Bible/macula-greek), © 2022-2024 [Biblica, Inc](https://biblica.com) | syntax trees of the Nestle 1904 text, from which the sentences and clauses are made by rules of this project | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

The alignment data and the syntax trees ask to be credited as: MACULA Greek Linguistic Datasets, available at https://github.com/Clear-Bible/macula-greek/.
