"""The sentences of a chapter: syntax.tsv and the hand-written labels joined into its JSON."""

import json
import re
import shutil
import unicodedata

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from backbone_by_hand import SENTENCES, output
from build import DataError, build, main
from test_build import (
    JOHN,
    ROOT,
    assert_main_refuses,
    assert_refused,
    edited,
    names,
    outputs,
    write,
    write_links,
    write_meanings,
    write_sources,
)

# A small Gospel. One sentence runs from 5:3 into 5:4; 5:5 has two, the second without a verb.
GREEK = {
    (5, 3): "Οὕτως ADV οὕτως|ἠγάπησεν V-AAI-3S ἀγαπάω|ὥστε CONJ ὥστε|ἔδωκεν, V-AAI-3S δίδωμι",
    (5, 4): (
        "ἵνα CONJ ἵνα|ὁ T-NSM ὁ|πιστεύων V-PAP-NSM πιστεύω|μὴ PRT-N μή|ἀπόληται V-2AMS-3S ἀπόλλυμι|"
        "ἀλλ’ CONJ ἀλλά|ἔχῃ V-PAS-3S ἔχω|ζωήν. N-ASF ζωή"
    ),
    (5, 5): (
        "ὃ R-ASN ὅς|ἔχω V-PAI-1S ἔχω|δεῖ V-PAI-3S δεῖ|λαβεῖν. V-2AAN λαμβάνω|"
        "Πνεῦμα N-NSN πνεῦμα|ὁ T-NSM ὁ|Θεός. N-NSM θεός"
    ),
    (6, 1): "ὅτε ADV ὅτε|ἦλθεν, V-2AAI-3S ἔρχομαι|εἶδεν. V-2AAI-3S ὁράω",
}
# "word sentence clause parent role", one row for each word above.
SYNTAX = {
    (5, 3): ["1 1 - -", "1 1 - main", "1 2 1 link", "1 2 1 verb"],
    (5, 4): [
        "1 3 2 link",
        "1 3 2 -",
        "1 3 2 -",
        "1 3 2 -",
        "1 3 2 verb",
        "1 4 2 -",
        "1 4 2 verb",
        "1 4 2 -",
    ],
    (5, 5): [
        "2 1 - -",
        "2 1 - relative",
        "2 1 - main",
        "2 1 - -",
        "3 1 - -",
        "3 1 - -",
        "3 1 - -",
    ],
    (6, 1): ["4 1 2 link", "4 1 2 verb", "4 2 - main"],
}
HEADER = "verse\tword\tkinds\tnote"
LABELS = {
    5: ["3\t3\tresult\t", "4\t1\tpurpose/result\tScholars differ here."],
    6: ["1\t1\ttime\tIt sets the scene."],
}
SENTENCES_5 = [
    {
        "id": "5:3:1",
        "main": [[3, 2]],
        "clauses": [
            {"words": [[3, 1], [3, 2]], "depth": 0},
            {
                "words": [[3, 3], [3, 4]],
                "depth": 1,
                "link": [3, 3],
                "kinds": ["result"],
                "note": "",
                "checked": False,
            },
            {
                "words": [[4, 1], [4, 2], [4, 3], [4, 4], [4, 5]],
                "depth": 2,
                "link": [4, 1],
                "kinds": ["purpose", "result"],
                "note": "Scholars differ here.",
                "checked": False,
            },
            {"words": [[4, 6], [4, 7], [4, 8]], "depth": 2},
        ],
        "verbs": [
            {"word": [3, 4], "why": "link", "link": [3, 3]},
            {"word": [4, 3], "why": "participle"},
            {"word": [4, 5], "why": "link", "link": [4, 1]},
            {"word": [4, 7], "why": "link", "link": [4, 1]},
        ],
    },
    {
        "id": "5:5:1",
        "main": [[5, 3]],
        "clauses": [{"words": [[5, 1], [5, 2], [5, 3], [5, 4]], "depth": 0}],
        "verbs": [
            {"word": [5, 2], "why": "relative"},
            {"word": [5, 4], "why": "infinitive"},
        ],
    },
    {
        "id": "5:5:5",
        "main": [],
        "clauses": [{"words": [[5, 5], [5, 6], [5, 7]], "depth": 0}],
        "verbs": [],
    },
]
SENTENCES_6 = [
    {
        "id": "6:1:1",
        "main": [[1, 3]],
        "clauses": [
            {
                "words": [[1, 1], [1, 2]],
                "depth": 1,
                "link": [1, 1],
                "kinds": ["time"],
                "note": "It sets the scene.",
                "checked": False,
            },
            {"words": [[1, 3]], "depth": 0},
        ],
        "verbs": [{"word": [1, 2], "why": "link", "link": [1, 1]}],
    }
]


def write_labels(root, chapter, rows_):
    write(root / JOHN / "backbone" / f"{chapter:02}.tsv", [HEADER, *rows_])


def write_syntax(root, syntax):
    lines = ["chapter\tverse\tword\tsentence\tclause\tparent\trole"]
    for (chapter, verse), words in syntax.items():
        for n, word in enumerate(words, 1):
            cells = ["" if cell == "-" else cell for cell in word.split(" ")]
            lines.append("\t".join([str(chapter), str(verse), str(n), *cells]))
    write(root / JOHN / "sources" / "syntax.tsv", lines)


def write_small_backbone(root):
    ubg = {place: "Słowo" for place in GREEK}
    write_sources(root, GREEK, GREEK, ubg, {})
    for chapter in (5, 6):
        verses = [verse for in_chapter, verse in GREEK if in_chapter == chapter]
        write_links(root, chapter, [f"{verse}\t0\tSłowo=" for verse in verses])
    lemmas = {word.split(" ")[2] for words in GREEK.values() for word in words.split("|")}
    write_meanings(root, [f"{lemma}\tmeaning" for lemma in sorted(lemmas)])
    write(root / JOHN / "topics.txt", [])
    write_syntax(root, SYNTAX)
    for chapter, rows_ in LABELS.items():
        write_labels(root, chapter, rows_)
    return root


@pytest.fixture
def root(tmp_path):
    return write_small_backbone(tmp_path)


# What the build produces


def test_a_chapter_has_its_sentences(root):
    assert build(root, 5)["sentences"] == SENTENCES_5
    assert build(root, 6)["sentences"] == SENTENCES_6


def test_the_rest_of_the_file_does_not_change_by_a_byte(root):
    main(root)
    with_sentences = outputs(root)
    shutil.rmtree(root / JOHN / "backbone")
    main(root)
    without = outputs(root)
    for name, sentences in [("05.json", SENTENCES_5), ("06.json", SENTENCES_6)]:
        data = json.loads(without[name])
        assert list(data) == ["chapter", "verses"]
        # Comparing the text also pins the order of the keys.
        text = json.dumps(data | {"sentences": sentences}, ensure_ascii=False, indent=2) + "\n"
        assert with_sentences[name].decode("utf-8") == text


def test_a_chapter_without_labels_has_no_sentences(root):
    # Complete or absent, never half.
    (root / JOHN / "backbone" / "05.tsv").unlink()
    main(root)
    assert "sentences" not in json.loads(outputs(root)["05.json"])
    assert json.loads(outputs(root)["06.json"])["sentences"] == SENTENCES_6


def test_a_chapter_without_labels_needs_no_syntax(root):
    shutil.rmtree(root / JOHN / "backbone")
    (root / JOHN / "sources" / "syntax.tsv").unlink()
    assert list(build(root, 5)) == ["chapter", "verses"]


def test_a_chapter_without_links_needs_labels_with_no_rows(root):
    write_syntax(root, SYNTAX | {(6, 1): ["4 1 - -", "4 1 - relative", "4 1 - main"]})
    write_labels(root, 6, [])
    (sentence,) = build(root, 6)["sentences"]
    assert sentence["clauses"] == [{"words": [[1, 1], [1, 2], [1, 3]], "depth": 0}]


def test_a_sentence_may_be_interrupted_by_another(root):
    # As when a speech stands in the middle of the sentence that reports it.
    write_syntax(root, SYNTAX | {(6, 1): ["4 1 - -", "5 1 - main", "4 1 - main"]})
    write_labels(root, 6, [])
    assert build(root, 6)["sentences"] == [
        {
            "id": "6:1:1",
            "main": [[1, 3]],
            "clauses": [{"words": [[1, 1], [1, 3]], "depth": 0}],
            "verbs": [],
        },
        {
            "id": "6:1:2",
            "main": [[1, 2]],
            "clauses": [{"words": [[1, 2]], "depth": 0}],
            "verbs": [],
        },
    ]


def test_a_dependent_clause_that_stands_alone_is_at_the_top(root):
    write_syntax(root, SYNTAX | {(6, 1): ["4 1 - link", "4 1 - verb", "5 1 - main"]})
    first, _ = build(root, 6)["sentences"]
    assert first == {
        "id": "6:1:1",
        "main": [],
        "clauses": [
            {
                "words": [[1, 1], [1, 2]],
                "depth": 0,
                "link": [1, 1],
                "kinds": ["time"],
                "note": "It sets the scene.",
                "checked": False,
            }
        ],
        "verbs": [{"word": [1, 2], "why": "link", "link": [1, 1]}],
    }


def test_a_word_that_points_does_not_carry_the_sentence(root):
    write_syntax(root, SYNTAX | {(6, 1): ["4 1 - -", "4 1 - pointer", "4 1 - main"]})
    write_labels(root, 6, [])
    assert build(root, 6)["sentences"] == [
        {
            "id": "6:1:1",
            "main": [[1, 3]],
            "clauses": [{"words": [[1, 1], [1, 2], [1, 3]], "depth": 0}],
            "verbs": [{"word": [1, 2], "why": "pointer"}],
        }
    ]


# The second tenses have a 2 before the tense, so the voice stands one place further on. A voice may
# be P or N, the letters of the participle and the infinitive.
CODES = dict.fromkeys(
    ["V-2API-3S", "V-2APS-3S", "V-2FPI-3S", "V-2AOI-3S", "V-PNI-3S", "V-2AAI-3S"], "relative"
)
CODES |= dict.fromkeys(["V-2APP-NSM", "V-2AAP-NSM", "V-PNP-NSM"], "participle")
CODES |= dict.fromkeys(["V-2APN", "V-2AAN", "V-PNN", "V-PPN"], "infinitive")


@pytest.mark.parametrize("code", CODES)
def test_the_reason_of_a_verb_follows_from_its_mood(root, code):
    # The second word of 5:5. Only a finite verb has the role of a relative one.
    path = root / JOHN / "sources" / "nestle1904.tsv"
    text = path.read_text(encoding="utf-8")
    assert text.count("ἔχω\tV-PAI-1S\tV-PAI-1S") == 1
    path.write_text(
        text.replace("ἔχω\tV-PAI-1S\tV-PAI-1S", f"ἔχω\t{code}\t{code}"), encoding="utf-8"
    )
    if CODES[code] != "relative":
        write_syntax(root, SYNTAX | {(5, 5): ["2 1 - -", "2 1 - -", *SYNTAX[5, 5][2:]]})
    second = build(root, 5)["sentences"][1]
    assert second["verbs"][0] == {"word": [5, 2], "why": CODES[code]}


KINDS = ["purpose", "result", "reason", "content", "condition", "time", "comparison"]


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_of_link(root, kind):
    write_labels(root, 6, [f"1\t1\t{kind}\t"])
    clause = build(root, 6)["sentences"][0]["clauses"][0]
    assert (clause["kinds"], clause["note"]) == ([kind], "")


def test_more_than_two_kinds_keep_their_order(root):
    write_labels(root, 6, ["1\t1\ttime/reason/content\tThree readings."])
    clause = build(root, 6)["sentences"][0]["clauses"][0]
    assert clause["kinds"] == ["time", "reason", "content"]


def test_the_order_of_the_labels_does_not_matter(root):
    write_labels(root, 5, LABELS[5][::-1])
    assert build(root, 5)["sentences"] == SENTENCES_5


def test_labels_may_have_a_byte_order_mark_and_any_unicode_form(root):
    write_labels(root, 6, ["1\t1\ttime\tCompare ἦλθεν."])
    composed = build(root, 6)
    path = root / JOHN / "backbone" / "06.tsv"
    text = unicodedata.normalize("NFD", path.read_text(encoding="utf-8"))
    path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    assert build(root, 6) == composed


def test_labels_are_only_read(root):
    before = {p.name: p.read_bytes() for p in (root / JOHN / "backbone").iterdir()}
    main(root)
    assert {p.name: p.read_bytes() for p in (root / JOHN / "backbone").iterdir()} == before


# Refusals

LABEL_REFUSALS = {
    "a word that is not a link": ("3\t2\ttime\t", "5:3"),
    "a word beyond the verse": ("3\t5\ttime\t", "5:3"),
    "a word that is not a number": ("3\tx\ttime\t", "5:3"),
    "a word with a leading zero": ("3\t03\ttime\t", "5:3"),
    "a verse of no chapter": ("9\t1\ttime\t", "5:9"),
    "a verse that is not a number": ("x\t1\ttime\t", "x"),
    "a link twice": ("3\t3\tresult\t", "5:3"),
    "a blank line": ("", "''"),
}
KIND_REFUSALS = {
    "no kind": "\t",
    "an unknown kind": "cause\t",
    "a kind in capitals": "Result\t",
    "an unknown kind beside a known one": "result/cause\tText.",
    "a repeated kind": "result/result\tText.",
    "an empty kind": "result/\tText.",
    "a space beside a kind": "result /purpose\tText.",
    "two kinds without a note": "result/purpose\t",
    "two kinds with a blank note": "result/purpose\t ",
    "a space before the note": "result\t Text.",
    "a space after the note": "result\tText. ",
    "a tab in the note": "result\tText.\tMore.",
    "a column missing": "result",
}


@pytest.mark.parametrize("reason", LABEL_REFUSALS)
def test_a_wrong_row_of_labels_is_refused(root, reason):
    row, place = LABEL_REFUSALS[reason]
    write_labels(root, 5, [*LABELS[5], row])
    assert_refused(root, names(place))


@pytest.mark.parametrize("reason", KIND_REFUSALS)
def test_wrong_kinds_or_a_wrong_note_are_refused(root, reason):
    write_labels(root, 5, edited(LABELS[5], 0, f"3\t3\t{KIND_REFUSALS[reason]}"))
    assert_refused(root, names("5:3"))


@pytest.mark.parametrize(("missing", "place"), [(0, "5:3"), (1, "5:4")])
def test_a_link_without_a_label_is_refused(root, missing, place):
    write_labels(root, 5, LABELS[5][:missing] + LABELS[5][missing + 1 :])
    assert_refused(root, names(place))


@pytest.mark.parametrize(
    "lines", [[], LABELS[5], ["verse\tword\tnote\tkinds", *LABELS[5]], ["verse\tword\tkinds"]]
)
def test_labels_without_their_header_are_refused(root, lines):
    write(root / JOHN / "backbone" / "05.tsv", lines)
    assert_refused(root, r"05\.tsv")


# The rows of syntax.tsv for chapter 5: what is changed, and the verse that the message names.
def without_row(rows_, at):
    return rows_[:at] + rows_[at + 1 :]


def with_cell(rows_, at, column, value):
    cells = rows_[at].split("\t")
    cells[column] = value
    return edited(rows_, at, "\t".join(cells))


VERSE, WORD, PARENT, ROLE = 1, 2, 5, 6
SYNTAX_REFUSALS = {
    "a word missing": (lambda rows_: without_row(rows_, 1), "5:3"),
    "the last word of a verse missing": (lambda rows_: without_row(rows_, 11), "5:4"),
    "the last word of the chapter missing": (lambda rows_: rows_[:-1], "5:5"),
    "a verse missing": (lambda rows_: rows_[:4] + rows_[12:], "5:4"),
    "a word twice": (lambda rows_: [rows_[0], *rows_], "5:3"),
    "a word beyond the verse": (lambda rows_: [*rows_, "5\t5\t8\t3\t1\t\t"], "5:5"),
    "a verse that the text lacks": (lambda rows_: [*rows_, "5\t6\t1\t3\t1\t\t"], "5:6"),
    "two words in the wrong order": (
        lambda rows_: [*rows_[:12], rows_[13], rows_[12], *rows_[14:]],
        "5:5",
    ),
    "an unknown role": (lambda rows_: with_cell(rows_, 1, ROLE, "subject"), "5:3"),
    "a role in capitals": (lambda rows_: with_cell(rows_, 1, ROLE, "Main"), "5:3"),
    "a space beside a role": (lambda rows_: with_cell(rows_, 1, ROLE, "main "), "5:3"),
    "a parent that is no clause": (lambda rows_: with_cell(rows_, 12, PARENT, "9"), "5:5"),
    # Clause 2 is there in the sentence before, but not in this one.
    "a parent in another sentence": (lambda rows_: with_cell(rows_, 12, PARENT, "2"), "5:5"),
    "a parent numbered 0": (lambda rows_: with_cell(rows_, 12, PARENT, "0"), "5:5"),
    # The verb of a dependent clause is explained by a link: its own, or one to go on under.
    "a dependent verb in a main clause": (lambda rows_: with_cell(rows_, 1, ROLE, "verb"), "5:3"),
    "a dependent verb with no link beside it": (
        lambda rows_: with_cell(
            with_cell(with_cell(rows_, 9, PARENT, "3"), 10, PARENT, "3"), 11, PARENT, "3"
        ),
        "5:4",
    ),
}


def syntax_rows(root):
    path = root / JOHN / "sources" / "syntax.tsv"
    header, *rows_ = path.read_text(encoding="utf-8").splitlines()
    return path, header, rows_


def write_changed_syntax(root, change):
    path, header, rows_ = syntax_rows(root)
    in_5 = [row for row in rows_ if row.startswith("5\t")]
    others = [row for row in rows_ if not row.startswith("5\t")]
    changed = change(in_5)
    assert changed != in_5
    write(path, [header, *changed, *others])


@pytest.mark.parametrize("reason", SYNTAX_REFUSALS)
def test_syntax_that_does_not_fit_the_text_is_refused(root, reason):
    change, place = SYNTAX_REFUSALS[reason]
    write_changed_syntax(root, change)
    before = syntax_rows(root)
    assert_refused(root, names(place))
    assert syntax_rows(root) == before


def test_syntax_without_a_chapter_that_has_labels_is_refused(root):
    write_changed_syntax(root, lambda rows_: [])
    assert_refused(root, r"John 5\b")


# Clause 1 is the main one, 2 hangs on it, and 3 and 4 hang on 2.
@pytest.mark.parametrize(
    "parents", [{"1": "1"}, {"1": "2"}, {"1": "3"}, {"2": "2"}, {"2": "3"}, {"4": "4"}]
)
def test_clauses_that_hang_on_themselves_are_refused(root, parents):
    def change(rows_):
        for at, row in enumerate(rows_):
            sentence, clause = row.split("\t")[3:5]
            if sentence == "1" and clause in parents:
                rows_ = with_cell(rows_, at, PARENT, parents[clause])
        return rows_

    write_changed_syntax(root, change)
    assert_refused(root, r"John 5:[34]\b")


@pytest.mark.parametrize("name", ["1.tsv", "005.tsv", "22.tsv", "05 copy.tsv", "05.txt", "notes"])
def test_labels_that_are_no_chapter_are_refused(root, name):
    write(root / JOHN / "backbone" / name, [HEADER])
    assert_main_refuses(root, "backbone", name)


def test_labels_for_a_chapter_without_translation_links_are_refused(root):
    (root / JOHN / "links-pl" / "06.tsv").unlink()
    assert_main_refuses(root, "backbone", "06.tsv")


@pytest.mark.parametrize("name", [".DS_Store", "._05.tsv", ".05.tsv.swp"])
def test_hidden_files_among_the_labels_are_ignored(root, name):
    main(root)
    before = outputs(root)
    (root / JOHN / "backbone" / name).write_bytes(b"\x00\xff")
    main(root)
    assert outputs(root) == before


def test_a_mistake_in_a_later_chapter_keeps_the_earlier_one_unwritten(root):
    write_labels(root, 6, [])
    with pytest.raises(DataError, match=names("6:1")):
        main(root)
    assert outputs(root) == {}


# Any labels are built faithfully or refused


@pytest.fixture(scope="session")
def small_backbone(tmp_path_factory):
    return write_small_backbone(tmp_path_factory.mktemp("backbone"))


@st.composite
def broken_labels(draw):
    text = "\n".join([HEADER, *LABELS[5], ""])
    at = draw(st.integers(0, len(text)))
    cut = draw(st.integers(0, 8))
    hostile = st.text(st.sampled_from("\t\n/0123459 ²٣\u0301\u2028\x85\x1c\r"), max_size=3)
    words = st.sampled_from([*KINDS, "/purpose", "result/", "3\t3\tresult\t\n", "4\t1\t"])
    extra = draw(hostile | words | st.text(max_size=3))
    # A lone surrogate cannot be written as UTF-8, so no file holds one.
    extra = extra.encode("utf-8", "ignore").decode("utf-8")
    return text[:at] + extra + text[at + cut :]


@pytest.mark.fuzz
@given(text=broken_labels())
@example(text="")
@example(text="\n")
@example(text=f"{HEADER}\n")
def test_any_labels_are_built_faithfully_or_refused(small_backbone, text):
    (small_backbone / JOHN / "backbone" / "05.tsv").write_bytes(text.encode("utf-8"))
    try:
        sentences = build(small_backbone, 5)["sentences"]
    except DataError:
        return
    # Whatever the labels say, they are all that may differ.
    labels = []
    for sentence, expected in zip(sentences, SENTENCES_5, strict=True):
        for clause, plain in zip(sentence["clauses"], expected["clauses"], strict=True):
            if "link" in plain:
                kinds, note = clause["kinds"], clause["note"]
                assert kinds
                assert len(set(kinds)) == len(kinds)
                assert set(kinds) <= set(KINDS)
                assert note == note.strip()
                assert note or len(kinds) == 1
                labels.append(f"{'/'.join(kinds)}\t{note}")
            assert clause | {"kinds": 0, "note": 0} == plain | {"kinds": 0, "note": 0}
        assert sentence | {"clauses": 0} == expected | {"clauses": 0}
    written = unicodedata.normalize("NFC", text)
    assert all(label in written for label in labels)


# The whole Gospel: the committed files, with a stand-in label for every link

LABEL = {"kinds": ["purpose", "reason"], "note": "A stand-in."}


@pytest.fixture(scope="session")
def gospel(tmp_path_factory):
    """The chapters of John as main writes them, without sentences and with them."""
    syntax = ROOT / JOHN / "sources" / "syntax.tsv"
    assert syntax.exists(), "there is no data/john/sources/syntax.tsv"
    root = tmp_path_factory.mktemp("gospel")
    shutil.copytree(ROOT / JOHN, root / JOHN, ignore=shutil.ignore_patterns("??.json", "backbone"))
    main(root)
    without = outputs(root)
    labels = {chapter: [] for chapter in range(1, 22)}
    for line in syntax.read_text(encoding="utf-8").splitlines()[1:]:
        chapter, verse, word, *_, role = line.split("\t")
        if role == "link":
            labels[int(chapter)].append(f"{verse}\t{word}\tpurpose/reason\t{LABEL['note']}")
    for chapter, rows_ in labels.items():
        write_labels(root, chapter, rows_)
    main(root)
    return without, outputs(root)


def sentences_of(files):
    """(chapter, sentence) for every sentence of the files."""
    data = [json.loads(files[name]) for name in sorted(files)]
    return [(chapter["chapter"], s) for chapter in data for s in chapter["sentences"]]


def test_the_chapters_of_john_change_only_by_their_sentences(gospel):
    without, with_sentences = gospel
    assert len(without) == len(with_sentences) == 21
    for name, old in without.items():
        # The end of the last verse is where the sentences follow.
        kept = old.decode("utf-8").removesuffix("\n}\n")
        assert with_sentences[name].decode("utf-8").startswith(f'{kept},\n  "sentences": [')
        assert list(json.loads(with_sentences[name])) == ["chapter", "verses", "sentences"]


def test_every_word_of_john_is_in_exactly_one_clause(gospel):
    files = gospel[1]
    found = [
        (chapter, *word)
        for chapter, s in sentences_of(files)
        for c in s["clauses"]
        for word in c["words"]
    ]
    data = [json.loads(files[name]) for name in sorted(files)]
    words = [
        (c["chapter"], v["verse"], w["n"]) for c in data for v in c["verses"] for w in v["greek"]
    ]
    assert len(words) == 15643
    assert sorted(found) == words


def test_every_sentence_of_john_has_an_id_of_its_own(gospel):
    ids, firsts = [], []
    for chapter, sentence in sentences_of(gospel[1]):
        first = min(word for clause in sentence["clauses"] for word in clause["words"])
        assert sentence["id"] == f"{chapter}:{first[0]}:{first[1]}"
        ids.append(sentence["id"])
        firsts.append((chapter, *first))
    assert len(set(ids)) == len(ids)
    assert firsts == sorted(firsts)


def test_the_depths_and_links_of_john_agree(gospel):
    for _, sentence in sentences_of(gospel[1]):
        name, clauses = sentence["id"], sentence["clauses"]
        depths = {clause["depth"] for clause in clauses}
        # A clause hangs on one that is a step above it, so no step is left out.
        assert depths == set(range(max(depths) + 1)), name
        assert [c["words"][0] for c in clauses] == sorted(c["words"][0] for c in clauses), name
        for clause in clauses:
            assert clause["words"] == sorted(clause["words"]), name
            if "link" in clause:
                assert list(clause) == ["words", "depth", "link", "kinds", "note", "checked"]
                assert clause["link"] in clause["words"], name
                assert {k: clause[k] for k in LABEL} == LABEL
                assert clause["checked"] is False
            else:
                assert list(clause) == ["words", "depth"], name


def test_every_verb_of_john_is_explained_once(gospel):
    files = gospel[1]
    codes = {}
    for name in sorted(files):
        data = json.loads(files[name])
        for verse in data["verses"]:
            for word in verse["greek"]:
                codes[data["chapter"], verse["verse"], word["n"]] = word["code"]
    seen = []
    for chapter, sentence in sentences_of(files):
        links = [clause["link"] for clause in sentence["clauses"] if "link" in clause]
        main_words = sentence["main"]
        words = [verb["word"] for verb in sentence["verbs"]]
        assert main_words == sorted(main_words)
        assert words == sorted(words)
        for word in main_words:
            assert re.match(r"V-2?..[ISMO]", codes[chapter, *word]), sentence["id"]
        for verb in sentence["verbs"]:
            mood = re.match(r"V-2?..(.)", codes[chapter, *verb["word"]])[1]
            finite = {"link", "relative", "pointer"}
            wanted = {"P": {"participle"}, "N": {"infinitive"}}.get(mood, finite)
            assert verb["why"] in wanted, sentence["id"]
            assert ("link" in verb) == (verb["why"] == "link"), sentence["id"]
            assert verb.get("link", links and links[0]) in [*links, []], sentence["id"]
        seen += [(chapter, *word) for word in main_words + words]
    assert sorted(seen) == [place for place, code in codes.items() if code.startswith("V-")]


@pytest.mark.parametrize("name", SENTENCES)
def test_a_sentence_of_john_as_written_out_by_hand(gospel, name):
    found = {sentence["id"]: sentence for _, sentence in sentences_of(gospel[1])}
    assert found.get(name) == output(name, SENTENCES[name], LABEL)
