# Gotchas

Behaviour that is correct but surprising.

## Data
- **BSB has no John 5:4.** Its `en` is `null`. The Greek and UBG have the verse.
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

## Testing
- **The page and the data differ on purpose in one way**: a meaning in the table may have more senses than on the page. The tests allow exactly that.
- **A correction of English links in 1:1-18 changes the page too.** Run `python3 tools/build_data.py` after it, or a test fails.
- **Run the tests** with `uv run --no-project --with pytest --with pytest-cov --with hypothesis pytest`. The tools themselves need only Python.
