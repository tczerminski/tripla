# 0006. The whole Gospel in one page

Status: accepted; the links of the own translation are removed by [0008](0008-own-translation-is-plain-text.md)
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

**One record for each chapter.** Chapter N is saved under `tripla-john-N`, so saving one chapter cannot damage another. The language has its own key, `tripla-lang`.

**Nothing is taken over from the first page.** The page of 1:1-18 kept its state under `prolog-jana-v1`. A browser may keep one storage for all pages opened from disk (Chromium does), and the first page cuts a record to its 18 verses when it saves. With a shared key, one click in an old copy would delete 1:19-51. Reading the old record once and converting it was the alternative; the work saved there was not worth the extra code. The old key is neither read nor changed, so an old copy of the page still opens its own work.

**Every save merges verse by verse.** The page remembers which verses were changed in it and are not saved yet. Before it writes a record it reads the one in the storage and takes over every other verse. The same step runs when a chapter opens and when another tab saves the open chapter (the browser's `storage` event). It covers three cases:

- The storage could not be read when the chapter opened, and works later. The text in the record and the text typed since both stay; in a verse that has both, the typed one wins, even if it was typed and deleted again. If the record cannot be read, it is not written over.
- Another tab has saved newer text. It is shown and kept.
- A save has failed. The change stays in memory and is tried again with every later save, in whatever chapter. Until then the bar names the chapters: "Not saved: John 6, 7. This browser cannot store your work. Save it to a file before you close the page." They are named because the unsaved work need not be in the open chapter.

Text and opened verses are remembered apart. Otherwise opening a verse whose text could not be read would save it as empty.

## Consequences

- The file has 1.99 MB, or 0.41 MB compressed with gzip. Only the open chapter is drawn, so the size of the Gospel does not slow down typing or pointing.
- The Gospel is in the repository twice, as JSON and in the page. A test fails when the two differ.
- The page has one verse on a line of its data, so a diff shows which verses a correction changed.
- The notes on words of 1:1-18 are gone; the hints replace them. The meanings now come from `meanings.tsv`.
- What was written on the page of 1:1-18 has to be copied over by hand.
- Two tabs overwrite each other only when both change the text of the same verse and one has not yet seen the other's change. The one that saves last wins.
- The `storage` event between pages opened from disk was checked in Chromium only. In a browser that does not send it, a tab shows the other tab's text after its own next change or when the chapter is opened again. Nothing is overwritten in between, because every save merges.
- Work that is not saved is lost when the page is closed or reloaded. The page warns but does not hold the reader back.
- If the page is ever served over a network to many readers, or gets a second book, one file for each chapter should be weighed again.
