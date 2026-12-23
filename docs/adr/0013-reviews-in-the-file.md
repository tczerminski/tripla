# 0013. The reviews are part of the work, and the page reminds of a copy

Status: accepted
Date: 2026-12-23

## Context

The page keeps what went wrong in the exercises and asks it again on later days (ADR 0012). That record is in one browser only, like the translation, and it grows for months. The work file (ADR 0007) did not hold it, so with a new device or cleared browser data the reviews were gone while the translation came back.

A file helps only a reader who saves one. Nothing told the reader that the last copy was months old, or that there was none.

## Options

Where the reviews go:

1. **A file of their own.** The work file stays as it is, but there are two files to keep and to open, and one is soon forgotten.
2. **The work file, with a new version number.** Clean, but an older page would refuse the file, and the translation in it with the rest.
3. **The work file, with one more key and the same version.** An older page ignores keys that it does not know, so it still opens the translation.

What a file without that key means: no reviews, or nothing said about them.

When to remind: at every opening of the page; in the bar, until a copy is made; or at one quiet moment.

## Decision

**One more key, `review`, beside `chapters`.** `version` stays 1.

```json
{
  "format": "tripla",
  "version": 1,
  "saved": "2026-12-23T16:00:00.000Z",
  "chapters": {
    "6": {
      "mine": [
        "..."
      ]
    }
  },
  "review": {
    "items": {
      "w:φῶς": [
        0,
        "2026-12-24"
      ]
    }
  }
}
```

- The key is there also when there are no reviews. A file without it says nothing about them, and opening it leaves those here alone. That holds for the files of older pages.
- The count of the day is left out: it belongs to a day and a browser, not to the work.
- What is damaged in the record stays out, because a file with one wrong place is refused whole, and such a copy would be none. Items that this data does not know go in, if their id has the right form: another version may know them.
- If the record cannot be read, the key is left out, and "My work" and the end of a review say so. An empty one would delete the reviews wherever the file is opened.

**There is work when there is a translation or at least one item.** A file may hold only reviews. One with neither is refused.

**The rules of ADR 0007 hold for both together.** The reviews of a file are checked as strictly as its chapters. A file replaces only what the reader was asked about, so reviews that have changed since bring the question back. Reviews that cannot be read are not replaced: every answer would then fail, so the page says why at once and does not ask. Where a file has no reviews, those here play no part in the question.

**The reviews are written last**, after all the chapters. If a chapter is refused, their record has not been touched. If they are refused themselves, it is as it was. So there is never an old record of reviews to put back, which a full storage could refuse. Answers that were waiting for the storage go with the reviews that the file replaces.

**The day of the last copy** is kept under `tripla-saved`. Saving, sharing and opening a file count. A download counts too, although the page cannot see whether it was kept: otherwise the reminder would never end in a browser without the "Save as" window. If the day cannot be stored, the file is saved all the same.

**The reminder stands only at the end of a review**, when there is work and no copy from the last 14 days. That is a pause, the work has just grown, and nobody is held up while reading. The button saves at once, and then says what could not be read and is not in the file: a copy with a hole must not pass for a whole one. A day that is still to come is from a clock that was wrong, and does not silence the reminder.

## Consequences

- Translation and reviews move to another device in one file. Work from two devices still cannot be joined: the file opened last replaces both.
- An older page opens a new file without its reviews, and a file saved there has none. Opened here, it changes only the translation.
- A reader who never does a review is never reminded. "My work" shows the day of the last copy.
- A file made for a teacher holds the reader's mistakes too.
- A later change of the steps or of the ids has to keep these files readable.
