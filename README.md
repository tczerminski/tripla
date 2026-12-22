# Tripla

A reader for learning Koine Greek. It sets John 1:1-18 in three columns: the Greek text, a Polish or English translation, and your own translation, which you write as you go.

The name is Greek τριπλᾶ, "threefold". It follows Origen's Hexapla, which set the Old Testament in six parallel columns.

## How it works

- **Point at a word** in any column and its counterpart lights up, with a thread drawn between the two. The bar at the bottom shows the Greek word's dictionary form and parsing.
- **Try it yourself first.** The published translation starts hidden, and the eye icon uncovers it one verse at a time. Word meanings are hidden too, every time the page opens.
- **Link your own words.** Once a verse has your text, click a Greek word, press "Link", then click the words you used for it in your translation.
- **Your translation stays with you.** It is saved only in your browser. "Copy my translation" copies its text, without the links.

## Running it

Open `index.html` in a browser. There is nothing to install; only the fonts come from the network (Google Fonts).

The verse data inside `index.html` is generated. After changing a file in `data/`, or the meanings and notes in `tools/build_data.py`, rebuild it with Python 3:

```sh
python3 tools/build_data.py
```

The script lists the Greek words that have no counterpart in a translation. Those lines are expected.

## The whole Gospel as data

`data/john/` holds the whole Gospel of John for a later version of the reader: one JSON file per chapter, with the Greek, its parsing and meanings, both translations with word links, and short hints on what to notice in a verse and what to beware of. The page still has its own copy of 1:1-18; of these files it uses only the corrections of the English links.

```sh
python3 tools/john/build.py
```

The JSON is generated. Corrections go into the tables beside it: `links-pl/`, `links-en/corrections.tsv`, `hints/`, `meanings.tsv` and `topics.txt`. See the [glossary](docs/glossary.md), the [gotchas](docs/gotchas.md) and the [decisions](docs/adr).

## Accuracy

The links between the Greek and the Polish text, the word meanings, the notes and the hints were prepared by Claude, an AI model, and no teacher has checked them yet. The same is true of the corrections to the English links, on the page and in `data/john/`. Corrections are welcome.

## Sources and licences

The code is under the [MIT licence](LICENSE). It does not cover the Bible texts and alignment data in `data/`, nor their copies inside `index.html`. Those keep their own licences:

| Source | Used for | Licence |
|---|---|---|
| [Nestle 1904](https://github.com/biblicalhumanities/Nestle1904), morphology by Ulrik Sandborg-Petersen, based on the work of Maurice A. Robinson | Greek text and parsing | text in the public domain, morphology [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Uwspółcześniona Biblia Gdańska, © 2018 [Fundacja Wrota Nadziei](https://wrotanadziei.org/), from [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases) | Polish translation, text unchanged | [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) |
| [Berean Standard Bible](https://berean.bible/) | English translation | public domain |
| [Bible Word Alignments](https://github.com/Clear-Bible/Alignments), © 2022 Clear Bible, Inc. | links between the Greek and the English text, adjacent words merged; links corrected in some verses, on the page and in `data/john/` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| SBL Greek New Testament, © 2010 Society of Biblical Literature and Logos Bible Software, from the same repository | matching the alignment's word numbers to the Nestle 1904 text | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

The alignment data asks to be credited as: MACULA Greek Linguistic Datasets, available at https://github.com/Clear-Bible/macula-greek/.
