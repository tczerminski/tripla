# 0006. The whole Gospel in one page

Status: accepted
Date: 2026-12-22

## Context

The page held John 1:1-18, while `data/john/` already had the whole Gospel with links and hints (ADR 0001). The reader in Go that should use this data does not exist yet, so nobody could read it.

The page is opened from disk, without a server, and a browser does not let such a page fetch other files. It also keeps the reader's own translation in the browser's storage, and nothing else has a copy of that.

## Options

1. **One file with all chapters**, about 2 MB.
2. **One file for each chapter.** Small files, but the code and the look are repeated 21 times or moved to files beside them, and the page can no longer be passed on as one file. Every change of chapter loads a new page.
3. **Wait for the reader in Go.** No work now, and no reader for the hints until then.

## Decision

Option 1. `python3 tools/build_data.py` writes the 21 JSON files into `index.html`, in a shorter notation. It replaces only the data and leaves the rest of the file alone.

The address names the place: `#6` is a chapter, `#6:44` a verse. Back, forward and bookmarks therefore work without a server.

**One record for each chapter.** Chapter N is saved under `prolog-jana-v1-N`, so saving one chapter cannot damage another. The language has its own key, `prolog-jana-v1-lang`.

**Chapter 1 keeps the old key**, `prolog-jana-v1`, and its format. In 1:1-18 the verses and the Greek words have the same numbers as before, so an old record opens as it is. A conversion would be one more step at which a translation could be lost.

**The storage counts, not the memory.** A chapter is read from the storage each time it opens, because a second tab may have saved newer text. Only a chapter whose last save failed is held in memory, until the page is closed or reloaded.

## Consequences

- The file has 1.99 MB, or 0.41 MB compressed with gzip. Only the open chapter is drawn, so the size of the Gospel does not slow down typing or pointing.
- The Gospel is in the repository twice, as JSON and in the page. A test fails when the two differ.
- The page has one verse on a line of its data, so a diff shows which verses a correction changed.
- The notes on words of 1:1-18 are gone; the hints replace them. The meanings now come from `meanings.tsv`.
- Two tabs open on the same chapter still overwrite each other: the one that saves last wins.
- If the page is ever served over a network to many readers, or gets a second book, one file for each chapter should be weighed again.
