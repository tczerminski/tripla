# 0001. The Gospel of John as one JSON file per chapter

Status: accepted; what it says of the page is changed by [0006](0006-whole-gospel-in-one-page.md)
Date: 2026-12-22

> Since ADR 0006 the page holds the whole Gospel, generated from these files. The page's own copy of the prologue and its narrower meanings, described under Context and Consequences, are gone. The files themselves are unchanged.

## Context

The page `index.html` holds John 1:1-18 inside its own code. The whole Gospel has 21 chapters and 879 verses, and it is prepared for an app that does not exist yet: Go, templ and htmx, later with a space shared by student and teacher. The text, links and hints will be corrected for a long time, by a teacher among others, so a correction must be easy to make, easy to review and impossible to lose.

## Options

1. **One JSON file per chapter**, generated from pinned sources and hand-written tables.
2. **Everything inside `index.html`.** The least change, but a file of about 2 MB tied to a page that is going to be replaced.
3. **A database from the start.** Useful later for what users write. For fixed text it only hides corrections from a diff.

## Decision

Option 1. `python3 tools/john/build.py` writes `data/john/01.json` to `21.json`. Nothing about presentation is in them.

Generated and hand-written files are kept apart. The program only reads the Polish links, meanings, hints and topics, and the corrections of the English links; it writes only the JSON. A teacher's mark or correction goes into the hand-written file, so building again cannot overwrite it.

A Greek word has a lasting address: chapter, verse, and its place in the verse in Nestle 1904, counted from 1. Links and hints point to that address. The sources are pinned to upstream commits, because a word added upstream would silently move every number after it.

Links, meanings and hints start unchecked. Only a teacher's review sets `checked` for links and hints.

## Consequences

- Go reads the files with its standard library.
- A change in one table can change many JSON files. The diff of the JSON shows what a correction really did.
- `index.html` keeps its own copy of the prologue until the new reader replaces it, so for now the prologue exists twice. A test compares the two.
- The page's meanings may be narrower: the table must keep every sense that the page shows, and may add others that later verses need.
- When users' own translations need storing, a database can come beside these files. That would not change this decision.
