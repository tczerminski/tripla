# 0012. What went wrong comes back on later days

Status: accepted
Date: 2026-12-23

## Context

The three exercises of "Check yourself" (ADR 0009, ADR 0011) forgot everything when they were closed. A word that went wrong came back in the next round at best, minutes later, when it is still in short memory. Whether it is known a week later was never asked.

Practice that is spread over days, and in which the answer has to be recalled, leaves more behind than the same practice in one sitting. For that the page has to remember what went wrong and when to ask again.

ADR 0009 stored nothing, because a history needs a record, a place in the work file and rules for several tabs. This decision takes on the record and the rules for tabs. The place in the work file is a decision of its own (ADR 0013).

## Options

What enters:

1. **Every word and form of a chapter**, like a pack of cards. Complete, but it asks for hundreds of things that are known already.
2. **What the reader chooses.** One more decision at every word.
3. **What went wrong in an exercise.** Nothing to choose, and the review stays small.

When it comes back:

1. **An interval computed for each item** from its whole history, as programs for flash cards do. It fits each item better, but it needs a history, and nobody can say why a word comes on a given day.
2. **Fixed gaps of growing length.** One number for each item, and the page can say in plain words what happens next.

How much at a time: everything that is due, or a portion.

What is stored when an answer is given: the whole result as the page sees it, or the change applied to what the storage holds at that moment.

How a review asks about a chapter that is not the open one: by opening that chapter, or by telling the exercises which chapter they are about.

## Decision

**The first wrong answer in an exercise puts the word, form or sentence into the record**, at once and not at the end of the round, so that a round left midway counts too. Right answers in the exercises change nothing.

**Four steps, with gaps of 1, 3, 7 and 21 days.** An item answered without a mistake goes up a step. After the fourth right answer in a row, the last one after three weeks, it counts as known and leaves the record. A mistake takes it back to the start. The gaps are a plain choice and not the result of a measurement; they stand in one line of the page (`GAPS`).

**At most ten items a day**, the oldest first, with room for each kind: up to three sentences, three forms and four words, then more words and forms. Without the limit a week away would end in a review that nobody begins. Without the room one kind could push out the others for days. The reader may go on after the ten; the page does not ask for it.

**The kinds are mixed and in random order**, and a word is shown in another verse each time, so that neither the order nor the surroundings give the answer.

**A word is asked with four meanings**, for the reason given in ADR 0009: the page can judge the answer. The three others come from the same chapter and share no word with the right one. Beside a verb they are verbs, because "to …" alone would tell.

**A wrong item is asked once more in the same review**, after two others. That is practice: it changes nothing in the record.

**Forms with the same letters are one item.** λέγει stands in most chapters and would otherwise be learned many times over.

**The record** is one key, `tripla-review`:

```json
{
  "items": {
    "w:φῶς": [
      0,
      "2026-12-24"
    ],
    "f:3:16:3": [
      1,
      "2026-12-26"
    ],
    "s:3:16:1": [
      3,
      "2027-01-13"
    ]
  },
  "today": [
    "2026-12-23",
    4
  ]
}
```

- An item is a word by its dictionary form, a form by its place, or a sentence by its id. Its value is the step and the day of the next review. `today` is a day and how many items had their first answer in a review on it.
- Days are those of the reader's calendar, written as text and counted as calendar days. With moments in time an item answered in the evening would not be due the next morning, and a change to summer time would move it by a day.
- It is read as gently as the chapters are: what is sound is used and the rest is passed over. An id that this data does not have stays in the record, because a later version may have it.
- A day further ahead than the gap of its step means that a clock was wrong. The item counts as due.

**Changes are stored, not results.** Every answer is a change that is applied to the record as it stands in the storage at that moment, so two tabs do not undo each other. If the storage fails, the changes wait in the page and are applied when it works again. A right answer to an item that another tab has answered in the meantime changes nothing. A record that cannot be read is never written over. There is no notice about it, unlike for the translation: what would be lost is practice, not the reader's text.

**The exercises are told which chapter they are about** (`E`). The chapter behind the dialog stays open and untouched. Opening the chapter of each item instead would move the text, the address and the history, and an own translation typed or stored at the wrong moment could land in another chapter.

**The review uses the exercises that exist.** "Take a word apart" and "Find the backbone" take a single item and report to the review, so a correction of their rules counts in both.

**A number in the header, and nothing more.** It says how much there is today and goes away when it is done. No points, streaks or badges, as in ADR 0011.

## Consequences

- A mistake that was only a slip costs four reviews. There is no way to take an item out by hand.
- An item that is known can enter again with its next mistake, from the start.
- With a clock that was set ahead and then back, an item can become due before its gap has passed. At the last step it can then leave the record with one more right answer, without the three weeks. The page has no other clock to check against.
- After a long break the oldest items come first, ten a day, and the others wait. The page says how many.
- A correction of the data can move the place of a form or a sentence. Its item is then passed over, or points at another word.
- Opening the page takes 1 to 4 ms longer on a laptop, by the size of the record (81 to 86 ms, medians of 30). The places of all words are listed by their dictionary form alone; whether an exercise asks a word is looked up only for those in the record. Without a record nothing is listed.
- The review adds about 12 kB (0.6%) to `index.html`.
- In the header the gaps between the buttons are smaller from 1341 to 1499 px while there is a number, so that they stay in one row beside the title.
