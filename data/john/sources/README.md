# Sources for the Gospel of John

Extracts of John, made by `python3 tools/john/extract.py`. Don't edit them by hand.

Each download is pinned to an upstream commit, so that a later upstream change cannot alter the text or renumber words under the links and hints. To move to a newer commit, change it in `tools/john/extract.py` and here, run the script and read the diff.

| File | Upstream file | Pinned commit | Licence |
|---|---|---|---|
| `nestle1904.tsv` | `morph/Nestle1904.csv` in [biblicalhumanities/Nestle1904](https://github.com/biblicalhumanities/Nestle1904) | `713f28a3b7d4d66132f5aa809fa223fe79762e5d` | text in the public domain, morphology [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `sblgnt.tsv` | `data/sources/SBLGNT.tsv` in [Clear-Bible/Alignments](https://github.com/Clear-Bible/Alignments) | `c99bd0ae6946775f932517656308ca19fc706921` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `bsb.tsv` | `data/eng/targets/BSB/nt_BSB.tsv` in the same repository | `c99bd0ae6946775f932517656308ca19fc706921` | public domain |
| `bsb-links.json` | `data/eng/alignments/BSB/SBLGNT-BSB-manual.json` in the same repository | `c99bd0ae6946775f932517656308ca19fc706921` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `ubg.tsv` | `formats/csv/PolUGdanska.csv` in [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases) | `59b18c5af5845728c275d5b7178ad0d024172b1f` | [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) ([statement](https://ebible.org/polubg/copyright.htm)) |
| `syntax.tsv` | made from `Nestle1904/lowfat/04-john.xml` in [Clear-Bible/macula-greek](https://github.com/Clear-Bible/macula-greek) | `8423afe47b9e8f24b7772e808af45c7159a6fe7e` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

## Parsing column

The parsing codes are read from `func_morph`, not `form_morph`: the former separates middle from passive by meaning, the latter does not. 44 words of John differ.

## Sentences and clauses

`syntax.tsv` has one row for each word, in the order of the text:

| Column | Meaning |
|---|---|
| `chapter`, `verse`, `word` | the place of the word, as in Nestle 1904 |
| `sentence` | number of the sentence within John |
| `clause` | number of the clause within the sentence, in the order of first words |
| `parent` | the clause it hangs on, empty for one that hangs on none |
| `role` | `main`: the finite verb of a main clause; `verb`: of a dependent clause; `relative`: of a relative clause or another one that stands for a noun; `pointer`: "look" or "come" beside the main verb of its clause; `link`: the word that opens a dependent clause; else empty |

The rules are in `tools/john/syntax.py` and the reasons in [ADR 0010](../../../docs/adr/0010-sentences-from-syntax-trees.md). The extract is refused if the trees have other words than `nestle1904.tsv`.

## Credit

- Nestle 1904, morphology by Ulrik Sandborg-Petersen, based on the work of Maurice A. Robinson.
- Bible Word Alignments, © 2022 Clear Bible, Inc. The links between the SBLGNT and the Berean Standard Bible are by Biblica and Clear Bible.
- SBL Greek New Testament, © 2010 Society of Biblical Literature and Logos Bible Software.
- [Berean Standard Bible](https://berean.bible/).
- Uwspółcześniona Biblia Gdańska, © 2018 [Fundacja Wrota Nadziei](https://wrotanadziei.org/).
- The syntax trees are © 2022-2024 [Biblica, Inc](https://biblica.com).
- The alignment data and the syntax trees ask to be credited as: MACULA Greek Linguistic Datasets, available at https://github.com/Clear-Bible/macula-greek/.

## Changes from upstream

- Only John is kept, and all text is in Unicode NFC.
- `syntax.tsv` is not a copy of the trees. It keeps only which words form a sentence and a clause, by rules that differ from the trees (γάρ, direct speech) and with corrections by place. These changes are not by Biblica or Clear Bible.
- `bsb-links.json` keeps only the `source` and `target` of each record.
- `ubg.tsv` has the columns `chapter`, `verse` and `text`. The words and punctuation are unchanged, as the licence requires.
- `bsb-links.json` itself is not corrected. The chapters built from it differ from the published links: word numbers are converted from the SBLGNT to Nestle 1904, adjacent words with the same link are joined, and the links of the verses listed in `../links-en/corrections.tsv` are replaced. These changes are not by Biblica or Clear Bible.
