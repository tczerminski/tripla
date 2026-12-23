# 0010. Sentences and clauses come from the MACULA trees, their meaning from labels written for each place

Status: accepted
Date: 2026-12-23

## Context

A learner who knows every word of a sentence can still fail to read it, because the sentence is not taken apart: which verb is the main one, what hangs on what, and what a linking word says about the two clauses. ὅτι is "that" in one place and "because" in another. The data so far had words, forms and links to translations, but nothing above the word.

## Options

Where the structure comes from:

1. **The punctuation of the edition.** Commas do not tell a main clause from a dependent one, and direct speech has no quotation marks.
2. **By hand.** John has 15,643 words. The work is large, and mistakes in it are hard to find.
3. **The syntax trees of MACULA Greek.** They exist for this very text, Nestle 1904, with the same word numbers, under CC BY 4.0.

What a reader studies at a time: the verse or the sentence.

What a link means: taken from a rule for each word, from the trees, or written by hand.

## Decision

**The trees, for structure only.** `tools/john/syntax.py` reads them and decides itself what a sentence and a clause are. Forms and lemmas still come from the Nestle 1904 file, so that a word is not described in two ways. The rules differ from the trees on purpose:

- A clause is dependent when a subordinating word opens it: ὅτι, ἵνα, ὥστε, ἐάν, εἰ, ὅτε and the like. The trees also call clauses with γάρ subordinate, but γάρ joins two main clauses.
- Clauses joined by καί or ἀλλά under one link hang on the same clause. In 3:16 "but have eternal life" is under the ἵνα of "that he may not perish". Words after ἀλλά without a verb go on with the clause before them: "not my will but the will of him who sent me" (6:38).
- Relative clauses, participles and infinitives stay inside the clause they belong to. Each as a clause of its own would cut a sentence into pieces too small to read.
- A postpositive (δέ, γάρ, οὖν, μέν) goes with the clause in which it stands. "Ὅτε οὖν ἦλθεν," is one clause.
- A subject that stands before the linking word belongs to the main clause, though the trees put it in the dependent one: in 16:21 ἡ γυνὴ goes with λύπην ἔχει. Other words before the link, such as δι' ἐμοῦ in 10:9, stay in the dependent clause, whose verb they go with.
- A question mark or a colon ends a clause even where no verb is written: Τί οὖν; is one (1:21).
- ἰδού, ἴδε, δεῦτε and δεῦρο are not the main verb of a clause that has another one. In "look, your king is coming" (12:15) a reader who looks for the backbone should find "is coming". The role of such a word is `pointer`. Alone in its clause it is the main verb (1:29).
- εἰ, ἐάν, ὡς, καθώς and ἕως without a finite verb of their own open no clause: εἰ μὴ ἕν is "except one", and asking for a condition there would teach something wrong.

**Sentences, not verses.** Verse numbers were added long after the text and often cut a sentence: 13:2-4 is one. A sentence belongs to the chapter of its first word, and a word is named by verse and number, because the sentence may run over verses.

**A full stop always ends a sentence**, also where the trees go on over it, as in 1:43 and 11:41. The reader sees the stop, and a sentence that runs past it would contradict the page. A linking word stays on its side of the stop, and what follows does not hang on it.

**Direct speech is set apart.** The trees make a speech the object of "said". Then "Jesus answered" would be the main clause of nearly every sentence, and the sentence that is worth reading would be a dependent clause. So the words that report a speech are one sentence and the speech is another. After ὅτι the speech stays a dependent clause, because the Greek has made it one. What the narrator adds after a speech is a sentence of its own too: "for Jews have no dealings with Samaritans" (4:9), or "that the word might be fulfilled" (18:9). Joined to "he said" across the speech, it would be read as part of a sentence that ended before the speech began.

**What the trees have wrong in one place only is corrected by place**, as with the tags (ADR 0004). A correction names its word, and the extract is refused if another word stands there. Some of these are readings: in 14:19 "you also will live" is the main clause and "because I live" its reason, as the BSB and the UBG have it, though both could stand under ὅτι. So too in 14:30-31: "so I do" (ποιῶ) is a main verb beside ἔχει, and the clauses with ἵνα and καθώς hang on it.

**The kind of link is written for each place**, not taken from a rule, in `data/john/backbone/NN.tsv`: purpose, result, reason, content, condition, time or comparison. The word alone does not decide it. Where scholars differ, all the kinds are given with a note, so that a defensible answer need not be called wrong. Every link of a chapter needs its label, and a chapter without a file gets no `sentences`: it is complete or absent, because a gap would look like a sentence without links.

**The id of a sentence is the place of its first word**, as `3:16:1`. A reader's record of what to review will point at it. A running number would move with every correction before it, and the record would then speak of another sentence.

## Consequences

- John has 1,458 sentences and 619 links. In 13 places a word only points. Many sentences are short ("he says to him"), which the page has to take into account.
- The 11 MB file of trees is not committed. `sources/syntax.tsv` holds one row for each word, and anyone can make it again with `extract.py`.
- If a rule or a correction moves the beginning of a sentence, its id changes and a record of it is lost. Changes to the rules therefore need a look at the ids in the diff.
- The rules are fitted to John. Another book needs its result read through in the same way, and corrections of its own.
- The edition marks speech only with a capital letter, so where a speech ends is a judgement in some places.
- The labels are made by language models: several Claude models read each place independently, and their answers were compared with the words of the BSB and UBG translators. In 61 of 619 places more than one kind is right and all are given. Models of one family can share a mistake, which is why the translators were asked too, but this is no check by a teacher, and none has confirmed them. `checked` is `false` for all of them; there is no place to record a check yet.
- The rules and the corrections by place were made by a language model too.
