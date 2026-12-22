# 0008. The own translation is plain text

Status: accepted
Date: 2026-12-22

## Context

The reader could link the words of their own translation to the Greek ones, with a "Link" button in the bottom bar. A linked word was lit together with its Greek word, and a thread joined them, as in the published translations.

The published links are data; these had to be made by hand, word by word, and kept in step with a text that changes. That took a mode of its own for clicking, a copy of the text laid over the field so that single words could be lit, and a comparison of the old and the new text at every keystroke to carry the links over. Records, files and the merging between tabs held links beside the text.

## Options

1. **Keep it.** The reader can compare word by word, and all of the above stays.
2. **Hide it behind a setting.** The page looks simpler, but none of the code goes, and there is one more state to test.
3. **Remove it.** The own translation is a plain text field.

## Decision

Option 3. The links between the Greek and the published translations (UBG and BSB) stay as they are, with their highlighting and threads.

**Records and files hold only the text.** A record is `{open, mine}`, and a chapter in a file is `{mine}`.

**Older data keeps its text.** A record or a file with links is read, and the links are ignored whatever they hold. The page writes nothing just to remove them: a record loses its links with the next save of its chapter. The file stays at version 1, because a new version would gain nothing for a page that ignores what it does not know.

## Consequences

- Links that were made before are lost, chapter by chapter, with the next change there, or all at once when a file is opened.
- A click on an own word only puts the caret there. Pointing at one lights nothing.
- A change of links alone, by an older page in another tab, does not count as a change of the work.
- An older copy of the page refuses a new file, because it wants `links` in every chapter. The new page opens both.
- If linking own words ever returns, the numbering of the Greek words is still there to link to; the links themselves would have to be made again.
