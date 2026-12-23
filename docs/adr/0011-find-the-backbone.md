# 0011. "Find the backbone" asks for the main verb of a sentence and for what each link says

Status: accepted; "Nothing is stored yet" is superseded by [0012](0012-review-on-later-days.md)
Date: 2026-12-23

## Context

A reader can know every word of a sentence and still lose its thread: which verb is the main one, and what the clauses under ὅτι or ἵνα say about it. The two exercises of ADR 0009 stop at the word. The data now has the sentences, their clauses and the kinds of link (ADR 0010), so the page can ask.

The aim is that the reader takes a sentence apart alone, later and in another text. An exercise that explains first and asks afterwards feels easier and leaves less behind.

## Options

What to ask:

1. **Show the structure and let the reader study it.** Nothing to judge, but also nothing to recall.
2. **Let the reader build the whole tree.** The fullest task, but dragging clauses about is slow on a phone and by keyboard, and one early slip makes the rest wrong.
3. **Ask for the main verb, then for each link.** Two small questions, in the order in which a sentence is worked out.

What a wrong answer gets: only "Try again"; the right answer at once; or the reason why this answer is wrong, and another try.

Where scholars read a link in two ways: leave the sentence out; accept the more common reading; or accept all of them.

What to do with a sentence that went wrong: only list it at the end; ask again at once; or ask again after others.

How to show progress: points, streaks and badges, or a plain count.

## Decision

**The verb first, then up to three links, then the sentence at a glance.** A sentence is asked about if it has a main verb and something beside it to tell it from: another verb form or a link. "He says to him" has nothing to find. The question says "main verb", as the textbooks do. "The verb that carries the sentence" is a picture that would need an explanation of its own.

**Answers before explanations.** No translation, meaning, parsing or structure is in sight until the reader has answered. The structure comes last, as a check of what was found.

**A wrong word gets its own reason**: it is no verb, it is a participle or an infinitive, it only points (ἰδού), or it stands in the clause that a named word opens. The data knows why each verb form is not a main verb, so the reason is about this word. A wrong kind of link gets the question that it would answer ("what for?"), because trying that question on the sentence is the method to be learned.

**Where words are left out, the page says so.** A speech can stand inside the sentence that reports it (18:6), and a clause inside another (9:31). The words around the gap would read as neighbours, so "…" stands between them. The words of the gap are not shown, because they belong to another sentence or line.

**All seven kinds are offered, always in the same order.** They are a scale that should become familiar. Fewer or shuffled answers would invite guessing by elimination.

**Every kind that the data gives is right.** Where there are several, the page says that the question is open, names the other readings and shows the note. Calling a defensible answer wrong would teach distrust of good reading.

**A wrong sentence comes back once in the same round, after two others**, or at the end if fewer are left. Asked again at once, it would be answered from short memory. Only once, so that a round has an end.

**Five sentences in a round, short before long, in a new order each time.** How many of the five are short is left to chance. If all the short ones came first, the later rounds of a chapter would hold only long sentences. Two sentences with the same first link do not follow each other where another of that length is waiting, so that the answer cannot be carried over. All the sentences of a chapter come up before any comes again.

**No points, streaks or badges.** The end says how many were right the first time and leads to the verses that went wrong.

**Nothing is stored yet**, as in ADR 0009. A sentence is known by its id everywhere in the exercise, so that a record can point at it later.

**The sentences are a constant of their own in the page, `Z`**, packed as numbers: a word is 100 × verse + number. The verses in `J` do not change with them.

## Consequences

- `Z` and the exercise add about 116 kB (5.7%) to `index.html`. In Chromium on a laptop the page opens in 74 ms instead of 69 (medians of 60), 7% more; another measurement gave 9%. Another constant of this size should not be added without making the loading lazy.
- The links after the third are shown at a glance but not asked about.
- No teacher has checked the kinds. A kind that is defensible but missing in the data counts as wrong; the remedy is a row in `data/john/backbone/`.
- The lists of kinds and reasons stand in `tools/build_data.py` and in the page, in the same order. The tests play every sentence, so a difference between the two is found.
- A mistake made early in a round costs a sixth sentence. A round has at most ten.
