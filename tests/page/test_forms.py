"""The forms written out by hand: the rules of the tests know them, and the page accepts all that
they can be and nothing else."""

import json
from unicodedata import normalize

import pytest

from exercises import Check, seeded
from forms_by_hand import by_hand
from grammar import Gospel, letters
from pages import build_page
from reader import Reader
from test_layout import copy_of_the_page

TABLE = by_hand()
# More than enough to be offered every answer once: a question shows four at most.
PASSES = 12


def test_the_rules_agree_with_the_table(john):
    gospel = Gospel(john)
    for form, (can, cannot) in TABLE.items():
        assert gospel.parsings(form) == can, form
        assert not can & cannot, form


def answers(parsings):
    return {tuple(p.answers().values()) for p in parsings}


def readings(word):
    """What the page has called right by the last question about a word."""
    *before, last = word["questions"]
    way = tuple(asked["right"] for asked in before)
    return {(*way, answer) for answer in (last["right"], *last["also"])}


def verses_of(words):
    """Verses that hold these words of the data and nothing else."""
    line = {"checked": False, "words": [{"text": "x", "greek": [1]}]}
    return [
        {"verse": i // 6 + 1, "greek": words[i : i + 6], "pl": line, "en": line, "hints": []}
        for i in range(0, len(words), 6)
    ]


def page_with(root, chapters):
    """The page with other verses in these chapters."""
    folder = copy_of_the_page(root).parent
    for n, verses in chapters.items():
        text = json.dumps({"verses": verses})
        (folder / f"{n:02}.json").write_text(text, encoding="utf-8")
    build_page(root)
    return root / "index.html"


@pytest.fixture(scope="module")
def accepted(browser, john, tmp_path_factory):
    """What the page accepts for every form of the table, in a chapter that has only them and is
    short enough to be played many times."""
    words = {}
    for w in (w for verses in john.values() for v in verses for w in v["greek"]):
        words.setdefault(letters(w["text"]), w)
    chosen = [words[form] for form in TABLE]
    # The verses of chapter 17 move to chapter 16, so all words of John are still in the page.
    chapters = {16: john[16] + john[17], 17: verses_of(chosen)}
    page = page_with(tmp_path_factory.mktemp("forms"), chapters)

    r = Reader(browser, script=seeded(1))
    check = Check(r.open("#17", page=page))
    found = {form: set() for form in TABLE}
    ways = {form: sorted(can) for form, (can, _) in TABLE.items()}
    for n in range(PASSES):
        prefer = {form: list(can[n % len(can)].answers().values()) for form, can in ways.items()}
        for word in (
            w
            for r in check.take_apart(-(-len(TABLE) // 5), prefer=prefer, seed=n + 1)
            for w in r["words"]
        ):
            found[letters(word["marked"][0])] |= readings(word)
        if all(answers(can) <= found[form] for form, (can, _) in TABLE.items()):
            break
    r.context.close()
    return found


@pytest.mark.parametrize("form", [pytest.param(f, id=normalize("NFC", f)) for f in TABLE])
def test_the_page_accepts_all_that_a_form_can_be_and_nothing_else(accepted, form):
    can, cannot = TABLE[form]
    assert accepted[form] == answers(can)
    assert not accepted[form] & answers(cannot)
