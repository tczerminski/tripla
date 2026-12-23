# Gotchas

Behaviour that is correct but surprising.

## Data
- **BSB has no John 5:4.** Its `en` is `null`, and the page says so in place of the verse. The Greek and UBG have it.
- **UBG follows another Greek text**, close to the Textus Receptus. Polish words without a link are often right: their Greek is not in Nestle 1904 (1:27, 1:28, 1:42).
- **One meaning line per lemma.** διά shows "through, because of" in every verse; the case decides. A hint has to help where that misleads.
- **`form` can repeat a doubtful tag of the source.** In 1:12 τέκνα is tagged nominative, though beside γενέσθαι it is better taken as accusative. The hint there says so.
- **Some words show another tag than the source.** `tools/john/build.py` corrects a lemma everywhere (`CORRECTED`) or one word in one verse (`CORRECTED_AT`); see ADR 0004.
- **εὐθέως and εὐθύς are two lemmas** with one meaning. The source files both under εὐθέως; 13:30, 13:32 and 19:34 are corrected.
- **Parsing comes from `func_morph`, not `form_morph`.** Only the former separates middle from passive by meaning.
- **"He said to them" is a sentence of its own**, and the speech after it is another. After ὅτι the speech is a clause of "said" (ADR 0010).
- **A sentence can be interrupted by another one**, when a speech stands inside the words that report it: 18:6 "When he said to them, 'I am he', they drew back". Its words are then not in one piece, and "Find the backbone" shows "…" in the gap. A clause can have such a gap too, where another clause stands inside it (9:31).
- **A sentence may have no main verb.** The copula is left out (20:19 Εἰρήνη ὑμῖν), or the sentence is only a dependent clause (1:16, 6:62, 18:9). Such a clause has depth 0 and still a link.
- **A sentence may have several main verbs**, joined by καί, or two in one clause: 4:16 Ὕπαγε φώνησον.
- **"Look" and "come" are main verbs only where they stand alone.** In 4:29 Δεῦτε ἴδετε the main verb is ἴδετε, and δεῦτε gets the reason `pointer`; in 1:29 Ἴδε ὁ Ἀμνὸς τοῦ Θεοῦ there is no other verb in the clause.
- **A full stop always ends a sentence**, also inside a bracket that goes on: 5:3 opens one that 5:4 closes.
- **Words after ἀλλά without a verb go to the clause just before them**, and `syntax.py` does not look at their case. That is right everywhere in John (6:38), but not in Greek in general: in "he came, that she might be saved, but not Peter", with Peter in the nominative, the last words may go with "he came".
- **εἰ μή is a link only where it has a verb.** In 3:13 it means "except", and there is nothing to ask about it.
- **ὃ ἐάν and ὃς ἄν are "whatever" and "whoever"**, so their ἐάν and ἄν are not links. ἄν at the head of a clause is one, because it stands for ἐάν (20:23).

## Building
- **`checked` is set in the hand-written files**, never in the JSON, which the next build overwrites. The labels in `backbone/` have no such column, so for every link it is `false`.
- **A chapter with hints but no links is refused.** With neither file it is skipped, and an older JSON of that chapter stays where it is.
- **A chapter without labels gets no `sentences`.** With labels it needs one for every linking word: one that is missing stops the build.
- **A linking word can come or go when the rules in `syntax.py` change**, and the build then refuses the labels of that chapter until they are set right.
- **After a change of `syntax.py` run `extract.py`.** The tests read the committed `syntax.tsv`, because the trees are not in the repository. Without the run they check the old rows, and the change shows only in the small trees.
- **Files must be named `NN.tsv`**, with two digits. `1.tsv` is refused, because ignoring it would lose its hints without a word.
- **A correction of English links replaces the whole verse**, and its text joined together must equal the BSB exactly.
- **Lists of words without a counterpart are not errors.** They are printed to be read.

- **The page is generated after the JSON.** After a correction run `python3 tools/john/build.py`, then `python3 tools/build_data.py`; a test fails until both are done.
- **A slash or an equals sign in a translation is refused**, and so is a `|` in a lemma, form or meaning. They separate the parts in the page's notation.

## The page
- **Work saved by the page of 1:1-18 does not appear.** It is under another key, `prolog-jana-v1`, which this page neither reads nor changes (ADR 0006).
- **Text can appear in an open chapter without being typed there.** It comes from another tab, where a file may have been opened, or from a storage that could not be read before. Verses changed here and not saved yet are never replaced.
- **A save writes other chapters too**, if they have unsaved changes.
- **Links in a record or a file of an older page are ignored**, even if they are damaged. They stay in the record until the next save of that chapter (ADR 0008).
- **An older copy of the page refuses a new file**, because it wants `links` in it.
- **A record deleted while the page is open comes back** with the next change in that chapter, because the page takes a missing record for a loss and not for an empty chapter.
- **Opening a file covers every verse again**, and chapters that are not in the file become empty. They get an empty record, because a missing one would come back (ADR 0007).
- **A file with one wrong place is refused whole**, while a damaged record in the storage is used as far as it is sound. The record is the only copy; the file is not.
- **"John 6 could not be read and is not in the file" is shown even if John 6 has new text**, and that text is in the file. The rest of the chapter is not. If no chapter could be read, another sentence says that the file holds only the translation written since the page was opened, and no reviews.
- **The notice about unsaved work stays after "Save to file"**, because the browser still does not store the work.
- **"Is the file saved?" is asked only after a download.** After the "Save as" window the page knows, and opens the other file at once.
- **The question "Save your current work first?" can come back** after an answer. The work here is then no longer what the question showed.
- **A file without `review` is not a file with no reviews.** The first leaves the reviews here alone, the second replaces them with none.
- **A file with reviews is refused while the reviews here cannot be read**, without the question about saving. A file without them opens.
- **"My work" can say "nothing yet" and still offer to save**, when all the reviews are of words or places that this data does not have. They are in the file.
- **Damaged items of the record are not in the file**, and nothing says so: the file would be refused with them.
- **"Last saved to a file" counts a download that was never kept**, and the opening of a file. The page cannot follow a download.
- **A refused opening can leave empty records** (`{}`) for chapters that had none. Without them another tab could keep text of the refused file (ADR 0007).
- **A file saved again in another encoding is refused**, also in UTF-16, which some editors call "Unicode".
- **"Is the file saved?" has the focus on "Cancel"**, and the second click of a double click does nothing in the dialog. Otherwise a held Enter could replace the work before the question is read.
- **The `storage` event was checked in Chromium only.** Without it another tab's text appears later, but is not overwritten (ADR 0006).
- **On a phone, four or more words can push "Show meaning" below the edge of the bar.** The bar takes at most 46% of the height and scrolls inside, so that the text stays in sight.
- **A report of a mouse that has not moved is ignored.** The bar can grow over the hint under the mouse, and the browser then says that the mouse has left the hint. After a scroll the report counts, because the text has moved. If the page moves in one single jump, the old word stays lit until the mouse moves: Chromium reports the mouse before the scroll.
- **The bar keeps its height while the mouse is over it**, even if it has less to show. Otherwise the button would move away from the mouse and a hint could take its place.
- **`#6:99` opens the top of chapter 6, and `#22` opens the kept place, or chapter 1 without one.** An address never gives an error.
- **Back to an address without a place leads to where the page was opened**, not to the place kept last.
- **Opening a page keeps no place**, also with a verse in the address. The place is kept once the reader scrolls or changes the chapter.
- **The word lit at the start of John 1 is not seen again** once a place is kept, also when it is 1:1.
- **Until the fonts have arrived, the browser does not keep the text in place** (`overflow-anchor: none` on the root), unless the reader has scrolled. Its own correction would look like the reader's scroll (ADR 0014).
- **With late fonts the kept place can move by a verse or two** when the page is loaded again, or when an address is followed before they are there.

- **"Take a word apart" accepts answers that are wrong in the verse**, if the form allows them: ἁμαρτίας as an accusative plural where it is a genitive singular. The next questions then follow that answer, and the end shows the parsing in the verse (ADR 0009).
- **A right answer there can count as wrong**, if neither John nor the rules have that parsing of the form.
- **Rules of forms look at the letters, and letters can mislead.** μένον ends like ἐρχόμενον but is active, so it is only neuter; its masculine is μένοντα. ἄλλον is only masculine, because the neuter is ἄλλο.
- **An accent can decide what a form is.** πονηρά is a feminine singular or a neuter plural, but ἴδια only a neuter: its feminine is ἰδία. The accents of enclitics decide nothing: ἐστιν and ἔστιν are asked as one form, τίς and τις as two.
- **φίλος, ἔρημος and some other adjectives never come up in "Take a word apart"**, because "noun" would be a good answer too. The list needs the dictionary form as the data writes it, so ἐπαυτοφώρῳ and not ἐπαυτόφωρος.
- **ἀναστήσω can be a subjunctive though its verb ends in -μι**, because John has it as one (6:39). θήσω cannot.
- **A common word can be missing from the first rounds of "Match the pairs"**, because its meaning shares a word with a commoner one. It comes later.

- **"Find the backbone" does not ask about every sentence.** One without a main verb, or with nothing beside its main verbs, has nothing to find.
- **Links after the third are not asked about**, though "at a glance" shows them all.
- **A round can begin with a long sentence**, if the only short one closed the round before.
- **A round can hold sentences that came up before.** The last few of a chapter are filled up to five, and the added ones then count for the next pass.
- **The place of a sentence is the verse where it begins**, and its end can be verses away (13:2-4).
- **The translation at a glance can have nothing in red**, where it has no word of its own for the main verb: 16:17:9 in the BSB, 7:36:1 in the UBG. It can also dim a whole verse that the sentence touches (4:35:28 in the BSB), and for 5:4 the BSB has none (ADR 0016).
- **A word without a counterpart can be dimmed or plain there, by the punctuation before it.** After a comma it goes with the words before it ("ale" in 3:18 of the UBG), after the end of a sentence with those that follow ("I" in 4:50).
- **A status that is there from the start is not read out by a screen reader.** So "✓ Correct", which opens a new view, is the description of whatever has the focus there.
- **`#ex [role=status]` has a `min-height`, so in the flex column it may shrink below its text.** Where it sticks to the lower edge it needs `flex-shrink:0`, or the second line stands on the answers behind it.
- **"Sound: on" can be silent.** Where the browser cannot or will not play, nothing is said about it (ADR 0015).
- **The switch for the sound can differ between two tabs.** Each reads the choice only when it is loaded.

- **Three other sentences can be due and not come up in a review that has room.** A portion never holds more than three, and only words and forms fill it up.
- **An item can be due before the day in its record.** A day further ahead than the gap of its step comes from a clock that was wrong.
- **A form that went wrong in one chapter can come up in the review from another**, because forms with the same letters are one item, under the place where it was entered first.
- **A right answer in a review may change nothing**, neither the item nor the count of the day: another tab has answered it already. The end of the review still counts it as right, but does not call it known.
- **"These come back tomorrow" is true even after a right repeat.** The repeat in the same review is only practice.
- **A review that ends after midnight still says "These come back tomorrow"**, though what went wrong before midnight is due already. The choices and the header count by the new day.
- **The record of the reviews can hold ids that are never shown**, of a word or place that this version of the data does not have. They are kept on purpose.
- **The exercises must not read `C` or `T`.** In a review the item can be from another chapter than the open one, and only `E` names it.
- **Damaged JSON in `tripla-review` is written over by the next mistake**, but a storage that cannot be read is not: there the record may be sound.

- **The bar needs `min-width:max-content` on its red words.** The page sets `min-width:0` for everything, and in a grid a long word would then lie over its own description.

## Testing
- **The page tests take `showSaveFilePicker` away**, because no test can answer the system's window. The tests of that window put their own in its place, so the real one has to be tried by hand.
- **`tests/john/prologue.tsv` is never updated.** It holds the forms and meanings of 1:1-18 made by hand for the first page. A meaning in the table may have more senses than there; the tests allow exactly that.
- **The `*-jan1*` files in `data/` are read only by the tests**, as a reference made apart from `data/john/`.
- **Playwright is pinned to 1.62.0**, because each version wants its own Chromium. If that browser is missing, the page tests fail and say how to install it; they are never skipped.
- **The page tests block the network**, so they measure the layout with fallback fonts.
- **Run the tests** with `uv run --no-project --with pytest --with pytest-cov --with hypothesis --with playwright==1.62.0 pytest`. The tools themselves need only Python.
