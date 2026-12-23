# Glossary

Names as they appear in the data and the code.

| Term | Meaning |
|---|---|
| **BSB** | Berean Standard Bible, the English translation. In the JSON: `en`. |
| **UBG** | Uwspółcześniona Biblia Gdańska, the Polish translation. In the JSON: `pl`. |
| **Nestle 1904** | The edition whose text and word order number the Greek words. |
| **SBLGNT** | SBL Greek New Testament. Used only to convert the published English links. |
| **word number** (`n`) | A Greek word's place in its verse in Nestle 1904, from 1. |
| **link** | The Greek words behind a piece of a published translation. An empty list means no counterpart in this Greek text. |
| **segment** | A piece of a translation that shares one link; one or more words. |
| **correction** | A verse in `links-en/corrections.tsv` that replaces the published English links. |
| **corrected tag** | A lemma (`CORRECTED`) or one word in one verse (`CORRECTED_AT`) that the build changes, because the source is wrong or misleads. |
| **lemma** | A word's dictionary form. |
| **code** | The parsing code from Nestle 1904, such as `V-AAI-3S`; a few are corrected in the build (ADR 0004). |
| **form** | The code in words, in Mounce's terms. |
| **meaning** | A lemma's short dictionary meaning; senses are separated by commas. |
| **hint** | A short remark on a verse that points at a difficulty without translating it. In the page it is closed until asked for, and lights only its Greek words. In the page's data: `h`. |
| **notice** | A hint about something worth seeing. |
| **watch-out** | A hint about a place where it is easy to go wrong. The page calls it "Watch out". |
| **topic** | What a hint is about, from the closed list in `topics.txt`. |
| **sentence** | What a reader takes apart at a time: a main clause, or several joined, with all that hangs on them; direct speech is a sentence apart from the words that report it. It may run over verses. In the JSON: `sentences` (ADR 0010). |
| **clause** | The words around one verb, with the relative clauses, participles and infinitives that belong to it. It is **main**, or **dependent** when it is under a linking word. |
| **depth** | How many clauses stand above a clause: 0 for a main clause, and for a dependent one that stands alone. |
| **pointing word** (`pointer`) | ἰδού, ἴδε, δεῦτε or δεῦρο ("look", "come") in a clause with another main verb (`POINTING`). |
| **linking word** (`link`) | The word that opens a dependent clause, such as ὅτι or ἵνα. Not the same as a **link** to a translation. |
| **kind** (`kinds`) | What a linking word says: purpose, result, reason, content, condition, time or comparison. More than one where scholars differ, then with a `note`. A hint has a `kind` of its own: notice or watch-out. |
| **label** | A row of `backbone/NN.tsv`: the kinds and the note of one linking word. |
| **postpositive** | A word that never stands first in its clause, such as δέ, γάρ and οὖν (`POSTPOSITIVES`). |
| **checked** | A teacher has confirmed the links of a verse or a hint. For the kinds of a linking word it is always `false`, because labels have no place for it yet. |
| **own translation** | What the reader writes in the third column, as plain text (`mine`). |
| **record** | What the browser keeps of one chapter, under `tripla-john-N`: the own translation and the opened verses. The reviews have a record of their own, `tripla-review`. |
| **unsaved** | Changed in the page but not yet in the record, because the storage failed. The bar shows a notice while there is any. |
| **work** | The own translation of all chapters and the reviews. The dialog "My work" says how much there is; only verses with text count, and only items that the data knows. |
| **work file** | The work as a file, `tripla-john-YYYY-MM-DD.txt`, with `format`, `version`, `saved`, `chapters` (ADR 0007) and `review` (ADR 0013). |
| **copy** | The work file saved before another file is opened. The page is sure of it only after the "Save as" window. |
| **last copy** | The day on which the work was last saved to a file, shared or opened from one (`tripla-saved`). After 14 days without one the end of a review shows the **reminder**. |
| **address** | The part of the page's URL after `#`: `#6` is a chapter, `#6:44` a verse. |
| **kept place** | The verse that was at the top of the text when the reader stopped, as `6:44` (`tripla-place`). The page opens there when the address names no place. |
| **bar** | The strip at the bottom that describes the lit Greek words. Several stand in columns: three in a row, two up to 1120 px, one up to 680 px. |
| **Check yourself** | The dialog with the exercises on the open chapter: "Match the pairs" and "Take a word apart" on its words (ADR 0009), "Find the backbone" on its sentences (ADR 0011). |
| **Find the backbone** | The exercise that asks for the main verb of a sentence and what its linking words bring in (`backbone`). |
| **main verb** (`main`) | The verb without which the sentence falls apart: everything else hangs on it. One sentence can have several. |
| **`why`** | Why a verb form is not a main verb: `relative` (in a relative clause or an indirect question), `participle`, `infinitive`, `pointer` (a pointing word), or `link` (under a linking word). Not the **kind** "reason". |
| **open question** | A link with more than one right kind. |
| **at a glance** | The end of a sentence in "Find the backbone": its clauses under one another, set in by their depth, and below them the translation (`said`, ADR 0016). |
| **round** | One go at an exercise: up to six pairs, up to five words to take apart, or up to five sentences and those that come back. |
| **sound** | What is heard for a right or a wrong answer (`RIGHT`, `WRONG`, played by `ring`). Off unless the browser keeps `on` under `tripla-sound` (ADR 0015). The function `sound` in the page is about something else: a record without damage. |
| **partial** | One of the pure tones that make up a note of a sound: its pitch as a ratio to the note, its share of the loudness and the time in which it fades. |
| **review** | "Today's review" in "Check yourself": what went wrong in an exercise is asked again on later days (`review`, ADR 0012). |
| **item** | A word, a form or a sentence that has gone wrong and waits for its next review. In the record `tripla-review`: `items`, by an id such as `w:φῶς`, `f:3:16:3` or `s:3:16:1`. |
| **step** | How many reviews in a row an item has been right in, from 0 to 3. It sets the days to the next review (`GAPS`). |
| **due** | Said of an item whose day is today or earlier. |
| **portion** | The items that one review asks, ten at most (`PORTION`). |
| **known** | Said of an item that was right on every step. It leaves the record. |
| **deck** | The words or sentences that the open exercise has not asked yet in this chapter (`deck`). |
| **parsing** | In "Take a word apart", the part of a form that is asked about, as words in a fixed order: `noun genitive singular, feminine`. |
| **reading** | One of the parsings that the letters of a form allow (`readings`): met somewhere in John, or given by a rule (`RULES`). |
| **near synonyms** | Words whose meanings share no word, but where each fits the meaning of the other (`SYNONYMS`). They never meet in one round. |
| **words left out** | Words that "Take a word apart" does not ask about, because dictionaries also call them nouns or leave their gender open (`LEFT_OUT`). |
| **first page** | The page as it was with only 1:1-18. Its forms and meanings are kept for the tests in `tests/john/prologue.tsv`. |
