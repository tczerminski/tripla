# 0007. The reader's work in a file

Status: accepted; the links of the own translation are removed by [0008](0008-own-translation-is-plain-text.md), the reviews are added by [0013](0013-reviews-in-the-file.md)
Date: 2026-12-22

> Since ADR 0008 a chapter in a file holds only `mine`. The example below shows a file of an older page; its `links` are ignored.
>
> Since ADR 0013 a file also holds the reviews, under `review`. "Work" below then means both, and a file without any text can still be opened if it has reviews.

## Context

The own translation was only in the storage of one browser. Clearing the browser's data or changing the device lost it, and a teacher could not see it. "Copy my translation" copies the text of one chapter, without the links, and nothing could put it back.

The page is opened from disk and has no server. A browser does not tell a page whether a download succeeded. Some browsers (Chrome and Edge on a computer) also let a page open the system's "Save as" window, and there the page learns that the file was written.

## Options

What happens to the work that is already here when a file is opened:

1. **Merge verse by verse, with a choice where the two differ.** Nothing is lost, but the reader may have to answer for hundreds of verses, and the choice needs a screen of its own.
2. **Ask to save the current work, then replace all of it.** One question, and the result is exactly the file. The saved file is the way back.
3. **Replace one chapter at a time.** Less is at stake each time, but moving to another device takes up to 21 rounds, and the result is a mixture that no file holds.

Where the work goes: to a file, or to a server. A server would need accounts, upkeep and care for other people's texts, and the page would no longer work from disk alone.

How the file is saved:

1. **Download only.** It works everywhere and is one way to test. The reader cannot pick the place, and the page never knows whether the copy exists.
2. **The "Save as" window only.** Both of those are solved, but Safari, Firefox and phones could not save at all.
3. **The window, with the download as fallback.** Two ways to test, and no setting for the reader.

## Decision

Ask to save and then replace, with files and no server; saving through the window, with the download as fallback. The dialog "My work" saves the file, opens it, and hands it to the system's share window where the browser can share files.

**The file.** `tripla-john-YYYY-MM-DD.txt`, with JSON inside:

```json
{
  "format": "tripla",
  "version": 1,
  "saved": "2026-12-22T16:00:00.000Z",
  "chapters": {
    "6": {
      "mine": ["..."],
      "links": [["1", "4,5"]]
    }
  }
}
```

- It is a `.txt`, because messengers and phones take text files more readily than `.json`.
- It holds every chapter with text, also work that the browser could not store. Text of spaces only does not count.
- Opened verses and the language are left out: a file from someone else must not uncover a translation or switch the page.
- A chapter that could never be read from the storage is named in the dialog as not in the file. That holds even if something was typed in it since. The new text is then in the file, but the rest of the chapter is not, and the warning errs on the safe side.

**Saving.** With the window the reader picks the place and the page learns that the copy is there, so it says "Saved" and goes on without asking. It says so only after the file has been written and closed. Closing the window is not an error and changes nothing. If the window or the writing fails for another reason, the file is downloaded.

**A file is checked whole before anything changes.** One wrong place refuses all of it, and so does text that is not UTF-8, because its letters would be lost without a word. A record in the storage is treated more gently, and whatever is sound in it is used, because it is the only copy. Unknown extra keys are ignored, and a missing or odd date is not shown.

**Asking.** With no work here the file opens at once. Otherwise the page offers to save first. After a download it also asks whether the file is there, because it cannot see that itself.

**A file replaces only the work that the reader was asked about, or has a copy of.** Before replacing, the page compares the work here, and which chapters could not be read, with what the question showed or the copy holds. If they differ, nothing is replaced and the question returns. The work can differ because of another tab, or because a chapter that could not be read now can. If any chapter cannot be read when the reader answers, the file is refused, even if the page still holds an older text of it and the next reading would work: another tab may have saved something there since, and nobody was asked about it.

**What ends late does nothing.** Reading a file, saving and sharing take time. If the reader has meanwhile chosen another file, gone to another step or closed the dialog, the result is dropped.

**All or nothing, through the same saving as any other change** (ADR 0006). The chapters of the file are held as if every verse had just been changed here, and are then stored. If any write is refused, the chapters held before return to memory and the old records to the storage, byte for byte. A chapter that had no record keeps an empty one. Another tab may have read the new record in between, and it lets go of that text only when it finds a record, not when the record is gone. The new records are removed before the first old one is put back, because a full storage has no room for both.

**A chapter that is not in the file gets an empty record**, not a missing one. Another tab takes a missing record for a loss and would write its old text again.

## Consequences

- The translation can be moved to another browser, device or address, and sent to a teacher, with its links.
- Work from two devices cannot be joined: the file opened last replaces everything. If a teacher is to send corrections back into work that has gone on meanwhile, option 1 should be weighed again.
- After a file is opened all published translations are covered again, also on the reader's own new device.
- If the storage also refuses to take an old record back, that chapter stays in memory as unsaved. The bar names it, and the next save that works stores it.
- Another tab keeps the verses it has not been able to save, and takes the rest from the file.
- Saving to a file does not remove the notice about unsaved work: the browser still does not store it, and after a download the page cannot know that the file was kept.
- After a refused opening up to 21 empty records can stay in the storage. They hold no work and are not counted.
- If writing fails after the reader has picked a place, the system may leave an empty file there beside the download.
- A later change of the file's shape needs a new `version`. This page refuses versions it does not know.
