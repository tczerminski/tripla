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

## Building
- **`checked` is set in the hand-written files**, never in the JSON, which the next build overwrites.
- **A chapter with hints but no links is refused.** With neither file it is skipped, and an older JSON of that chapter stays where it is.
- **Files must be named `NN.tsv`**, with two digits. `1.tsv` is refused, because ignoring it would lose its hints without a word.
- **A correction of English links replaces the whole verse**, and its text joined together must equal the BSB exactly.
- **Lists of words without a counterpart are not errors.** They are printed to be read.

- **The page is generated after the JSON.** After a correction run `python3 tools/john/build.py`, then `python3 tools/build_data.py`; a test fails until both are done.
- **A slash or an equals sign in a translation would break the page.** They separate the words in the page's notation. No text of John has one, and nothing checks for it.

## The page
- **Chapter 1 is saved under `prolog-jana-v1`, without a number.** It is the key of the first page, so that what was written there still opens (ADR 0006).
- **A record holds `lang`, but the language comes from `prolog-jana-v1-lang`.** Only until that key exists does the `lang` of chapter 1 count.
- **A chapter is read from the storage again each time it opens**, also when it was open a moment ago. Only one whose last save failed comes from memory, and a reload loses it.
- **A report of a mouse that has not moved is ignored.** The bar can grow over the hint under the mouse, and the browser then says that the mouse has left the hint. After a scroll the report counts, because the text has moved.
- **The bar keeps its height while the mouse is over it**, even if it has less to show. Otherwise the button would move away from the mouse and a hint could take its place.
- **`#6:99` opens the top of chapter 6, and `#22` opens chapter 1.** An address never gives an error.

## Testing
- **`tests/first_page.html` is never updated.** The tests write old records with it, and compare its links and meanings with `data/john/`. A meaning in the table may have more senses than on the first page; the tests allow exactly that.
- **The `*-jan1*` files in `data/` are read only by the tests**, as a reference made apart from `data/john/`.
- **Playwright is pinned to 1.62.0**, because each version wants its own Chromium. If that browser is missing, the page tests fail and say how to install it; they are never skipped.
- **The page tests block the network**, so they measure the layout with fallback fonts.
- **Run the tests** with `uv run --no-project --with pytest --with pytest-cov --with hypothesis --with playwright==1.62.0 pytest`. The tools themselves need only Python.
