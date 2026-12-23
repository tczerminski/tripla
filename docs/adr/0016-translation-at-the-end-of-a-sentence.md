# 0016. "Find the backbone" ends with the translation of the sentence

Status: accepted
Date: 2026-12-23

## Context

"Find the backbone" (ADR 0011) ends with the sentence at a glance: its clauses under one another, the main verbs in red. The reader sees how the Greek is built, but not what it says, and so cannot tell whether the sentence was understood. The exercise serves the translating of a passage, and the translation is where the structure pays off.

The page hides every published translation until the reader asks for it, so that the own attempt comes first. A sentence of the exercise is often only a part of a verse, and some run over several.

## Options

When to show it:

1. **Beside every result**, also a wrong one. The translation shows which verb is the main one and what a link says, so it would give the next answer away.
2. **Behind a button at the end.** Safest for a reader who has not translated the verse, but one more press after every sentence.
3. **At the end, at once.**

How much of a verse to show:

1. **Only the words of the sentence.** Short, but it cuts the text of the UBG, whose licence (CC BY-ND) allows no changed version, and the word order of a translation can leave scraps.
2. **The whole verse, all alike.** True to the text, but the reader has to look for the sentence in it.
3. **The whole verse, with the rest dimmed.**

## Decision

**The translation stands on the last screen, below the tree, and nowhere earlier.** All answers have been given by then, so it is a check and not a help. This holds in the exercise and in "Today's review". It is in the language of the middle column, with its short name beside it.

**Every verse that the sentence touches is shown whole, letter for letter, and what belongs to other sentences is dimmed.** Only the colour differs, so the text stays as published.

**The links decide what belongs.** A segment belongs to the sentence if one of its Greek words does. A segment without a counterpart goes with the one before it. At the start of a verse, and after a segment that ends a sentence (`.`, `?`, `!`, `:` or `;`, with any closing marks behind it), it goes with the next one that has a counterpart, if there is one: in 4:50 of the UBG, "żyje. I uwierzył ten człowiek", the "I" opens the new sentence. A comma, a dash and "…" end nothing. A verse without any counterpart counts as belonging: dimming all of it would say that it does not.

**The counterparts of the main verbs are red**, like the verbs in the tree, so that the two can be laid side by side. The verse numbers are not, because the line below says that red is a main verb. Where something is dimmed, that line says what it is.

**The verse stays hidden in the text.** Its eye is not opened and nothing is stored: the exercise does not decide for the reader what is uncovered there.

## Consequences

- The reader may see a verse that they have not translated yet. This is accepted: they have just worked the sentence out in Greek, and the exercise is their own choice.
- What is dimmed is the translation of neighbouring sentences, and these may be asked later in the round: 264 of the 806 sentences that the exercise asks about share a verse with another of them. This is accepted, because the dimmed part has no tree and nothing red, and a cut verse would be harder to read.
- The division rests on the links, which no teacher has checked. A wrong link dims or reddens a wrong word; the remedy is a correction in `links-pl/` or `links-en/corrections.tsv`.
- Where a main verb has no counterpart, nothing is red: 5:5:1, 13:24:9 and 16:17:9 in the BSB; 5:12:3, 7:36:1, 9:30:7 and 13:24:9 in the UBG.
- A whole verse can be dimmed: in 4:35:28 the BSB has no part of verse 35 that is linked to the sentence.
- The BSB has no 5:4, so that verse is left out, and the sentence 5:4:1, which lies wholly in it, has no translation there.
- On a phone the button that leads on can stand below the window after a long sentence. The way to it leads past the translation, which is there to be read.
