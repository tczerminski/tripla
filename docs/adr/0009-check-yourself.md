# 0009. Two exercises on the words of a chapter

Status: accepted
Date: 2026-12-23

## Context

The page helps with reading: it shows a word's parsing and meaning when asked. It never asks anything back, so the reader cannot tell what they already know. The data holds enough to ask: every Greek word has its dictionary form, its parsing and a short meaning.

Two things make the questions harder than they look:

- **Meanings overlap.** λέγω and λαλέω both have "to speak". Asked side by side, one of two good answers would count as wrong.
- **Forms are ambiguous.** ἁμαρτίας is a genitive singular or an accusative plural. The data has only the parsing that fits the verse.

## Options

For the words:

1. **Recall**: show a Greek word, and the reader types or says its meaning. This trains memory most, but the page would have to judge free text, or trust the reader's own verdict.
2. **Pairs**: match Greek words with meanings that are all in sight. Easier, and the page can judge every answer.

For the forms:

1. **Only the parsing of this verse is right.** Simple, but it calls a correct reading of the form wrong, and teaches the reader to distrust what they know.
2. **Every parsing that the form allows is right**, and the page says what else the form can be.
3. **Ask only about forms with one parsing.** Nothing to explain, but the common endings, which most need practice, would never come up.

For the results:

1. **Keep a history** in the storage, to bring back weak words on later days.
2. **Store nothing.**

## Decision

"Check yourself" in the header opens two exercises on the words of the open chapter.

**Pairs come before recall.** A reader who meets a chapter's words for the first time can recognise them before they can recall them, and pairs need no judgement of free text. No two of the eight words in a round share a word of their meanings, small words aside. A word left out for this comes in a later round.

**Every parsing that the form allows is right.** These are the parsings met for the same letters anywhere in John, and those that a table of rules in the page gives (`RULES`), one line for each. The rules apply also to what a rule has given. The next questions follow the answer chosen, and at the end the page shows the parsing in the verse.

**Nothing is stored.** The results are practice, not work. A history would need a record of its own, a place in the work file and rules for merging between tabs, before it is known whether the exercises are used.

## Consequences

- A correction by a teacher to a rule is a change of one line in `RULES`, with its test.
- No teacher has checked the rules yet. A rare further parsing that neither John nor the rules have still counts as wrong.
- The rules do not look at the sentence. A parsing that the form allows but the verse excludes is accepted, and the page then shows the one in the verse.
- Weak words come back within a visit to the exercise, not on another day. Entering an exercise from the choices starts it anew.
- Building the table of forms met in John takes about 20 ms on a laptop, each time the page opens.
- Recall can be added later as a third exercise.
