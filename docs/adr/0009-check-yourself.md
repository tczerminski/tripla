# 0009. Two exercises on the words of a chapter

Status: accepted; "Nothing is stored" is superseded by [0012](0012-review-on-later-days.md)
Date: 2026-12-23

## Context

The page helps with reading: it shows a word's parsing and meaning when asked. It never asks anything back, so the reader cannot tell what they already know. The data holds enough to ask: every Greek word has its dictionary form, its parsing and a short meaning.

Two things make the questions harder than they look:

- **Meanings overlap.** λέγω and λαλέω both have "to speak". Asked side by side, one of two good answers would count as wrong.
- **Forms are ambiguous.** ἁμαρτίας is a genitive singular or an accusative plural, and αἰώνιον can be any of the three genders. The data has only the parsing that fits the verse.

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

**Pairs come before recall.** A reader who meets a chapter's words for the first time can recognise them before they can recall them, and pairs need no judgement of free text. No two of the eight words in a round share a word of their meanings, small words aside. Near synonyms whose meanings share no word, such as κλέπτης "thief" and λῃστής "robber", stand in a list (`SYNONYMS`) and are kept apart too. A word left out for this comes in a later round.

**Every parsing that the form allows is right.** These are the parsings met for the same letters anywhere in John, and those that a table of rules in the page gives (`RULES`), one line for each. The rules apply also to what a rule has given. The next questions follow the answer chosen, and at the end the page shows the parsing in the verse.

**Words that dictionaries disagree about are not taken apart.** φίλος is tagged as an adjective, but it is also listed as the noun "friend", so "What is it?" has no one answer. These words stand in a list (`LEFT_OUT`) and stay in the pairs.

**Nothing is stored.** The results are practice, not work. A history would need a record of its own, a place in the work file and rules for merging between tabs, before it is known whether the exercises are used.

## Consequences

- A correction by a teacher is a change of one line in `RULES`, `SYNONYMS` or `LEFT_OUT`, with its test.
- No teacher has checked these lists yet. A rare further parsing that neither John nor the rules have still counts as wrong, such as πιστεύῃ as a 2nd person singular middle.
- The rules are checked against a table of forms written out by hand (`tests/forms_by_hand.py`), because tests with the same rules as the page would repeat its mistakes.
- The rules do not look at the sentence. A parsing that the form allows but the verse excludes is accepted, and the page then shows the one in the verse.
- Weak words come back within a visit to the exercise, not on another day. Entering an exercise from the choices starts it anew.
- The table of forms met in John is built at the first "Take a word apart" (about 25 ms on a laptop), so that opening the page costs nothing more.
- Recall can be added later as a third exercise.
