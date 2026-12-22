# Glossary

Names as they appear in the data and the code.

| Term | Meaning |
|---|---|
| **BSB** | Berean Standard Bible, the English translation. In the JSON: `en`. |
| **UBG** | Uwspółcześniona Biblia Gdańska, the Polish translation. In the JSON: `pl`. |
| **Nestle 1904** | The edition whose text and word order number the Greek words. |
| **SBLGNT** | SBL Greek New Testament. Used only to convert the published English links. |
| **word number** (`n`) | A Greek word's place in its verse in Nestle 1904, from 1. |
| **link** | The Greek words behind a piece of a translation. An empty list means no counterpart in this Greek text. |
| **segment** | A piece of a translation that shares one link; one or more words. |
| **correction** | A verse in `links-en/corrections.tsv` that replaces the published English links. |
| **corrected tag** | A lemma (`CORRECTED`) or one word in one verse (`CORRECTED_AT`) that the build changes, because the source is wrong or misleads. |
| **lemma** | A word's dictionary form. |
| **code** | The parsing code from Nestle 1904, such as `V-AAI-3S`; a few are corrected in the build (ADR 0004). |
| **form** | The code in words, in Mounce's terms. |
| **meaning** | A lemma's short dictionary meaning; senses are separated by commas. |
| **hint** | A short remark on a verse that points at a difficulty without translating it. How the reader uncovers it is not decided yet. |
| **notice** | A hint about something worth seeing. |
| **watch-out** | A hint about a place where it is easy to go wrong. |
| **topic** | What a hint is about, from the closed list in `topics.txt`. |
| **checked** | A teacher has confirmed the links of a verse, or a hint. |
