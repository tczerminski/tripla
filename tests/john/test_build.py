import io
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from align import links
from build import DataError, build, main

ROOT = Path(__file__).resolve().parents[2]
JOHN = Path("data") / "john"
CORRECTIONS = JOHN / "links-en" / "corrections.tsv"

# A small Gospel: real phrases of John under other references, so that a handful of words
# covers what matters. SBLGNT has one word more (δὲ, 5:5), and BSB lacks 5:4.
# Each Greek word is "text code lemma".
GREEK = {
    (5, 3): "Ἐν PREP ἐν|ἀρχῇ N-DSF ἀρχή|ἦν V-IAI-3S εἰμί|ὁ T-NSM ὁ|Λόγος, N-NSM λόγος",
    (5, 4): "Μετὰ PREP μετά|δὲ CONJ δέ|ταῦτα D-APN οὗτος|εὑρίσκει V-PAI-3S εὑρίσκω",
    (5, 5): "ὀπίσω ADV ὀπίσω|μου P-1GS ἐγώ|ἔρχεται. V-PNI-3S ἔρχομαι",
    (6, 1): "ὁ T-NSM ὁ|Λόγος N-NSM λόγος",
}
SBLGNT = GREEK | {
    (5, 5): "ὀπίσω ADV ὀπίσω|δὲ CONJ δέ|μου P-1GS ἐγώ|ἔρχεται. V-PNI-3S ἔρχομαι"
}
UBG = {
    (5, 3): "Na początku było Słowo,",
    (5, 4): "A potem znajduje go.",
    (5, 5): "Idzie za mną.",
    (6, 1): "Słowo",
}
# "text=SBLGNT numbers"; no space before a punctuation mark.
BSB = {
    (5, 3): "In=1|the=2|beginning=2|was=3|the=4|Word=5|,=",
    (5, 5): "He=2|comes=4|after=1|me=3|.=",
    (6, 1): "the=1|Word=2",
}
LINKS = {
    5: [
        "3\t1\tNa=1/początku=2/było=3/Słowo,=4,5",
        "4\t0\tA=2/potem=1,3/znajduje=4/go.=",
        "5\t0\tIdzie=3/za=1/mną.=2",
    ],
    6: ["1\t0\tSłowo=1,2"],
}
HINTS = {
    5: [
        "3\tnotice\t4,5\tword order\t0\tThe subject comes after its verb.",
        "3\twatch-out\t3\tto be\t1\tThis verb has no aorist.",
        "5\twatch-out\t3\tdeponent\t0\tMiddle in form. What about the meaning?",
    ],
}
MEANINGS = [
    "ἐν\tin, on, among",
    "ἀρχή\tbeginning",
    "εἰμί\tto be",
    "ὁ\tthe",
    "λόγος\tword",
    "μετά\twith, after",
    "δέ\tbut, and",
    "οὗτος\tthis",
    "εὑρίσκω\tto find",
    "ὀπίσω\tafter, behind",
    "ἐγώ\tI",
    "ἔρχομαι\tto come",
]
LAST = len(MEANINGS) - 1
TOPICS = ["word order", "to be", "deponent"]


def write(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def write_sources(root, greek, sblgnt, ubg, bsb):
    folder = root / JOHN / "sources"
    nestle = ["BCV\ttext\tfunc_morph\tform_morph\tstrongs\tlemma\tnormalized"]
    for (chapter, verse), words in greek.items():
        for word in words.split("|"):
            text, code, lemma = word.split(" ")
            nestle.append(f"John {chapter}:{verse}\t{text}\t{code}\t{code}\t0\t{lemma}\t{text}")
    write(folder / "nestle1904.tsv", nestle)
    other = ["id\taltId\ttext\tstrongs\tgloss\tgloss2\tlemma\tpos\tmorph"]
    for (chapter, verse), words in sblgnt.items():
        for n, word in enumerate(words.split("|"), 1):
            text, code, lemma = word.split(" ")
            other.append(
                f"n43{chapter:03}{verse:03}{n:03}\t{text}\t{text}\tG0\t\t\t{lemma}\t\t{code}"
            )
    write(folder / "sblgnt.tsv", other)
    english = [
        "id\tsource_verse\ttext\tskip_space_after\texclude\tid_range_end\tsource_verse_range_end"
    ]
    records = []
    for (chapter, verse), tokens in bsb.items():
        pairs = [token.rsplit("=", 1) for token in tokens.split("|")]
        for n, (text, source) in enumerate(pairs, 1):
            word_id = f"43{chapter:03}{verse:03}{n:03}"
            joined = "y" if n < len(pairs) and not pairs[n][0][0].isalnum() else ""
            english.append(f"{word_id}\t{word_id[:8]}\t{text}\t{joined}\t\t\t")
            if source:
                greek_id = f"n43{chapter:03}{verse:03}{int(source):03}"
                records.append({"source": [greek_id], "target": [word_id]})
    write(folder / "bsb.tsv", english)
    write(folder / "bsb-links.json", [json.dumps(records)])
    write(folder / "ubg.tsv", ["chapter\tverse\ttext", *(f"{c}\t{v}\t{t}" for (c, v), t in ubg.items())])


def write_links(root, chapter, rows):
    write(root / JOHN / "links-pl" / f"{chapter:02}.tsv", ["verse\tchecked\tlinks", *rows])


def write_hints(root, chapter, rows):
    header = "verse\tkind\twords\ttopic\tchecked\ttext"
    write(root / JOHN / "hints" / f"{chapter:02}.tsv", [header, *rows])


def write_meanings(root, rows):
    write(root / JOHN / "meanings.tsv", ["lemma\tmeaning", *rows])


def write_small_gospel(root):
    write_sources(root, GREEK, SBLGNT, UBG, BSB)
    for chapter, rows in LINKS.items():
        write_links(root, chapter, rows)
    for chapter, rows in HINTS.items():
        write_hints(root, chapter, rows)
    write_meanings(root, MEANINGS)
    write(root / JOHN / "topics.txt", TOPICS)
    return root


@pytest.fixture
def root(tmp_path):
    return write_small_gospel(tmp_path)


def outputs(root):
    return {p.name: p.read_bytes() for p in (root / JOHN).glob("*.json")}


def verse(data, number):
    return next(v for v in data["verses"] if v["verse"] == number)


def edited(rows, number, row):
    """The rows with the one at this index replaced."""
    return [*rows[:number], row, *rows[number + 1 :]]


# What the build produces


def word(n, text, lemma, code, form, meaning):
    return {"n": n, "text": text, "lemma": lemma, "code": code, "form": form, "meaning": meaning}


def segment(text, *greek):
    return {"text": text, "greek": list(greek)}


CHAPTER = {
    "chapter": 5,
    "verses": [
        {
            "verse": 3,
            "greek": [
                word(1, "Ἐν", "ἐν", "PREP", "preposition with dative", "in, on, among"),
                word(2, "ἀρχῇ", "ἀρχή", "N-DSF", "noun, dative singular, feminine", "beginning"),
                word(3, "ἦν", "εἰμί", "V-IAI-3S", "imperfect, 3rd person singular", "to be"),
                word(4, "ὁ", "ὁ", "T-NSM", "article, nominative singular, masculine", "the"),
                word(5, "Λόγος,", "λόγος", "N-NSM", "noun, nominative singular, masculine", "word"),
            ],
            "pl": {
                "checked": True,
                "words": [
                    segment("Na", 1),
                    segment("początku", 2),
                    segment("było", 3),
                    segment("Słowo,", 4, 5),
                ],
            },
            "en": {
                "checked": False,
                "words": [
                    segment("In", 1),
                    segment("the beginning", 2),
                    segment("was", 3),
                    segment("the", 4),
                    segment("Word,", 5),
                ],
            },
            "hints": [
                {
                    "kind": "notice",
                    "words": [4, 5],
                    "topic": "word order",
                    "text": "The subject comes after its verb.",
                    "checked": False,
                },
                {
                    "kind": "watch-out",
                    "words": [3],
                    "topic": "to be",
                    "text": "This verb has no aorist.",
                    "checked": True,
                },
            ],
        },
        {
            "verse": 4,
            "greek": [
                word(1, "Μετὰ", "μετά", "PREP", "preposition with accusative", "with, after"),
                word(2, "δὲ", "δέ", "CONJ", "conjunction", "but, and"),
                word(
                    3,
                    "ταῦτα",
                    "οὗτος",
                    "D-APN",
                    "demonstrative pronoun, accusative plural, neuter",
                    "this",
                ),
                word(
                    4,
                    "εὑρίσκει",
                    "εὑρίσκω",
                    "V-PAI-3S",
                    "present active, 3rd person singular",
                    "to find",
                ),
            ],
            "pl": {
                "checked": False,
                "words": [
                    segment("A", 2),
                    segment("potem", 1, 3),
                    segment("znajduje", 4),
                    segment("go."),
                ],
            },
            "en": None,
            "hints": [],
        },
        {
            "verse": 5,
            "greek": [
                word(1, "ὀπίσω", "ὀπίσω", "ADV", "preposition with genitive", "after, behind"),
                word(
                    2, "μου", "ἐγώ", "P-1GS", "personal pronoun, 1st person, genitive singular", "I"
                ),
                word(
                    3,
                    "ἔρχεται.",
                    "ἔρχομαι",
                    "V-PNI-3S",
                    "present middle-passive (deponent), 3rd person singular",
                    "to come",
                ),
            ],
            "pl": {
                "checked": False,
                "words": [segment("Idzie", 3), segment("za", 1), segment("mną.", 2)],
            },
            "en": {
                "checked": False,
                "words": [
                    segment("He"),
                    segment("comes", 3),
                    segment("after", 1),
                    segment("me.", 2),
                ],
            },
            "hints": [
                {
                    "kind": "watch-out",
                    "words": [3],
                    "topic": "deponent",
                    "text": "Middle in form. What about the meaning?",
                    "checked": False,
                }
            ],
        },
    ],
}


def test_a_chapter_joins_text_parsing_meanings_links_and_hints(root):
    assert build(root, 5) == CHAPTER


def test_a_chapter_without_a_hints_file_has_no_hints(root):
    (only,) = build(root, 6)["verses"]
    assert only["hints"] == []


def test_build_alone_writes_nothing(root):
    build(root, 5)
    assert outputs(root) == {}


def test_main_writes_the_chapters_that_have_links(root):
    (root / JOHN / "links-pl" / "06.tsv").unlink()
    main(root)
    assert outputs(root).keys() == {"05.json"}
    text = outputs(root)["05.json"].decode("utf-8")
    # Comparing the text also pins the order of the keys, which keeps diffs readable.
    assert text == json.dumps(CHAPTER, ensure_ascii=False, indent=2) + "\n"


def test_main_writes_every_chapter_before_it_prints(root):
    # A terminal that cannot show Greek must not leave half of the chapters old.
    seen = []

    class Watch(io.StringIO):
        def write(self, text):
            seen.append(outputs(root).keys())
            return super().write(text)

    with redirect_stdout(Watch()):
        main(root)
    assert seen
    assert all(written == {"05.json", "06.json"} for written in seen)


def test_main_needs_no_hints_folder(root):
    shutil.rmtree(root / JOHN / "hints")
    main(root)
    assert outputs(root).keys() == {"05.json", "06.json"}


@pytest.mark.parametrize("folder", ["links-pl", "hints"])
@pytest.mark.parametrize("name", [".DS_Store", "._05.tsv", ".05.tsv.swp"])
def test_main_ignores_hidden_files(root, folder, name):
    main(root)
    expected = outputs(root)
    (root / JOHN / folder / name).write_bytes(b"\x00\xff")
    main(root)
    assert outputs(root) == expected


def test_two_builds_give_the_same_bytes(root):
    main(root)
    first = outputs(root)
    main(root)
    assert outputs(root) == first
    assert first.keys() == {"05.json", "06.json"}


def test_a_correction_and_its_mark_survive_every_rebuild(root):
    main(root)
    write_links(root, 5, edited(LINKS[5], 2, "5\t1\tIdzie=3/za mną.=1,2"))
    path = root / JOHN / "links-pl" / "05.tsv"
    corrected = path.read_bytes()
    for _ in range(2):
        main(root)
        data = json.loads(outputs(root)["05.json"])
        assert verse(data, 5)["pl"] == {
            "checked": True,
            "words": [segment("Idzie", 3), segment("za mną.", 1, 2)],
        }
        assert path.read_bytes() == corrected


def test_a_correction_of_the_english_links_reaches_the_chapter(root):
    write(
        root / JOHN / "links-en" / "corrections.tsv",
        ["chapter\tverse\tlinks", "5\t5\tHe comes=3/after=1/me.=2"],
    )
    assert verse(build(root, 5), 5)["en"] == {
        "checked": False,
        "words": [segment("He comes", 3), segment("after", 1), segment("me.", 2)],
    }


def test_hand_written_files_may_use_any_unicode_form(root):
    write_hints(root, 5, [*HINTS[5], "5\tnotice\t1\tróżnica\t0\tCompare ὀπίσω."])
    write(root / JOHN / "topics.txt", [*TOPICS, "różnica"])
    composed = build(root, 5)
    names = ["links-pl/05.tsv", "hints/05.tsv", "meanings.tsv", "topics.txt"]
    for name in names:
        path = root / JOHN / name
        text = path.read_text(encoding="utf-8")
        assert unicodedata.normalize("NFD", text) != text
        path.write_text(unicodedata.normalize("NFD", text), encoding="utf-8")
        assert build(root, 5) == composed, name


@pytest.mark.parametrize("name", ["links-pl/05.tsv", "hints/05.tsv", "meanings.tsv", "topics.txt"])
def test_a_byte_order_mark_is_dropped(root, name):
    # Some editors add one without showing it, so a refusal would point at nothing visible.
    path = root / JOHN / name
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert build(root, 5) == CHAPTER


def test_a_meaning_no_verse_uses_yet_is_allowed(root):
    # One file serves all chapters, so meanings may be written ahead of them.
    write_meanings(root, [*MEANINGS, "ἀγάπη\tlove"])
    assert build(root, 5) == CHAPTER


def test_a_hint_may_be_about_the_verse_as_a_whole(root):
    write_hints(root, 5, ["4\tnotice\t\tword order\t0\tCompare the two translations."])
    assert verse(build(root, 5), 4)["hints"][0]["words"] == []


# Refusals

LINK_REFUSALS = {
    "one comma less": (0, "3\t1\tNa=1/początku=2/było=3/Słowo=4,5", "5:3"),
    "a word split in two": (2, "5\t0\tId=3/zie=3/za=1/mną.=2", "5:5"),
    "number beyond the verse": (2, "5\t0\tIdzie=4/za=1/mną.=2", "5:5"),
    "number zero": (2, "5\t0\tIdzie=0/za=1/mną.=2", "5:5"),
    "negative number": (2, "5\t0\tIdzie=-1/za=1/mną.=2", "5:5"),
    "not a number": (2, "5\t0\tIdzie=x/za=1/mną.=2", "5:5"),
    "a digit that is no number": (2, "5\t0\tIdzie=²/za=1/mną.=2", "5:5"),
    "empty number": (2, "5\t0\tIdzie=3,/za=1/mną.=2", "5:5"),
    "unsorted numbers": (0, "3\t1\tNa=1/początku=2/było=3/Słowo,=5,4", "5:3"),
    "repeated number": (0, "3\t1\tNa=1/początku=2/było=3/Słowo,=4,4", "5:3"),
    "no equals sign": (2, "5\t0\tIdzie/za=1/mną.=2", "5:5"),
    "no links": (2, "5\t0\t", "5:5"),
    "checked is two": (2, "5\t2\tIdzie=3/za=1/mną.=2", "5:5"),
    "checked is a word": (2, "5\ttrue\tIdzie=3/za=1/mną.=2", "5:5"),
    "checked is empty": (2, "5\t\tIdzie=3/za=1/mną.=2", "5:5"),
    "tab in the text": (2, "5\t0\tIdzie=3/za\tmną.=1,2", "5:5"),
    "a space before the text": (2, "5\t0\t Idzie=3/za=1/mną.=2", "5:5"),
    # On a segment without numbers, so that only the text can be at fault.
    "a space after the text": (1, "4\t0\tA=2/potem=1,3/znajduje=4/go. =", "5:4"),
    "verse repeated": (2, "4\t0\tA=2/potem=1,3/znajduje=4/go.=", "5:4"),
    "verse of no chapter": (2, "9\t0\tIdzie=3/za=1/mną.=2", "5:9"),
    "verse is not a number": (2, "x\t0\tIdzie=3/za=1/mną.=2", "x"),
}

HINT_REFUSALS = {
    "unknown kind": ("5\ttip\t3\tdeponent\t0\tText.", "5:5"),
    "unknown topic": ("5\tnotice\t3\tdeponents\t0\tText.", "5:5"),
    "no topic": ("5\tnotice\t3\t\t0\tText.", "5:5"),
    "empty text": ("5\tnotice\t3\tdeponent\t0\t", "5:5"),
    "blank text": ("5\tnotice\t3\tdeponent\t0\t  ", "5:5"),
    "space before the text": ("5\tnotice\t3\tdeponent\t0\t Text.", "5:5"),
    "space after the text": ("5\tnotice\t3\tdeponent\t0\tText. ", "5:5"),
    "checked is two": ("5\tnotice\t3\tdeponent\t2\tText.", "5:5"),
    "checked is empty": ("5\tnotice\t3\tdeponent\t\tText.", "5:5"),
    "number beyond the verse": ("5\tnotice\t4\tdeponent\t0\tText.", "5:5"),
    "number zero": ("5\tnotice\t0\tdeponent\t0\tText.", "5:5"),
    "not a number": ("5\tnotice\tx\tdeponent\t0\tText.", "5:5"),
    "unsorted numbers": ("5\tnotice\t3,1\tdeponent\t0\tText.", "5:5"),
    "repeated number": ("5\tnotice\t3,3\tdeponent\t0\tText.", "5:5"),
    "tab in the text": ("5\tnotice\t3\tdeponent\t0\tText.\tMore.", "5:5"),
    "a column missing": ("5\tnotice\t3\tdeponent\t0", "5:5"),
    "verse of no chapter": ("9\tnotice\t1\tdeponent\t0\tText.", "5:9"),
    "verse is not a number": ("x\tnotice\t1\tdeponent\t0\tText.", "x"),
}


def names(place):
    """Matches a message that has this place in it, and not only as part of 5:33."""
    return rf"(?<!\w){re.escape(place)}(?!\w)"


def assert_refused(root, message):
    """Chapter 5 is refused, and the files already written stay as they are."""
    for name in ("05.json", "06.json"):
        (root / JOHN / name).write_text("old\n", encoding="utf-8")
    with pytest.raises(DataError, match=message):
        build(root, 5)
    with pytest.raises(DataError, match=message):
        main(root)
    assert outputs(root) == {"05.json": b"old\n", "06.json": b"old\n"}


def test_a_data_error_is_a_value_error():
    assert issubclass(DataError, ValueError)


@pytest.mark.parametrize("reason", LINK_REFUSALS)
def test_wrong_polish_links_are_refused(root, reason):
    number, row, place = LINK_REFUSALS[reason]
    write_links(root, 5, edited(LINKS[5], number, row))
    assert_refused(root, names(place))


@pytest.mark.parametrize("missing", [0, 1, 2])
def test_a_verse_without_polish_links_is_refused(root, missing):
    write_links(root, 5, LINKS[5][:missing] + LINKS[5][missing + 1 :])
    assert_refused(root, names(f"5:{missing + 3}"))


@pytest.mark.parametrize("reason", HINT_REFUSALS)
def test_a_wrong_hint_is_refused(root, reason):
    row, place = HINT_REFUSALS[reason]
    write_hints(root, 5, [*HINTS[5], row])
    assert_refused(root, names(place))


# With hundreds of rows to write, a message has to show what to look for in the verse.
@pytest.mark.parametrize(
    ("write_rows", "row", "shown"),
    [
        (write_links, "5\t0\tIdzie=3/ze=1/mną.=2", "ze"),
        (write_links, "5\tyes\tIdzie=3/za=1/mną.=2", "yes"),
        (write_links, "5\t0\tIdzie=3/za=7/mną.=2", "7"),
        (write_links, "5\tIdzie=3/za=1/mną.=2", "Idzie"),
        (write_links, "9\t0\tIdzie=3/za=1/mną.=2", "Idzie"),
        (write_hints, "5\ttip\t3\tdeponent\t0\tText.", "tip"),
        (write_hints, "5\tnotice\t3\tpassives\t0\tText.", "passives"),
        (write_hints, "5\tnotice\t3\tdeponent\tyes\tText.", "yes"),
        (write_hints, "5\tnotice\t7\tdeponent\t0\tText.", "7"),
        (write_hints, "5\tnotice\t3\tdeponent\t0\tText. ", "Text"),
        (write_hints, "5\tnotice\t3\tdeponent\tText.", "Text"),
        (write_hints, "9\tnotice\t3\tdeponent\t0\tText.", "Text"),
        # A blank line has nothing to show but its emptiness: '' or [''].
        (write_links, "", "''"),
        (write_hints, "", "''"),
    ],
)
def test_a_refusal_shows_the_mistake(root, write_rows, row, shown):
    rows = LINKS[5][:2] if write_rows is write_links else HINTS[5]
    write_rows(root, 5, [*rows, row])
    assert_refused(root, names(shown))


def test_a_blank_line_among_the_meanings_shows_its_file(root):
    write_meanings(root, [*MEANINGS, ""])
    assert_refused(root, r"(?s)(?=.*meanings\.tsv)(?=.*'')")


def test_a_verse_the_polish_source_lacks_is_refused(root):
    ubg = {place: text for place, text in UBG.items() if place != (5, 5)}
    write_sources(root, GREEK, SBLGNT, ubg, BSB)
    # An empty segment repeats the absent text faithfully.
    write_links(root, 5, edited(LINKS[5], 2, "5\t0\t="))
    assert_refused(root, names("5:5"))


def assert_main_refuses(root, *shown):
    """Names of files are the business of main: build is given a chapter."""
    for name in ("05.json", "06.json"):
        (root / JOHN / name).write_text("old\n", encoding="utf-8")
    with pytest.raises(DataError) as error:
        main(root)
    assert all(text in str(error.value) for text in shown), error.value
    assert outputs(root) == {"05.json": b"old\n", "06.json": b"old\n"}


@pytest.mark.parametrize("folder", ["links-pl", "hints"])
@pytest.mark.parametrize(
    "name", ["1.tsv", "005.tsv", "00.tsv", "22.tsv", "05 copy.tsv", "05.txt", "05.tsv~", "notes"]
)
def test_a_file_that_is_no_chapter_is_refused(root, folder, name):
    # Only a header: the content alone would pass, and the work meant for it would be lost.
    header = (root / JOHN / folder / "05.tsv").read_text(encoding="utf-8").split("\n")[0]
    write(root / JOHN / folder / name, [header])
    assert_main_refuses(root, folder, name)


def test_hints_for_a_chapter_without_links_are_refused(root):
    (root / JOHN / "links-pl" / "06.tsv").unlink()
    write_hints(root, 6, ["1\tnotice\t1\tword order\t0\tText."])
    assert_main_refuses(root, "hints", "06.tsv")


def test_a_blank_line_among_the_topics_is_not_a_topic(root):
    write(root / JOHN / "topics.txt", [*TOPICS, "", "last"])
    write_hints(root, 5, ["5\tnotice\t3\t\t0\tText."])
    assert_refused(root, names("5:5"))


@pytest.mark.parametrize(
    "rows",
    [
        [row for row in MEANINGS if not row.startswith("ἔρχομαι")],
        edited(MEANINGS, LAST, "ἔρχομαι\t"),
        # Another accent makes another lemma, which must not pass unseen.
        edited(MEANINGS, LAST, "ἐρχόμαι\tto come"),
    ],
    ids=["absent", "empty", "other accent"],
)
def test_a_lemma_without_a_meaning_is_named(root, rows):
    write_meanings(root, rows)
    assert_refused(root, f"(?s)(?=.*{names('5:5')})(?=.*ἔρχομαι)")


@pytest.mark.parametrize("meaning", [" to come", "to come ", "to come\u00a0", " "])
def test_stray_spaces_around_a_meaning_are_refused(root, meaning):
    write_meanings(root, edited(MEANINGS, LAST, f"ἔρχομαι\t{meaning}"))
    assert_refused(root, "ἔρχομαι")


@pytest.mark.parametrize("topic", [" deponent", "deponent "])
def test_stray_spaces_around_a_topic_are_refused(root, topic):
    # Even if no hint uses the topic yet.
    write(root / JOHN / "topics.txt", [*TOPICS, topic.replace("deponent", "crasis")])
    assert_refused(root, r"(?s)(?=.*topics\.txt)(?=.*crasis)")
    # Nor may the list and a hint agree on the stray space.
    write(root / JOHN / "topics.txt", ["word order", "to be", topic])
    write_hints(root, 5, [f"5\tnotice\t3\t{topic}\t0\tText."])
    assert_refused(root, "deponent")


def test_two_meanings_for_one_lemma_are_refused(root):
    # The second is the same lemma in another Unicode form.
    again = unicodedata.normalize("NFD", "λόγος")
    write_meanings(root, [*MEANINGS, f"{again}\treason"])
    assert_refused(root, "λόγος")


@pytest.mark.parametrize(
    ("name", "lines"),
    [
        ("links-pl/05.tsv", ["verse\tlinks", *LINKS[5]]),
        ("links-pl/05.tsv", LINKS[5]),
        ("links-pl/05.tsv", []),
        ("hints/05.tsv", ["verse\tkind\twords\ttopic\ttext\tchecked", *HINTS[5]]),
        ("hints/05.tsv", []),
        ("meanings.tsv", ["meaning\tlemma", *MEANINGS]),
        ("meanings.tsv", ["lemma\tmeaning", *MEANINGS, "ἀγάπη"]),
        ("meanings.tsv", ["lemma\tmeaning", *MEANINGS, "ἀγάπη\tlove\tnoun"]),
    ],
)
def test_wrong_columns_are_refused_with_the_file_name(root, name, lines):
    write(root / JOHN / name, lines)
    assert_refused(root, re.escape(Path(name).name))


@pytest.mark.parametrize("mark", ["/", "=", "\t"])
def test_a_separator_inside_the_polish_text_is_refused(root, mark):
    # The links repeat the text faithfully, so nothing but the separator is wrong.
    folder = root / JOHN / "sources"
    text = (folder / "ubg.tsv").read_text(encoding="utf-8")
    (folder / "ubg.tsv").write_text(text.replace("Idzie", f"Idzie{mark}1"), encoding="utf-8")
    write_links(root, 5, edited(LINKS[5], 2, f"5\t0\tIdzie{mark}1=3/za=1/mną.=2"))
    assert_refused(root, names("5:5"))


# A tab cannot get into the English text: the extract is itself split at tabs.
@pytest.mark.parametrize("mark", ["/", "="])
def test_a_separator_inside_the_english_text_is_refused(root, mark):
    path = root / JOHN / "sources" / "bsb.tsv"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("\tcomes\t", f"\tcomes{mark}goes\t"), encoding="utf-8")
    assert_refused(root, names("5:5"))


def test_a_mistake_in_a_later_chapter_keeps_the_earlier_ones_unwritten(root):
    write_links(root, 6, ["1\t0\tSłowo=3"])
    with pytest.raises(DataError, match=names("6:1")):
        main(root)
    assert outputs(root) == {}


def test_a_wrong_correction_of_the_english_links_writes_nothing(root):
    write(
        root / JOHN / "links-en" / "corrections.tsv",
        ["chapter\tverse\tlinks", "5\t5\tHe comes=9/after=1/me.=2"],
    )
    with pytest.raises(ValueError, match=names("5:5")):
        main(root)
    assert outputs(root) == {}


# What main prints


def report(root, capsys, *places):
    """The printed lines that have all of these places in them."""
    main(root)
    lines = capsys.readouterr().out.splitlines()
    return "\n".join(line for line in lines if all(re.search(names(p), line) for p in places))


def test_main_names_the_greek_words_a_translation_leaves_out(root, capsys):
    write_links(root, 5, edited(LINKS[5], 0, "3\t1\tNa=1/początku=/było=/Słowo,=5"))
    printed = report(root, capsys, "UBG", "5:3")
    assert "ἀρχῇ" in printed
    assert "ἦν" in printed
    assert "Ἐν" not in printed
    assert "Λόγος" not in printed
    # Articles often have no counterpart in Polish and would drown the rest.
    assert not re.search(names("ὁ"), printed)


def test_main_reports_each_translation_apart(root, capsys):
    path = root / JOHN / "sources" / "bsb-links.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    kept = [r for r in records if r["source"] != ["n43005003003"]]
    path.write_text(json.dumps(kept), encoding="utf-8")
    assert "ἦν" in report(root, capsys, "BSB", "5:3")
    assert report(root, capsys, "UBG", "5:3") == ""


def test_main_reports_links_to_words_nestle_lacks(root, capsys):
    assert "δὲ" in report(root, capsys, "SBLGNT", "5:5")


def test_main_says_nothing_of_complete_or_absent_verses(root, capsys):
    assert report(root, capsys, "5:3") == ""
    # All of 5:4 is missing from BSB; a list of its words would tell nothing.
    assert report(root, capsys, "5:4") == ""
    assert report(root, capsys, "6:1") == ""


# The case a preposition governs


@pytest.mark.parametrize(
    ("words", "form"),
    [
        ("μετὰ PREP μετά|αὐτοῦ P-GSM αὐτός", "preposition with genitive"),
        ("μετὰ PREP μετά|οὖν CONJ οὖν|αὐτοῦ P-GSM αὐτός", "preposition with genitive"),
        ("περὶ PREP περί|γὰρ CONJ γάρ|ἐμοῦ P-1GS ἐγώ", "preposition with genitive"),
        ("πρὸς PREP πρός|πιστεύοντας V-PAP-APM πιστεύω", "preposition with accusative"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ", "preposition"),
        # The end of the phrase: whatever follows it is not what the preposition governs.
        ("πρὸς PREP πρός|Ἀβραάμ, N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ. N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ· N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ; N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ) N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|(αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|—αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|καὶ CONJ καί|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|οὐδὲ CONJ-N οὐδέ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|ἐκ PREP ἐκ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|ἦν V-IAI-3S εἰμί|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|ἴδε V-2AAM-2S ὁράω|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ N-PRI Ἀβραάμ|ᾖ V-PAS-3S εἰμί|αὐτοῦ P-GSM αὐτός", "preposition"),
        # Nestle also writes the dash at the end, after another mark (4:2).
        ("πρὸς PREP πρός|Ἀβραάμ— N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("πρὸς PREP πρός|Ἀβραάμ,— N-PRI Ἀβραάμ|αὐτοῦ P-GSM αὐτός", "preposition"),
        ("ὀπίσω,— ADV ὀπίσω|αὐτοῦ P-GSM αὐτός", "adverb"),
        ("ὀπίσω, ADV ὀπίσω|αὐτοῦ P-GSM αὐτός", "adverb"),
        ("ἕως ADV ἕως|ἔρχεται V-PNI-3S ἔρχομαι|αὐτοῦ P-GSM αὐτός", "adverb"),
        # The mark of a dropped vowel belongs to the word and ends nothing.
        ("μετ’ PREP μετά|αὐτοῦ P-GSM αὐτός", "preposition with genitive"),
    ],
)
def test_the_phrase_of_a_preposition(tmp_path, words, form):
    greek = {(1, 1): words}
    write_sources(tmp_path, greek, greek, {(1, 1): "Tak"}, {})
    write_links(tmp_path, 1, ["1\t0\tTak="])
    lemmas = {word.split(" ")[2] for word in words.split("|")}
    write_meanings(tmp_path, [f"{lemma}\tx" for lemma in lemmas])
    write(tmp_path / JOHN / "topics.txt", [])
    assert build(tmp_path, 1)["verses"][0]["greek"][0]["form"] == form


def test_a_phrase_ends_with_its_verse(tmp_path):
    greek = {(1, 1): "πρὸς PREP πρός", (1, 2): "αὐτοῦ P-GSM αὐτός"}
    write_sources(tmp_path, greek, greek, {(1, 1): "Do", (1, 2): "niego"}, {})
    write_links(tmp_path, 1, ["1\t0\tDo=1", "2\t0\tniego=1"])
    write_meanings(tmp_path, ["πρός\tto", "αὐτός\the"])
    write(tmp_path / JOHN / "topics.txt", [])
    assert build(tmp_path, 1)["verses"][0]["greek"][0]["form"] == "preposition"


# The whole Gospel, on the real extracts. The hand-written files are stand-ins: a verse is
# one segment without links, and a meaning repeats its lemma.


def read_source(name):
    text = (ROOT / JOHN / "sources" / name).read_text(encoding="utf-8")
    header, *rows = [line.split("\t") for line in text.removesuffix("\n").split("\n")]
    return [dict(zip(header, row, strict=False)) for row in rows]


# Upstream lemmas that are not the plain word: what the chapters have instead.
PLAIN_LEMMAS = {"δοῦλος (II)": "δοῦλος", "ἔξεστι(ν)": "ἔξεστι"}
# Words whose source tags mislead where they stand, as (chapter, verse, word): the text,
# then the lemma and code of the build, then the form that follows from them.
MENDED = {
    # The object of λέγῃ.
    (2, 5, 7): ("Ὅ", "ὅς", "R-ASN", "relative pronoun, accusative singular, neuter"),
    (2, 5, 8): ("τι", "τὶς", "X-ASN", "indefinite pronoun, accusative singular, neuter"),
    # The subject of ἦλθεν.
    (6, 23, 3): ("πλοιάρια", "πλοιάριον", "N-NPN", "noun, nominative plural, neuter"),
    # Μή ποτε: the enclitic of 9:13, not the question "when?".
    (7, 26, 10): ("ποτε", "ποτέ", "PRT", "particle"),
    # It goes with δηναρίων.
    (12, 5, 8): ("τριακοσίων", "τριακόσιοι", "A-GPN", "numeral, genitive plural, neuter"),
    (13, 30, 7): ("εὐθύς·", "εὐθύς", "ADV", "adverb"),
    (13, 32, 15): ("εὐθὺς", "εὐθύς", "ADV", "adverb"),
    # A plain negative: it asks nothing by itself.
    (14, 22, 17): ("οὐχὶ", "οὐχί", "PRT-N", "negative particle"),
    # Its article τὸ is accusative.
    (16, 18, 9): ("μικρόν;", "μικρός", "A-ASN", "adjective, accusative singular, neuter"),
    (19, 34, 12): ("εὐθὺς", "εὐθύς", "ADV", "adverb"),
}
# The same words elsewhere, where the source is right.
KEPT = {
    (5, 9, 2): ("εὐθέως", "εὐθέως", "ADV", "adverb"),
    (6, 21, 9): ("εὐθέως", "εὐθέως", "ADV", "adverb"),
    (6, 25, 10): ("πότε", "πότε", "PRT-I", "interrogative adverb"),
    (9, 13, 7): ("ποτε", "ποτέ", "PRT", "particle"),
    (10, 24, 10): ("πότε", "πότε", "PRT-I", "interrogative adverb"),
    (11, 9, 3): ("Οὐχὶ", "οὐχί", "PRT-I", "interrogative particle"),
    (18, 27, 6): ("εὐθέως", "εὐθέως", "ADV", "adverb"),
}
# John always declines the name; its nominative is Ἰσκαριώτης.
ISCARIOT = {
    (6, 71, 6): ("Ἰσκαριώτου·", "N-GSM", "noun, genitive singular, masculine"),
    (12, 4, 5): ("Ἰσκαριώτης", "N-NSM", "noun, nominative singular, masculine"),
    (13, 2, 16): ("Ἰσκαριώτης,", "N-NSM", "noun, nominative singular, masculine"),
    (13, 26, 24): ("Ἰσκαριώτου.", "N-GSM", "noun, genitive singular, masculine"),
    (14, 22, 6): ("Ἰσκαριώτης", "N-NSM", "noun, nominative singular, masculine"),
}


@pytest.fixture(scope="session")
def john(tmp_path_factory):
    """Every verse of John as built, by chapter and verse."""
    root = tmp_path_factory.mktemp("john")
    shutil.copytree(ROOT / JOHN / "sources", root / JOHN / "sources")
    (root / CORRECTIONS).parent.mkdir()
    shutil.copy(ROOT / CORRECTIONS, root / CORRECTIONS)
    rows = {chapter: [] for chapter in range(1, 22)}
    for r in read_source("ubg.tsv"):
        rows[int(r["chapter"])].append(f"{r['verse']}\t0\t{r['text']}=")
    # The prologue has real links already, on the current page.
    prologue = unicodedata.normalize(
        "NFC", (ROOT / "data" / "ubg-powiazania-jan1.txt").read_text(encoding="utf-8")
    ).splitlines()
    rows[1][: len(prologue)] = [f"{n}\t0\t{line}" for n, line in enumerate(prologue, 1)]
    for chapter, lines in rows.items():
        write_links(root, chapter, lines)
    # Only corrected lemmas have a meaning, so a lookup by the upstream one is refused.
    lemmas = {r["lemma"] for r in read_source("nestle1904.tsv")}
    lemmas = lemmas - {"πού", "αὐτοῦ", "Ἰσκαριώθ", *PLAIN_LEMMAS}
    lemmas |= {"ποῦ", "Ἰσκαριώτης", *PLAIN_LEMMAS.values()}
    # Lemmas that no row of the source spells this way.
    lemmas |= {"εὐθύς"}
    write_meanings(root, [f"{lemma}\tmeaning of {lemma}" for lemma in sorted(lemmas)])
    write(root / JOHN / "topics.txt", [])
    built = {
        (chapter, v["verse"]): v for chapter in rows for v in build(root, chapter)["verses"]
    }
    return root, built


def test_every_verse_and_word_of_john_is_built(john):
    _, verses = john
    rows = read_source("nestle1904.tsv")
    assert list(verses) == list(
        dict.fromkeys(tuple(map(int, r["BCV"].removeprefix("John ").split(":"))) for r in rows)
    )
    words = [w for v in verses.values() for w in v["greek"]]
    assert [w["text"] for w in words] == [r["text"] for r in rows]
    for v in verses.values():
        assert [w["n"] for w in v["greek"]] == list(range(1, len(v["greek"]) + 1))
    assert all(w["meaning"] == f"meaning of {w['lemma']}" for w in words)


def test_the_translations_of_john_keep_their_text_and_links(john):
    root, verses = john
    polish = {(int(r["chapter"]), int(r["verse"])): r["text"] for r in read_source("ubg.tsv")}
    for place, v in verses.items():
        assert " ".join(s["text"] for s in v["pl"]["words"]) == polish[place]
        segments = links(root, *place)
        if place == (5, 4):
            assert segments is None
            assert v["en"] is None
        else:
            assert v["en"]["words"] == [segment(s.text, *s.greek) for s in segments]


def test_only_wrong_upstream_lemmas_and_codes_are_corrected(john):
    _, verses = john
    rows = read_source("nestle1904.tsv")
    words = [(place, w) for place, v in verses.items() for w in v["greek"]]
    changed = [
        (place, w["text"], (r["lemma"], r["func_morph"]), (w["lemma"], w["code"]))
        for (place, w), r in zip(words, rows, strict=True)
        if (w["lemma"], w["code"]) != (r["lemma"], r["func_morph"])
    ]
    plain = [c for c in changed if c[2][0] in PLAIN_LEMMAS]
    assert Counter(old for _, _, (old, _), _ in plain) == {"δοῦλος (II)": 11, "ἔξεστι(ν)": 2}
    for _, _, (old, old_code), new in plain:
        assert new == (PLAIN_LEMMAS[old], old_code)
    # "Where he was staying": the question word, not πού, "somewhere".
    # "Fell at his feet": the pronoun, not the adverb αὐτοῦ, "there".
    # The rest are explained where MENDED and ISCARIOT are.
    name = "Ἰσκαριώθ"
    assert [c for c in changed if c not in plain] == [
        ((1, 39), "ποῦ", ("πού", "ADV"), ("ποῦ", "ADV-I")),
        ((2, 5), "Ὅ", ("ὅς", "R-NSN"), ("ὅς", "R-ASN")),
        ((2, 5), "τι", ("τὶς", "X-NSN"), ("τὶς", "X-ASN")),
        ((6, 23), "πλοιάρια", ("πλοιάριον", "N-APN"), ("πλοιάριον", "N-NPN")),
        ((6, 71), "Ἰσκαριώτου·", (name, "N-GSM"), ("Ἰσκαριώτης", "N-GSM")),
        ((7, 26), "ποτε", ("πότε", "ADV"), ("ποτέ", "PRT")),
        ((11, 32), "αὐτοῦ", ("αὐτοῦ", "ADV"), ("αὐτός", "P-GSM")),
        ((12, 4), "Ἰσκαριώτης", (name, "N-NSM"), ("Ἰσκαριώτης", "N-NSM")),
        ((12, 5), "τριακοσίων", ("τριακόσιοι", "A-GPM"), ("τριακόσιοι", "A-GPN")),
        ((13, 2), "Ἰσκαριώτης,", (name, "N-NSM"), ("Ἰσκαριώτης", "N-NSM")),
        ((13, 26), "Ἰσκαριώτου.", (name, "N-GSM"), ("Ἰσκαριώτης", "N-GSM")),
        ((13, 30), "εὐθύς·", ("εὐθέως", "ADV"), ("εὐθύς", "ADV")),
        ((13, 32), "εὐθὺς", ("εὐθέως", "ADV"), ("εὐθύς", "ADV")),
        ((14, 22), "Ἰσκαριώτης", (name, "N-NSM"), ("Ἰσκαριώτης", "N-NSM")),
        ((14, 22), "οὐχὶ", ("οὐχί", "PRT-I"), ("οὐχί", "PRT-N")),
        ((16, 18), "μικρόν;", ("μικρός", "A-NSN"), ("μικρός", "A-ASN")),
        ((19, 34), "εὐθὺς", ("εὐθέως", "ADV"), ("εὐθύς", "ADV")),
    ]


def built_word(verses, place):
    chapter, number, n = place
    found = verses[chapter, number]["greek"][n - 1]
    return tuple(found[key] for key in ("text", "lemma", "code", "form", "meaning"))


@pytest.mark.parametrize("place", [*MENDED, *KEPT])
def test_a_word_is_tagged_for_the_place_where_it_stands(john, place):
    _, verses = john
    text, lemma, code, form = (MENDED | KEPT)[place]
    assert built_word(verses, place) == (text, lemma, code, form, f"meaning of {lemma}")


@pytest.mark.parametrize("place", ISCARIOT)
def test_iscariot_has_one_greek_lemma(john, place):
    _, verses = john
    text, code, form = ISCARIOT[place]
    name = "Ἰσκαριώτης"
    assert built_word(verses, place) == (text, name, code, form, f"meaning of {name}")


@pytest.mark.parametrize("place", MENDED)
def test_another_word_at_a_corrected_place_is_refused(john, tmp_path, place):
    # A source that shifted would otherwise put the tag on the wrong word without a sound.
    real, _ = john
    root = shutil.copytree(real, tmp_path / "john")
    chapter, number, n = place
    path = root / JOHN / "sources" / "nestle1904.tsv"
    rows = path.read_text(encoding="utf-8").removesuffix("\n").split("\n")
    before = f"John {chapter}:{number}\t"
    at = [i for i, row in enumerate(rows) if row.startswith(before)][n - 1]
    rows[at] = f"{before}καὶ\tCONJ\tCONJ\t2532\tκαί\tκαί"
    write(path, rows)
    with pytest.raises(DataError, match=names(f"{chapter}:{number}")):
        build(root, chapter)
    # Chapter 3 has no corrected place, so nothing of it is in doubt.
    assert build(root, 3)["chapter"] == 3


# 6:23 has one corrected place, its third word.
SHIFTS = {
    # The expected word is still in the verse, one place later.
    "a word added before it": lambda words, added: [added, *words],
    "the verse cut before it": lambda words, added: words[:2],
}


@pytest.mark.parametrize("shift", SHIFTS)
def test_a_verse_whose_words_have_shifted_is_refused(john, tmp_path, shift):
    real, _ = john
    root = shutil.copytree(real, tmp_path / "john")
    path = root / JOHN / "sources" / "nestle1904.tsv"
    rows = path.read_text(encoding="utf-8").removesuffix("\n").split("\n")
    before = "John 6:23\t"
    at = [i for i, row in enumerate(rows) if row.startswith(before)]
    words = rows[at[0] : at[-1] + 1]
    added = f"{before}καὶ\tCONJ\tCONJ\t2532\tκαί\tκαί"
    rows[at[0] : at[-1] + 1] = SHIFTS[shift](words, added)
    write(path, rows)
    with pytest.raises(DataError, match=names("6:23")):
        build(root, 6)


def test_mary_falls_at_his_feet_not_there(john):
    _, verses = john
    words = verses[11, 32]["greek"]
    [after] = [i for i, w in enumerate(words) if w["text"] == "ἔπεσεν"]
    his = words[after + 1]
    assert (his["text"], his["lemma"], his["code"], his["form"], his["meaning"]) == (
        "αὐτοῦ",
        "αὐτός",
        "P-GSM",
        "personal pronoun, genitive singular, masculine",
        "meaning of αὐτός",
    )


def test_every_lemma_of_john_is_a_plain_word(john):
    _, verses = john
    lemmas = {w["lemma"] for v in verses.values() for w in v["greek"]}
    assert {lemma for lemma in lemmas if not lemma.isalpha()} == set()


def test_every_pou_of_john_asks_a_question(john):
    _, verses = john
    found = [
        (w["code"], w["form"], w["meaning"])
        for v in verses.values()
        for w in v["greek"]
        if w["lemma"] == "ποῦ"
    ]
    assert found == [("ADV-I", "interrogative adverb", "meaning of ποῦ")] * 19


def page_data():
    """The data of index.html as text, without the code around it."""
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    data = page[page.index("const T=[") : page.index("const KEY=")]
    return unicodedata.normalize("NFC", data)


def page_greek():
    """(word, form, meaning) for every Greek word of the page."""
    entries = re.findall(r'\["([^"]*)", "((?:[^"\\]|\\.)*)"\]', page_data())
    return [(text, *json.loads(f'"{entry}"').split("|")[1:3]) for text, entry in entries]


def page_links(key):
    """The verses of a translation in the page's own notation."""
    lines = re.findall(rf'^{key}:("(?:[^"\\]|\\.)*")', page_data(), re.M)
    return [json.loads(line) for line in lines]


def written(translation):
    """A built translation in the page's notation."""
    return "/".join(
        f"{s['text']}={','.join(map(str, s['greek']))}" for s in translation["words"]
    )


def test_the_prologue_equals_the_page(john):
    _, verses = john
    prologue = [verses[1, n] for n in range(1, 19)]
    built = [(w["text"], w["form"]) for v in prologue for w in v["greek"]]
    assert built == [(text, form) for text, form, _ in page_greek()]
    for key in ("pl", "en"):
        assert [written(v[key]) for v in prologue] == page_links(key)


def copy_page_script(root):
    """The command that runs a copy of the page's script: it writes to the page beside it."""
    for folder in ("tools", "data"):
        ignored = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ROOT / folder, root / folder, ignore=ignored)
    shutil.copy(ROOT / "index.html", root)
    return [sys.executable, "-X", "utf8", str(root / "tools" / "build_data.py")]


def test_the_page_is_what_its_script_generates(tmp_path):
    # An edit of its data by hand, or a correction without a rebuild, would make them differ.
    page = ROOT / "index.html"
    before = page.read_bytes(), page.stat().st_mtime_ns
    script = copy_page_script(tmp_path)
    subprocess.run(script, cwd=tmp_path, check=True, capture_output=True, timeout=60)
    assert (page.read_bytes(), page.stat().st_mtime_ns) == before
    assert (tmp_path / "index.html").read_bytes() == before[0]


@pytest.mark.parametrize("row", ["1\t8\t", "1\t8"], ids=["empty", "absent"])
def test_a_correction_without_links_stops_the_page_script(tmp_path, row):
    # The published links of the verse are wrong, so falling back to them would hide the slip.
    script = copy_page_script(tmp_path)
    page, corrections = tmp_path / "index.html", tmp_path / CORRECTIONS
    before = page.read_bytes()
    text = corrections.read_text(encoding="utf-8")
    text, count = re.subn(r"(?m)^1\t8\t.+$", lambda _: row, text)
    assert count == 1
    corrections.write_text(text, encoding="utf-8")
    ran = subprocess.run(script, cwd=tmp_path, capture_output=True, timeout=60)
    assert ran.returncode != 0
    assert page.read_bytes() == before


def test_the_hand_written_prologue_keeps_words_links_and_senses_of_the_page():
    prologue = build(ROOT, 1)["verses"][:18]
    words = [w for v in prologue for w in v["greek"]]
    page = page_greek()
    assert [(w["text"], w["form"]) for w in words] == [(text, form) for text, form, _ in page]
    assert [written(v["pl"]) for v in prologue] == page_links("pl")
    # The page gives some words only the sense that fits its 18 verses, and the table serves
    # the whole Gospel: διά is "through" there, but takes the accusative in 1:31. So a word
    # may gain senses, as long as those of the page come first and in the same order.
    for word, (text, _, meaning) in zip(words, page, strict=True):
        senses = meaning.split(", ")
        assert word["meaning"].split(", ")[: len(senses)] == senses, text


def governing(john, code):
    """(lemma, case) of every word with this code that is described as a preposition."""
    _, verses = john
    return [
        (w["lemma"], w["form"].removeprefix("preposition").removeprefix(" with "), f"{c}:{v}")
        for (c, v), data in verses.items()
        for w in data["greek"]
        if w["code"] == code and w["form"].startswith("preposition")
    ]


def test_every_preposition_of_john_with_several_cases(john):
    # Every phrase was read; none is left without a case.
    several = {"διά", "ἐπί", "κατά", "μετά", "παρά", "περί", "πρός", "ὑπέρ", "ὑπό"}
    found = [item for item in governing(john, "PREP") if item[0] in several]
    assert Counter((lemma, case) for lemma, case, _ in found) == {
        ("διά", "accusative"): 45,
        ("διά", "genitive"): 14,
        ("ἐπί", "accusative"): 19,
        ("ἐπί", "dative"): 6,
        ("ἐπί", "genitive"): 9,
        ("κατά", "accusative"): 8,
        ("κατά", "genitive"): 1,
        ("μετά", "accusative"): 16,
        ("μετά", "genitive"): 40,
        ("παρά", "dative"): 9,
        ("παρά", "genitive"): 25,
        ("περί", "genitive"): 67,
        ("πρός", "accusative"): 100,
        ("πρός", "dative"): 4,
        ("ὑπέρ", "genitive"): 13,
        ("ὑπό", "accusative"): 1,
        ("ὑπό", "genitive"): 2,
    }
    # The counts alone would miss two mistakes that cancel out, so the rarer case of each
    # word is pinned to its verses.
    rarer = {
        ("διά", "genitive"): "1:3 1:7 1:10 1:17 1:17 3:17 4:4 10:1 10:2 10:9 11:4 14:6 17:20 19:23",
        ("ἐπί", "dative"): "4:6 4:27 5:2 8:7 11:38 12:16",
        ("ἐπί", "genitive"): "6:2 6:19 6:21 17:4 19:13 19:19 19:31 20:7 21:1",
        ("κατά", "genitive"): "19:11",
        ("μετά", "accusative"): (
            "2:12 3:22 4:43 5:1 5:4 5:14 6:1 7:1 11:7 11:11 13:7 13:27 19:28 19:38 20:26 21:1"
        ),
        ("παρά", "dative"): "1:39 4:40 8:38 14:17 14:23 14:25 17:5 17:5 19:25",
        ("πρός", "dative"): "18:16 20:11 20:12 20:12",
        ("ὑπό", "accusative"): "1:48",
    }
    for (lemma, case), places in rarer.items():
        assert [p for *key, p in found if key == [lemma, case]] == places.split(), (lemma, case)


@pytest.mark.parametrize(
    ("place", "n", "text", "form"),
    [
        # δέ and γάρ stand second and do not end the phrase.
        ((4, 43), 1, "Μετὰ", "preposition with accusative"),
        ((5, 46), 8, "περὶ", "preposition with genitive"),
        ((16, 11), 1, "περὶ", "preposition with genitive"),
        ((19, 33), 1, "ἐπὶ", "preposition with accusative"),
        ((19, 38), 1, "Μετὰ", "preposition with accusative"),
        # An infinitive with its subject inside the phrase: διὰ τὸ αὐτὸν γινώσκειν.
        ((2, 24), 8, "διὰ", "preposition with accusative"),
        # A participle right after the article: ἐπὶ τῶν ἀσθενούντων.
        ((6, 2), 12, "ἐπὶ", "preposition with genitive"),
        # εἰς τὰ ὀπίσω, "back": the genitive of 6:66 belongs to μετά.
        ((6, 66), 10, "ὀπίσω", "adverb"),
        ((18, 6), 10, "ὀπίσω", "adverb"),
        ((20, 14), 6, "ὀπίσω,", "adverb"),
        # A participle of another phrase: χωρὶς ἐντετυλιγμένον, "rolled up apart".
        ((20, 7), 16, "χωρὶς", "adverb"),
    ],
)
def test_a_phrase_of_john(john, place, n, text, form):
    _, verses = john
    word = verses[place]["greek"][n - 1]
    assert (word["text"], word["form"]) == (text, form)


def test_the_adverbs_of_john_that_are_prepositions(john):
    found = {}
    for lemma, case, place in governing(john, "ADV"):
        assert case == "genitive"
        found.setdefault(lemma, []).append(place)
    assert {lemma: " ".join(places) for lemma, places in found.items()} == {
        "χωρίς": "1:3 15:5",
        "ὀπίσω": "1:15 1:27 1:30 12:19",
        "πέραν": "1:28 3:26 6:1 6:17 6:22 6:25 10:40 18:1",
        "ἐγγύς": "3:23 6:19 6:23 11:18 11:54",
        "ἐπάνω": "3:31 3:31",
        "ὑποκάτω": "1:50",
        "πλησίον": "4:5",
        "πλήν": "8:10",
        "ἕως": "8:9 9:18 13:38",
    }


# Any hand-written file is built faithfully or refused


@pytest.fixture(scope="session")
def small_gospel(tmp_path_factory):
    return write_small_gospel(tmp_path_factory.mktemp("small"))


@st.composite
def broken_files(draw):
    name = draw(st.sampled_from(["links-pl/05.tsv", "hints/05.tsv", "meanings.tsv", "topics.txt"]))
    text = {
        "links-pl/05.tsv": "\n".join(["verse\tchecked\tlinks", *LINKS[5], ""]),
        "hints/05.tsv": "\n".join(["verse\tkind\twords\ttopic\tchecked\ttext", *HINTS[5], ""]),
        "meanings.tsv": "\n".join(["lemma\tmeaning", *MEANINGS, ""]),
        "topics.txt": "\n".join([*TOPICS, ""]),
    }[name]
    at = draw(st.integers(0, len(text)))
    cut = draw(st.integers(0, 3))
    hostile = st.sampled_from("\t\n/=,0123459 ²٣\u0301\u2028\x85\x1c\r")
    extra = draw(st.text(hostile, max_size=3) | st.text(max_size=3))
    # A lone surrogate cannot be written as UTF-8, so no file holds one.
    extra = extra.encode("utf-8", "ignore").decode("utf-8")
    return name, text[:at] + extra + text[at + cut :]


@pytest.mark.fuzz
@given(broken=broken_files())
@example(broken=("links-pl/05.tsv", ""))
@example(broken=("hints/05.tsv", "\n"))
def test_any_change_is_built_faithfully_or_refused(small_gospel, broken):
    write_small_gospel(small_gospel)
    name, text = broken
    (small_gospel / JOHN / name).write_bytes(text.encode("utf-8"))
    try:
        data = build(small_gospel, 5)
    except DataError:
        return
    assert [v["verse"] for v in data["verses"]] == [3, 4, 5]
    for v in data["verses"]:
        assert " ".join(s["text"] for s in v["pl"]["words"]) == UBG[5, v["verse"]]
        for numbers in [s["greek"] for s in v["pl"]["words"]] + [h["words"] for h in v["hints"]]:
            assert numbers == sorted(set(numbers))
            assert set(numbers) <= {w["n"] for w in v["greek"]}
        for meaning in [w["meaning"] for w in v["greek"]]:
            assert meaning
            assert meaning == meaning.strip()
        for hint in v["hints"]:
            assert hint["kind"] in ("notice", "watch-out")
            for text in (hint["text"], hint["topic"]):
                assert text
                assert text == text.strip()


# The committed chapters, which are what a reader gets

CHAPTER_FILES = [f"{chapter:02}.json" for chapter in range(1, 22)]


def test_the_committed_chapters_are_what_the_committed_files_build(tmp_path):
    # A JSON file edited by hand, or left behind by a change of what it is built from,
    # would otherwise pass unseen.
    # Without the chapters, so that each one compared has been written by this run.
    shutil.copytree(ROOT / JOHN, tmp_path / JOHN, ignore=shutil.ignore_patterns("??.json"))
    main(tmp_path)
    built = outputs(tmp_path)
    committed = outputs(ROOT)
    assert sorted(committed) == sorted(built) == CHAPTER_FILES
    assert [name for name in CHAPTER_FILES if built[name] != committed[name]] == []
    assert sum(len(json.loads(text)["verses"]) for text in built.values()) == 879


def test_the_notices_of_a_committed_verse_come_before_its_watch_outs():
    # The order is kept by whoever writes the hints: the build does not ask for it.
    wrong = []
    for name in CHAPTER_FILES:
        for v in json.loads((ROOT / JOHN / name).read_text(encoding="utf-8"))["verses"]:
            kinds = [hint["kind"] for hint in v["hints"]]
            if kinds != sorted(kinds, key=["notice", "watch-out"].index):
                wrong.append((name, v["verse"]))
    assert wrong == []
