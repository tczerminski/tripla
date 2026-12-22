# 0007. The reader's work in a file

Status: accepted
Date: 2026-12-22

## Context

The own translation was only in the storage of one browser. Clearing the browser's data or changing the device lost it, and a teacher could not see it. "Copy my translation" copies the text of one chapter, without the links, and nothing could put it back.

The page is opened from disk and has no server. A browser does not tell a page whether a download succeeded.

## Options

What happens to the work that is already here when a file is opened:

1. **Merge verse by verse, with a choice where the two differ.** Nothing is lost, but the reader may have to answer for hundreds of verses, and the choice needs a screen of its own.
2. **Ask to save the current work, then replace all of it.** One question, and the result is exactly the file. The saved file is the way back.
3. **Replace one chapter at a time.** Less is at stake each time, but moving to another device takes up to 21 rounds, and the result is a mixture that no file holds.

Where the work goes: to a file, or to a server. A server would need accounts, upkeep and care for other people's texts, and the page would no longer work from disk alone.

## Decision

Option 2, with files and no server. The dialog "My work" saves the file, opens it, and hands it to the system's share window where the browser can share files.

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

**A file is checked whole before anything changes.** One wrong place refuses all of it. A record in the storage is treated more gently, and whatever is sound in it is used, because it is the only copy. Unknown extra keys are ignored, and a missing or odd date is not shown.

**Asking.** With no work here the file opens at once. Otherwise the page offers to save first, and then asks whether the file is there, because it cannot see that itself. If the work has changed since that copy was made, in another tab for example, nothing is replaced and the first question returns.

**All or nothing, through the same saving as any other change** (ADR 0006). The chapters of the file are held as if every verse had just been changed here, and are then stored. If any write is refused, the chapters held before return to memory and the old records to the storage, byte for byte. The new records are removed before the first old one is put back, because a full storage has no room for both. A record that cannot be read could not be put back, so then nothing is replaced at all.

**A chapter that is not in the file gets an empty record**, not a missing one. Another tab takes a missing record for a loss and would write its old text again.

## Consequences

- The translation can be moved to another browser, device or address, and sent to a teacher, with its links.
- Work from two devices cannot be joined: the file opened last replaces everything. If a teacher is to send corrections back into work that has gone on meanwhile, option 1 should be weighed again.
- After a file is opened all published translations are covered again, also on the reader's own new device.
- If the storage also refuses to take an old record back, that chapter stays in memory as unsaved. The bar names it, and the next save that works stores it.
- Another tab keeps the verses it has not been able to save, and takes the rest from the file.
- Saving to a file does not remove the notice about unsaved work, because the page cannot know that the file was kept.
- A later change of the file's shape needs a new `version`. This page refuses versions it does not know.
