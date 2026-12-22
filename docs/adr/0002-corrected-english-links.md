# 0002. Published English links, converted and corrected

Status: accepted; what it says of the page is changed by [0006](0006-whole-gospel-in-one-page.md)
Date: 2026-12-22

> Since ADR 0006 `tools/build_data.py` does not read the corrections. It takes the finished links from the JSON, so the page shows the corrections of the whole Gospel, and it has to be generated again after any of them.

## Context

The links between the Greek and the Berean Standard Bible (BSB) are published by Clear Bible under CC BY 4.0. They number the words of the SBL Greek New Testament, while the data uses Nestle 1904. The two editions differ in the number of words in 65 verses of John.

Reading the links against the Greek showed that some are wrong at source. In 17:23 and 5:29 words point to the wrong Greek; 14:13 has no links at all. A learner who points at a word and is shown the wrong one learns something false.

## Options

1. **Use the links as published.** No work, and known errors stay.
2. **Make all links again.** Full control, but good published work is thrown away and new mistakes come in.
3. **Convert the numbers, and correct single verses in a separate file.**

## Decision

Option 3. `tools/john/align.py` matches the words of the two editions in order, first by their written form and then by lemma. A word without a match gets no link and is reported, never guessed.

`data/john/links-en/corrections.tsv` replaces the links of a whole verse. The published file is not edited, so what was changed stays visible, and a later upstream version can be compared with it.

A correction must differ from the published links; a test refuses useless rows. One construction gets one treatment in the whole Gospel, for example μή in a question is linked to the word that opens the question.

## Consequences

- The licence asks that changes be stated. `data/john/sources/README.md` does so.
- `tools/build_data.py` reads the same corrections, so `index.html` shows them in 1:8, 1:14, 1:15 and 1:18. After a new correction in 1:1-18 the page has to be generated again; a test fails until it is.
- If upstream corrects its links, rows here become useless and the test names them.
