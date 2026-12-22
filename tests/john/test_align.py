import csv
import json
import re
import shutil
import unicodedata
from pathlib import Path

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from align import Segment, Word, links, match, unmatched

ROOT = Path(__file__).resolve().parents[2]
SOURCES = Path("data") / "john" / "sources"
CORRECTIONS = Path("data") / "john" / "links-en" / "corrections.tsv"


def words(text):
    """Words from "form form/lemma"; without a slash the form is its own lemma."""
    pairs = [item.split("/") for item in text.split()]
    return [Word(pair[0], pair[-1]) for pair in pairs]


def shown(segments):
    """The notation of index.html: words=numbers, segments separated by a slash."""
    return "/".join(f"{s.text}={','.join(map(str, s.greek))}" for s in segments)


# match: words that are the same


def test_identical_verses_map_one_to_one():
    verse = words("Ἐν ἀρχῇ ἦν ὁ Λόγος, καὶ ὁ Λόγος ἦν πρὸς τὸν Θεόν")
    assert match(verse, verse) == {n: n for n in range(1, 13)}


@pytest.mark.parametrize(("nestle", "sblgnt"), [("", ""), ("ἦν", ""), ("", "ἦν")])
def test_an_empty_side_maps_nothing(nestle, sblgnt):
    assert match(words(nestle), words(sblgnt)) == {}


def test_accents_case_and_punctuation_do_not_matter():
    # The lemmas differ on purpose: only the forms can bring these words together.
    nestle = words("(Καὶ/a —οὐχ/b Λόγος,/c τίς/d ἀλλ’/e")
    sblgnt = words("καί/v οὐχ/w λόγος/x τις/y ἀλλ/z")
    assert match(nestle, sblgnt) == {n: n for n in range(1, 6)}


@pytest.mark.parametrize(
    ("nestle", "sblgnt"),
    [
        ("ἴδε/ὁράω", "ἴδε/ἴδε"),
        ("Μαριὰμ/Μαρία", "Μαριὰμ/Μαριάμ"),
        ("εἴρηκα/εἶπον", "εἴρηκα/λέγω"),
        ("δοῦλος/δοῦλος(II)", "δοῦλος/δοῦλος"),
    ],
)
def test_the_same_form_matches_whatever_its_lemma(nestle, sblgnt):
    assert match(words(nestle), words(sblgnt)) == {1: 1}


# match: words that only one edition has


def test_an_extra_nestle_word_shifts_only_later_numbers():
    nestle = words("ἀπέστειλαν πρὸς αὐτὸν οἱ Ἰουδαῖοι")
    sblgnt = words("ἀπέστειλαν οἱ Ἰουδαῖοι")
    assert match(nestle, sblgnt) == {1: 1, 2: 4, 3: 5}


def test_an_extra_sblgnt_word_shifts_only_later_numbers_and_is_absent():
    nestle = words("ὁ μὴ πιστεύων")
    sblgnt = words("ὁ δὲ μὴ πιστεύων")
    assert match(nestle, sblgnt) == {1: 1, 3: 2, 4: 3}


@pytest.mark.parametrize(
    ("nestle", "sblgnt", "expected"),
    [
        # The longest run the two sides share, "καὶ ὁ καὶ", is on different occurrences.
        # Taking it first would shift three words and lose the others.
        ("καὶ ὁ καὶ ὁ καὶ", "καὶ ὁ δὲ καὶ ὁ καὶ", {1: 1, 2: 2, 4: 3, 5: 4, 6: 5}),
        ("καὶ ὁ δὲ καὶ ὁ καὶ", "καὶ ὁ καὶ ὁ καὶ", {1: 1, 2: 2, 3: 4, 4: 5, 5: 6}),
        ("ἀμὴν ἀμὴν λέγω", "ἀμὴν δὲ ἀμὴν λέγω", {1: 1, 3: 2, 4: 3}),
    ],
)
def test_a_repeated_word_keeps_its_own_occurrence(nestle, sblgnt, expected):
    assert match(words(nestle), words(sblgnt)) == expected


@pytest.mark.parametrize(
    ("nestle", "sblgnt"), [("αὐτὸν πάλιν", "πάλιν αὐτὸν"), ("ζώσει σε", "σε ζώσει")]
)
def test_of_two_swapped_words_one_is_matched_to_itself(nestle, sblgnt):
    # An increasing mapping cannot hold both, and nothing says which one moved.
    assert match(words(nestle), words(sblgnt)) in ({1: 2}, {2: 1})


# match: words that differ in form


@pytest.mark.parametrize(
    ("nestle", "sblgnt"),
    [
        ("Ἰωάνης/Ἰωάννης", "Ἰωάννης/Ἰωάννης"),
        ("Δαυεὶδ/Δαυίδ", "Δαυὶδ/Δαυίδ"),
        ("οὐκ/οὐ", "οὐ/οὐ"),
        ("εἶπεν/λέγω", "εἶπε/λέγω"),
        ("εἶπαν/λέγω", "εἶπον/λέγω"),
        ("ἀλλ’/ἀλλά", "ἀλλὰ/ἀλλά"),
        ("Μαριὰμ/Μαρία", "Μαρία/Μαρία"),
        ("ἐγείρεται/ἐγείρω", "ἠγέρθη/ἐγείρω"),
        # SBLGNT's lemma for this word has no accent or breathing.
        ("Ῥαββουνεί/ῥαββουνί", "Ραββουνι/ραββουνι"),
    ],
)
def test_differing_forms_match_when_their_lemmas_agree(nestle, sblgnt):
    assert match(words(nestle), words(sblgnt)) == {1: 1}


def test_words_with_agreeing_lemmas_are_paired_in_order_around_the_others():
    nestle = words("εἰς τὴν/ὁ ἀλήθειαν/ἀλήθεια πᾶσαν/πᾶς")
    sblgnt = words("ἐν τῇ/ὁ ἀληθείᾳ/ἀλήθεια πάσῃ/πᾶς")
    assert match(nestle, sblgnt) == {2: 2, 3: 3, 4: 4}


def test_an_extra_word_beside_a_differing_form_does_not_take_its_place():
    assert match(words("ἦν Ἰωάνης/Ἰωάννης"), words("ἦν ὁ Ἰωάννης")) == {1: 1, 3: 2}
    assert match(words("ἦν ὁ Ἰωάνης/Ἰωάννης"), words("ἦν Ἰωάννης")) == {1: 1, 2: 3}


def test_the_same_form_wins_over_an_earlier_word_with_the_same_lemma():
    assert match(words("ἦν/εἰμί ἐστιν/εἰμί"), words("ἐστιν/εἰμί")) == {1: 2}
    assert match(words("ἐστιν/εἰμί"), words("ἦν/εἰμί ἐστιν/εἰμί")) == {2: 1}


@pytest.mark.parametrize(
    ("nestle", "sblgnt"),
    [
        ("Υἱὸς/υἱός", "ἐκλεκτὸς/ἐκλεκτός"),
        ("Κύριος/κύριος", "Ἰησοῦς/Ἰησοῦς"),
        # Close in letters, yet different words: "place" and "mark", "I condemn" and
        # "I judge", "therefore" and "not".
        ("τόπον/τόπος", "τύπον/τύπος"),
        ("κατακρίνω/κατακρίνω", "κρίνω/κρίνω"),
        ("οὖν/οὖν", "οὐ/οὐ"),
        # One word in one edition, two in the other: no single number is right.
        ("οὐδὲν/οὐδείς", "οὐδὲ/οὐδέ ἓν/εἷς"),
        ("Μή/μή ποτε/πότε", "μήποτε/μήποτε"),
    ],
)
def test_a_shared_position_alone_does_not_match(nestle, sblgnt):
    around = [Word("ὁ", "ὁ")], [Word("ἦν", "εἰμί")]
    left = [*around[0], *words(nestle), *around[1]]
    right = [*around[0], *words(sblgnt), *around[1]]
    assert match(left, right) == {1: 1, len(right): len(left)}


def test_an_unassimilated_syn_before_sigma_is_only_a_spelling():
    # The one spelling that agreeing lemmas do not already cover in John (19:32). The rule
    # is this narrow because dropping any nu would also make οὖν the same as οὐ.
    nestle = words("τοῦ συνσταυρωθέντος/συσταυρόω αὐτῷ")
    sblgnt = words("τοῦ συσταυρωθέντος/συσταυρόομαι αὐτῷ")
    assert match(nestle, sblgnt) == {1: 1, 2: 2, 3: 3}


# match: properties

# Few words, so that nearly every verse repeats some. The pairs share a form without the
# lemma, or the lemma without the form.
COMMON = words("ὁ/ὁ τοῦ/ὁ καὶ/καί αὐτὸς/αὐτός αὐτὸς/ἑαυτοῦ ἦν/εἰμί ἐστιν/εἰμί οὗ/ὅς οὐκ/οὐ οὐ/οὐ")
NESTLE_ONLY = words("ἄγγελος ὕδωρ")
SBLGNT_ONLY = words("γυνή πατήρ")
VERSES = st.lists(st.sampled_from(COMMON), max_size=10)


def letters(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if c.isalpha()).lower()


@st.composite
def edited(draw):
    """A verse and the same verse after a few small edits."""
    verse = draw(VERSES)
    other = list(verse)
    for _ in range(draw(st.integers(0, 3))):
        at = draw(st.integers(0, len(other)))
        cut = draw(st.integers(0, 2))
        other[at : at + cut] = draw(st.lists(st.sampled_from(COMMON), max_size=2))
    return verse, other


@st.composite
def with_extra_words(draw):
    """A verse with words of its own added on each side, and the only right mapping."""
    nestle, sblgnt, expected = [], [], {}
    for word in [*draw(VERSES), None]:
        nestle += draw(st.lists(st.sampled_from(NESTLE_ONLY), max_size=1))
        sblgnt += draw(st.lists(st.sampled_from(SBLGNT_ONLY), max_size=1))
        if word:
            nestle.append(word)
            sblgnt.append(word)
            expected[len(sblgnt)] = len(nestle)
    return nestle, sblgnt, expected


@pytest.mark.fuzz
@given(VERSES)
def test_any_verse_maps_to_itself_one_to_one(verse):
    assert match(verse, verse) == {n: n for n in range(1, len(verse) + 1)}


@pytest.mark.fuzz
@given(st.one_of(edited(), st.tuples(VERSES, VERSES)))
@example((words("ὁ ἦν"), words("ἦν ὁ")))
def test_a_mapping_is_increasing_in_range_and_joins_only_the_same_word(verses):
    nestle, sblgnt = verses
    pairs = sorted(match(nestle, sblgnt).items())
    for (s, n), (later_s, later_n) in zip(pairs, pairs[1:], strict=False):
        assert s < later_s and n < later_n
    for s, n in pairs:
        assert 1 <= s <= len(sblgnt) and 1 <= n <= len(nestle)
        a, b = nestle[n - 1], sblgnt[s - 1]
        assert letters(a.text) == letters(b.text) or letters(a.lemma) == letters(b.lemma)


@pytest.mark.fuzz
@given(with_extra_words())
def test_extra_words_never_move_a_link_to_another_occurrence(case):
    nestle, sblgnt, expected = case
    assert match(nestle, sblgnt) == expected


# links: the committed sources


def committed(name):
    with open(ROOT / SOURCES / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE))


def reference(identifier):
    """Chapter and verse of an id such as n43001001001 or 43001001001."""
    digits = identifier.removeprefix("n")
    return int(digits[2:5]), int(digits[5:8])


@pytest.fixture(scope="module")
def bsb():
    verses = {}
    for row in committed("bsb.tsv"):
        space = "" if row["skip_space_after"] else " "
        key = reference(row["id"])
        verses[key] = verses.get(key, "") + row["text"] + space
    return {key: text.strip() for key, text in verses.items()}


@pytest.fixture(scope="module")
def published(tmp_path_factory):
    """A root with the committed sources and no corrections.

    The conversion is tested here, so that no correction can hide a fault in it and no new
    correction can break these tests."""
    root = tmp_path_factory.mktemp("published")
    shutil.copytree(ROOT / SOURCES, root / SOURCES)
    return root


@pytest.fixture(scope="module")
def nestle_size():
    size = {}
    for row in committed("nestle1904.tsv"):
        chapter, verse = map(int, row["BCV"].removeprefix("John ").split(":"))
        size[chapter, verse] = size.get((chapter, verse), 0) + 1
    return size


@pytest.fixture(scope="module")
def john(bsb, published):
    return {verse: links(published, *verse) for verse in bsb}


@pytest.fixture(scope="module")
def report(bsb, published):
    return {verse: found for verse in bsb if (found := unmatched(published, *verse))}


def assert_sound(verses, bsb, nestle_size):
    """The text of BSB, unchanged, and ordered numbers of words that Nestle has."""
    assert len(verses) == 878
    for verse, segments in verses.items():
        assert " ".join(s.text for s in segments) == bsb[verse], verse
        for segment in segments:
            assert any(c.isalnum() for c in segment.text), (verse, segment)
            assert segment.greek == sorted(set(segment.greek)), (verse, segment)
            assert all(1 <= n <= nestle_size[verse] for n in segment.greek), (verse, segment)


def committed_corrections():
    """The hand-written links of BSB as text, by chapter and verse."""
    _, *rows = (ROOT / CORRECTIONS).read_text(encoding="utf-8").splitlines()
    cells = [row.split("\t") for row in rows]
    corrections = {(int(chapter), int(verse)): text for chapter, verse, text in cells}
    assert len(corrections) == len(rows) > 0
    return corrections


def test_the_first_verses_equal_the_page_where_nothing_is_corrected(john):
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    expected = [json.loads(text) for text in re.findall(r'^en:(".*")\}', page, re.MULTILINE)]
    assert len(expected) == 18
    # The page has the corrected links; this is about the conversion of the published ones.
    kept = {n: text for n, text in enumerate(expected, 1) if (1, n) not in committed_corrections()}
    assert len(kept) >= 14
    assert {n: shown(john[1, n]) for n in kept} == kept


def test_every_verse_keeps_its_text_and_has_ordered_numbers_of_nestle(john, bsb, nestle_size):
    assert_sound(john, bsb, nestle_size)


def test_the_committed_corrections_are_sound(bsb, nestle_size):
    assert_sound({verse: links(ROOT, *verse) for verse in bsb}, bsb, nestle_size)
    if (ROOT / CORRECTIONS).exists():
        _, *rows = (ROOT / CORRECTIONS).read_text(encoding="utf-8").splitlines()
        assert {tuple(map(int, row.split("\t")[:2])) for row in rows} <= bsb.keys()


def links_by_word(segments):
    """The Greek numbers of each English word, however the words are joined in segments."""
    return [(word, s.greek) for s in segments for word in s.text.split(" ")]


@pytest.mark.skipif(not (ROOT / CORRECTIONS).exists(), reason="no corrections are written yet")
def test_every_committed_correction_is_read_in_order_and_changes_a_link(john):
    corrections = committed_corrections()
    assert list(corrections) == sorted(corrections)
    for verse, text in corrections.items():
        assert shown(links(ROOT, *verse)) == text, verse
    # A correction that repeats the published links would only hide later changes to them.
    useless = [v for v in corrections if links_by_word(links(ROOT, *v)) == links_by_word(john[v])]
    assert useless == []


def test_neighbours_with_the_same_links_are_joined_unless_punctuation_is_between(john):
    for verse, segments in john.items():
        for left, right in zip(segments, segments[1:], strict=False):
            if left.greek and left.greek == right.greek:
                assert not (left.text[-1].isalnum() and right.text[0].isalnum()), (verse, left)


def test_every_linked_greek_word_is_either_linked_or_reported(john, report):
    linked = {}
    for record in json.loads((ROOT / SOURCES / "bsb-links.json").read_text(encoding="utf-8")):
        for source in record["source"]:
            linked.setdefault(reference(source), set()).add(source)
    # The published alignment has no links at all for 14:13.
    assert john.keys() - linked.keys() == {(14, 13)}
    for verse, segments in john.items():
        kept = {n for segment in segments for n in segment.greek}
        assert len(kept) + len(report.get(verse, [])) == len(linked.get(verse, [])), verse


def test_a_verse_the_bsb_lacks_has_no_links_and_nothing_to_report(published):
    assert links(published, 5, 4) is None
    assert unmatched(published, 5, 4) == []


# Worked out from the two Greek texts by hand.
VERSES_BY_HAND = {
    # Nestle adds πρὸς αὐτὸν as words 10 and 11.
    (1, 19): (
        "And=1/this=2/was=3/John’s=6,7/testimony=5/when=8/the=12/Jews=13/of=14/Jerusalem=15/"
        "sent=9/priests=16/and=17/Levites=18/to=19/ask=20/him,=21/“Who=23/are=24/you?”=22"
    ),
    # οὗ (5) and οὐκ (6) are the same letters once SBLGNT writes οὐ; Nestle adds ἐγὼ (8).
    (1, 27): (
        "He is the One who=1/comes=4/after=2/me,=3/the=13/straps=14/of whose=5/sandals=16/"
        "I=/am=7/not=6/worthy=9/to=10/untie.”=11"
    ),
    # Nestle lacks the δὲ behind "but".
    (3, 18): (
        "Whoever=1/believes=2/in=3/Him=4/is not condemned,=5,6/but=/whoever=7/"
        "does not believe=8,9/has already been condemned,=10,11/because=12/"
        "he has not believed=13,14/in=15/the=16/name=17/of God’s=22/one and only=19/Son.=20"
    ),
    # Nestle goes on after ἄνθρωπος (7) and ends with a second one (12).
    (7, 46): ("“Never has=4/anyone=/spoken=5/like=/this=/man!”=7/the=2/officers=3/answered.=1"),
    # SBLGNT lacks αὐτῇ (8); its κρίνω is not Nestle's κατακρίνω (14).
    (8, 11): (
        "“No one,=4/Lord,”=5/she answered.=3/“Then neither=11/do I=12/condemn=/you,”=13/"
        "Jesus=10/declared.=6/“Now=/go=15/and=16/sin=18/no more.”=17"
    ),
    # SBLGNT puts the second τὰς ἐντολὰς before τοῦ πατρός μου. The first pair (2, 3) must
    # not take its link.
    (15, 10): (
        "If=1/you keep=5/My=4/commandments,=3/you will remain=6/in=7/My=10/love,=9/"
        "just as=11/I=12/have kept=18/My=15/Father’s=14/commandments=/and=19/remain=20/"
        "in=22/His=21/love.=24"
    ),
    # Τοῦτο stands before τί in Nestle and after ἐστιν in SBLGNT, which also lacks τὸ (8).
    (16, 18): (
        "They kept asking,=1/“Why=4/is=5/He saying,=7/‘a=/little while’?=9/"
        "We do not understand=10,11/what=12/He is saying.”=13"
    ),
    # λέγει αὐτῷ, τὸ τρίτον, φιλεῖς με and εἶπεν αὐτῷ all repeat; SBLGNT adds ὁ before the
    # last Ἰησοῦς, and its πρόβατά is not Nestle's προβάτιά (36).
    (21, 17): (
        "Jesus asked=1/a=3/third time,=4/“Simon=5/son of John,=6/do you love=7/Me?”=8/"
        "Peter=11/was deeply hurt=9/that=12/Jesus had asked=13/him=14/a third time,=16/"
        "“Do you love=17/Me?”=18/“Lord,=22/You=24/know=25/all things,”=23/he replied.=20/"
        "“You=26/know=27/I love=29/You.”=30/Jesus=33/said=31/to him,=32/“Feed=34/My=37/"
        "sheep.="
    ),
}


@pytest.mark.parametrize("verse", VERSES_BY_HAND)
def test_verses_whose_editions_differ(john, verse):
    assert shown(john[verse]) == VERSES_BY_HAND[verse]


# Every linked SBLGNT word without a Nestle counterpart, read against both texts.
REPORT = {
    (1, 26): "ἕστηκεν",
    (1, 34): "ἐκλεκτὸς",
    (2, 15): "ἀνέστρεψεν",
    (3, 18): "δὲ",
    (3, 27): "οὐδὲ ἓν",
    (4, 1): "Ἰησοῦς",
    (4, 5): "τῷ",
    (4, 11): "ἡ γυνή",
    (4, 17): "αὐτῷ",
    (4, 24): "αὐτὸν",
    (4, 29): "ὅσα",
    (4, 51): "αὐτοῦ",
    (5, 2): "Βηθεσδά",
    (5, 15): "ἀνήγγειλεν",
    (5, 19): "ἐὰν",
    (5, 29): "δὲ",
    (6, 2): "ἐθεώρουν",
    (6, 52): "αὐτοῦ",
    (6, 66): "ἐκ",
    (7, 3): "σοῦ",
    (7, 8): "οὐ",
    (7, 26): "μήποτε",
    (8, 4): "ἐπ αὐτοφόρῳ",
    (8, 6): "μὴ προσποιούμενος",
    (8, 7): "ἐπ αὐτὴν",
    (8, 9): "καθ εἷς οὖσα",
    (8, 11): "κρίνω",
    (8, 16): "πατήρ",
    (9, 6): "ἐπέχρισεν",
    (9, 31): "ἁμαρτωλῶν",
    (10, 7): "αὐτοῖς",
    (10, 31): "οὖν",
    (10, 32): "καλὰ",
    (13, 2): "Ἰσκαριώτου",
    (13, 24): "πυθέσθαι",
    (14, 5): "δυνάμεθα εἰδέναι",
    (14, 7): "αὐτόν",
    (15, 10): "ἐντολὰς",
    (16, 13): "ἐν",
    (18, 29): "κατὰ",
    (18, 34): "σεαυτοῦ",
    (19, 21): "εἰμί",
    (19, 24): "ἡ λέγουσα",
    (21, 11): "οὖν",
    (21, 14): "ὁ",
    (21, 16): "πρόβατά",
    (21, 17): "πρόβατά",
}
# Two neighbours change places, so either may be the one that is left over.
SWAPPED = {(10, 39): {"πάλιν", "αὐτὸν"}, (21, 18): {"σε", "ζώσει"}}


def test_the_report_names_every_linked_word_without_a_counterpart(report):
    assert {v: " ".join(found) for v, found in report.items() if v not in SWAPPED} == REPORT
    for verse, either in SWAPPED.items():
        assert len(report[verse]) == 1 and report[verse][0] in either, verse


# links: cases John does not contain, or not in a verse whose published links are sound


def write_sources(root, nestle, sblgnt, bsb, records):
    """Verse 2:3 in the format of the extracts, between verses whose numbers look like it.

    A BSB token ending in "_" has no space after it."""
    folder = root / SOURCES
    folder.mkdir(parents=True)
    greek = ["BCV\ttext\tfunc_morph\tform_morph\tstrongs\tlemma\tnormalized"]
    source = ["id\taltId\ttext\tstrongs\tgloss\tgloss2\tlemma\tpos\tmorph"]
    target = [
        "id\tsource_verse\ttext\tskip_space_after\texclude\tid_range_end\tsource_verse_range_end"
    ]
    for reference_, number in [("2:3", "43002003"), ("2:33", "43002033"), ("12:3", "43012003")]:
        own = number == "43002003"
        for word in words(nestle if own else "ἄλλο"):
            greek.append(f"John {reference_}\t{word.text}\tX\tX\t1\t{word.lemma}\t{word.text}\t")
        for i, word in enumerate(words(sblgnt if own else "ἄλλο"), 1):
            source.append(f"n{number}{i:03d}\tx\t{word.text}\tG1\tx\tx\t{word.lemma}\tx\tX")
        for i, token in enumerate((bsb if own else "other").split(), 1):
            text = token.removesuffix("_")
            skip = "y" if token != text else ""
            exclude = "" if any(c.isalnum() for c in text) else "y"
            target.append(f"{number}{i:03d}\t{number}\t{text}\t{skip}\t{exclude}\t\t")
    for name, lines in [("nestle1904.tsv", greek), ("sblgnt.tsv", source), ("bsb.tsv", target)]:
        (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    data = [
        {
            "source": [f"n43002003{n:03d}" for n in sources],
            "target": [f"43002003{n:03d}" for n in targets],
        }
        for sources, targets in records
    ]
    (folder / "bsb-links.json").write_text(json.dumps(data), encoding="utf-8")


def test_links_and_report_read_the_given_root(tmp_path):
    write_sources(
        tmp_path, "ὁ λόγος", "ὁ δὲ λόγος", "But the word_ .", [([2], [1]), ([1], [2]), ([3], [3])]
    )
    assert links(tmp_path, 2, 3) == [Segment("But", []), Segment("the", [1]), Segment("word.", [2])]
    assert unmatched(tmp_path, 2, 3) == ["δὲ"]


def test_an_unmatched_word_without_links_is_not_reported(tmp_path):
    write_sources(tmp_path, "λόγος", "ὁ λόγος", "word", [([2], [1])])
    assert links(tmp_path, 2, 3) == [Segment("word", [1])]
    assert unmatched(tmp_path, 2, 3) == []


def test_records_that_share_an_english_word_add_up_in_greek_order(tmp_path):
    write_sources(
        tmp_path, "οὐ μὴ λόγος", "οὐ μὴ λόγος", "never word", [([2], [1]), ([1], [1]), ([3], [2])]
    )
    assert links(tmp_path, 2, 3) == [Segment("never", [1, 2]), Segment("word", [3])]


def test_an_unmatched_word_is_reported_once_and_in_greek_order(tmp_path):
    write_sources(tmp_path, "λόγος", "ὁ δὲ λόγος", "a b c", [([2], [1]), ([1], [2]), ([2], [3])])
    assert unmatched(tmp_path, 2, 3) == ["ὁ", "δὲ"]


def test_words_left_without_links_are_not_joined(tmp_path):
    write_sources(
        tmp_path, "λόγος", "δὲ λόγος", "on the other hand", [([1], [1, 2, 3]), ([2], [4])]
    )
    assert [s.text for s in links(tmp_path, 2, 3)] == ["on", "the", "other", "hand"]


def test_words_are_joined_by_the_links_the_reader_sees(tmp_path):
    # Different links in SBLGNT, the same one once δὲ is gone.
    write_sources(tmp_path, "λόγος", "δὲ λόγος", "the word", [([1, 2], [1]), ([2], [2])])
    assert links(tmp_path, 2, 3) == [Segment("the word", [1])]


def test_punctuation_between_words_with_the_same_link_keeps_them_apart(tmp_path):
    write_sources(tmp_path, "ἀμήν", "ἀμήν", "Truly_ , truly “_ I say", [([1], [1, 3, 5, 6])])
    assert links(tmp_path, 2, 3) == [
        Segment("Truly,", [1]),
        Segment("truly", [1]),
        Segment("“I say", [1]),
    ]


def test_straight_quotes_are_text(tmp_path):
    write_sources(
        tmp_path, "λόγος λέγει", "λόγος λέγει", '"_ Word_ "_ , says', [([1], [2]), ([2], [5])]
    )
    assert links(tmp_path, 2, 3) == [Segment('"Word",', [1]), Segment("says", [2])]


def test_words_around_a_dash_without_spaces_are_one_segment(tmp_path):
    # A cut at the dash would put a space into the verse. The links of both sides are kept.
    write_sources(
        tmp_path,
        "λόγος ὁ υἱὸς",
        "λόγος ὁ υἱὸς",
        "word_ —_ the Son",
        [([1], [1]), ([2], [3]), ([3], [4])],
    )
    assert links(tmp_path, 2, 3) == [Segment("word—the", [1, 2]), Segment("Son", [3])]


def test_a_dash_between_spaces_keeps_both(tmp_path):
    write_sources(tmp_path, "εἷς δύο", "εἷς δύο", "one – two", [([1], [1]), ([2], [3])])
    assert links(tmp_path, 2, 3) == [Segment("one –", [1]), Segment("two", [2])]


def test_punctuation_after_a_space_stays_with_the_word_before_it(tmp_path):
    # As at the end of 9:35 in the BSB file.
    write_sources(tmp_path, "λόγος", "λόγος", "word ?_ ”", [([1], [1])])
    assert links(tmp_path, 2, 3) == [Segment("word ?”", [1])]


# links: corrections made by hand


def write_corrections_file(root, text):
    path = root / CORRECTIONS
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")


def write_corrections(root, *rows):
    lines = ["chapter\tverse\tlinks", *("\t".join(row) for row in rows)]
    write_corrections_file(root, "\n".join(lines) + "\n")


def write_verse(root):
    """Verse 2:3, "But the word.", whose δὲ Nestle lacks."""
    write_sources(
        root, "ὁ λόγος", "ὁ δὲ λόγος", "But the word_ .", [([2], [1]), ([1], [2]), ([3], [3])]
    )


CONVERTED = [Segment("But", []), Segment("the", [1]), Segment("word.", [2])]


def test_a_corrected_verse_is_returned_exactly_as_written(tmp_path):
    write_verse(tmp_path)
    # Not what the conversion would give: other links, and neighbours that it would join.
    write_corrections(tmp_path, ("2", "3", "But=/the=1,2/word.=1,2"))
    assert links(tmp_path, 2, 3) == [
        Segment("But", []),
        Segment("the", [1, 2]),
        Segment("word.", [1, 2]),
    ]


def test_a_corrected_segment_may_hold_several_words(tmp_path):
    write_verse(tmp_path)
    write_corrections(tmp_path, ("2", "3", "But the word.=2"))
    assert links(tmp_path, 2, 3) == [Segment("But the word.", [2])]


def test_a_correction_settles_the_report(tmp_path):
    write_verse(tmp_path)
    write_corrections(tmp_path, ("2", "3", "But=/the=1/word.=2"))
    assert unmatched(tmp_path, 2, 3) == []


@pytest.mark.parametrize("rows", [[], [("2", "33", "other=1"), ("12", "3", "other=1")]])
def test_a_verse_without_a_correction_is_converted_and_reported(tmp_path, rows):
    write_verse(tmp_path)
    write_corrections(tmp_path, *rows)
    assert links(tmp_path, 2, 3) == CONVERTED
    assert unmatched(tmp_path, 2, 3) == ["δὲ"]


def test_each_verse_gets_its_own_correction(tmp_path):
    write_verse(tmp_path)
    write_corrections(tmp_path, ("12", "3", "other=1"), ("2", "3", "But the=1/word.=2"))
    assert links(tmp_path, 12, 3) == [Segment("other", [1])]
    assert links(tmp_path, 2, 3) == [Segment("But the", [1]), Segment("word.", [2])]


def test_straight_quotes_in_a_correction_are_text(tmp_path):
    write_sources(tmp_path, "λόγος", "λόγος", '"_ Word_ "', [([1], [2])])
    write_corrections(tmp_path, ("2", "3", '"Word"=1'))
    assert links(tmp_path, 2, 3) == [Segment('"Word"', [1])]


@pytest.mark.parametrize(
    "written",
    [
        # Another text than BSB's
        "But=/the=1/words.=2",
        "But=/the=1",
        "But=/the=1/word=2/.=",
        "",
        # Malformed segments
        "But/the=1/word.=2",
        "But=/the=x/word.=2",
        "But=/the=1,/word.=2",
        "But=/the=1,,2/word.=2",
        "But=/the=1, 2/word.=2",
        "But=/the=-1/word.=2",
        "But=/the=1//word.=2",
        "But=/=1/the=1/word.=2",
        # Numbers of no Nestle word; 3 is a number of SBLGNT only
        "But=/the=1/word.=3",
        "But=/the=0/word.=2",
        # Numbers out of order or repeated
        "But=/the=1/word.=2,1",
        "But=/the=1,1/word.=2",
    ],
)
def test_a_wrong_correction_is_refused_by_chapter_and_verse(tmp_path, written):
    write_verse(tmp_path)
    write_corrections(tmp_path, ("2", "3", written))
    with pytest.raises(ValueError, match=r"\b2\D+3\b"):
        links(tmp_path, 2, 3)


def test_a_verse_corrected_twice_is_refused(tmp_path):
    write_verse(tmp_path)
    write_corrections(tmp_path, *[("2", "3", "But=/the=1/word.=2")] * 2)
    with pytest.raises(ValueError, match=r"\b2\D+3\b"):
        links(tmp_path, 2, 3)


def test_a_correction_of_a_verse_the_bsb_lacks_is_refused(tmp_path):
    shutil.copytree(ROOT / SOURCES, tmp_path / SOURCES)
    write_corrections(tmp_path, ("5", "4", "For=2/an angel=1"))
    with pytest.raises(ValueError, match=r"\b5\D+4\b"):
        links(tmp_path, 5, 4)


@pytest.mark.parametrize("written", ["=", "word=", ""])
def test_a_correction_of_no_verse_at_all_is_refused_whichever_verse_is_read(tmp_path, written):
    # Nobody asks for the links of 99:1, so waiting for that would hide a mistyped number.
    write_verse(tmp_path)
    write_corrections(tmp_path, ("99", "1", written))
    with pytest.raises(ValueError, match=r"\b99\D+1\b"):
        links(tmp_path, 2, 3)


def test_an_empty_correction_of_a_verse_the_bsb_lacks_is_refused(tmp_path):
    # Its text is empty in the correction and in BSB alike, so the two do not differ.
    shutil.copytree(ROOT / SOURCES, tmp_path / SOURCES)
    write_corrections(tmp_path, ("5", "4", "="))
    with pytest.raises(ValueError, match=r"\b5\D+4\b"):
        links(tmp_path, 5, 4)


@pytest.mark.parametrize(
    "header",
    [
        # Without a header the first correction would be taken for one and lost.
        "",
        "\n",
        "chapter\tverse\n",
        "verse\tchapter\tlinks\n",
        "chapter\tverse\tlinks\tnote\n",
        "chapter verse links\n",
    ],
)
@pytest.mark.parametrize("rows", ["", "2\t3\tBut=/the=1/word.=2\n"])
def test_a_corrections_file_without_its_header_is_refused_by_name(tmp_path, header, rows):
    write_verse(tmp_path)
    write_corrections_file(tmp_path, header + rows)
    with pytest.raises(ValueError, match=r"corrections\.tsv"):
        links(tmp_path, 2, 3)


@pytest.mark.parametrize("row", [("2", "3"), ("2", "3", "But=/the=1/word.=2", "a note")])
def test_a_correction_with_a_wrong_number_of_columns_is_refused(tmp_path, row):
    write_verse(tmp_path)
    write_corrections(tmp_path, row)
    with pytest.raises(ValueError, match=r"\b2\D+3\b"):
        links(tmp_path, 2, 3)


@pytest.mark.parametrize(
    "row",
    [
        ("2", "three", "But=/the=1/word.=2"),
        ("two", "3", "But=/the=1/word.=2"),
        ("2:3", "But=/the=1/word.=2"),
        ("2",),
        ("", "", ""),
        ("",),
    ],
)
@pytest.mark.parametrize("after", [[], [("12", "3", "other=1")]])
def test_a_row_without_a_readable_verse_is_refused_with_the_file_and_the_row(tmp_path, row, after):
    write_verse(tmp_path)
    write_corrections(tmp_path, row, *after)
    with pytest.raises(ValueError, match=r"corrections\.tsv") as refusal:
        links(tmp_path, 2, 3)
    assert all(cell in str(refusal.value) for cell in row)
