"""Joins the sources and the hand-written files into data/john/NN.json.

Run: python3 tools/john/build.py
"""

import json
import re
import unicodedata
from itertools import zip_longest
from pathlib import Path

import backbone
from align import links, unmatched
from parsing import describe, governed_case

# Hand-written files (links-pl, hints, backbone, meanings, topics) are only ever read. Corrections
# and the teacher's marks are made there, so that rebuilding the JSON cannot lose them.

# Upstream lemmas that would mislead: lemma to (lemma, code or None to keep the code).
CORRECTED = {
    # The only πού in John is 1:39, "where he was staying": a question, not "somewhere".
    "πού": ("ποῦ", "ADV-I"),
    # 11:32 ἔπεσεν αὐτοῦ πρὸς τοὺς πόδας, "at his feet": the pronoun, not the
    # adverb "there". The SBLGNT data agrees in lemma and gloss, though not in its code.
    "αὐτοῦ": ("αὐτός", "P-GSM"),
    # A number telling homonyms apart and an optional letter are not part of the word.
    "δοῦλος (II)": ("δοῦλος", None),
    "ἔξεστι(ν)": ("ἔξεστι", None),
    # John always declines the name; its nominative is Ἰσκαριώτης.
    "Ἰσκαριώθ": ("Ἰσκαριώτης", None),
}
# Words the source mistags in one place only: (chapter, verse, word number) to (word,
# lemma, code). A correction by lemma would also change the places where the same lemma
# is right (πότε in 6:25, εὐθέως in 5:9). The word is named so that a source whose words
# have shifted is refused, not quietly tagged on a neighbour. A verse that is missing as
# a whole has no word to mistag; its row of links is then refused as naming no verse.
CORRECTED_AT = {
    # The object of λέγῃ.
    (2, 5, 7): ("Ὅ", "ὅς", "R-ASN"),
    (2, 5, 8): ("τι", "τὶς", "X-ASN"),
    # The subject of ἦλθεν.
    (6, 23, 3): ("πλοιάρια", "πλοιάριον", "N-NPN"),
    # Μή ποτε: the enclitic, not the question "when?".
    (7, 26, 10): ("ποτε", "ποτέ", "PRT"),
    # It goes with δηναρίων.
    (12, 5, 8): ("τριακοσίων", "τριακόσιοι", "A-GPN"),
    (13, 30, 7): ("εὐθύς·", "εὐθύς", "ADV"),
    (13, 32, 15): ("εὐθὺς", "εὐθύς", "ADV"),
    # A plain negative: it asks nothing by itself.
    (14, 22, 17): ("οὐχὶ", "οὐχί", "PRT-N"),
    # Its article τὸ is accusative.
    (16, 18, 9): ("μικρόν;", "μικρός", "A-ASN"),
    (19, 34, 12): ("εὐθὺς", "εὐθύς", "ADV"),
}
# These stand second in their clause, so one may follow a preposition without ending
# its phrase (μετὰ δὲ ταῦτα).
POSTPOSITIVES = {"δέ", "γάρ", "οὖν"}
CLOSING = tuple(",.·;)(—")
KINDS = {"notice", "watch-out"}
CHECKED = {"0": False, "1": True}
ROLES = {"main", "verb", "relative", "pointer", "link", ""}


class DataError(ValueError):
    """A source or a hand-written file is wrong."""


def _lines(path):
    # Some editors add a byte order mark without showing it: utf-8-sig drops it.
    text = unicodedata.normalize("NFC", path.read_text(encoding="utf-8-sig"))
    return text.removesuffix("\n").split("\n")


def _table(path, header=None):
    lines = _lines(path)
    if header and lines[0] != header:
        raise DataError(f"{path.name}: the first line must be {header!r}")
    return [line.split("\t") for line in lines[1:]]


def _greek_words(folder, chapter):
    """Verse number to its words as (text, lemma, code)."""
    verses = {}
    for row in _table(folder / "sources" / "nestle1904.tsv"):
        in_chapter, verse = row[0].removeprefix("John ").split(":")
        if int(in_chapter) == chapter:
            lemma, code = CORRECTED.get(row[5], (row[5], None))
            verses.setdefault(int(verse), []).append((row[1], lemma, code or row[2]))
    for (in_chapter, verse, n), (word, lemma, code) in CORRECTED_AT.items():
        if in_chapter == chapter and (words := verses.get(verse)):
            if [text for text, _, _ in words[n - 1 : n]] != [word]:
                raise DataError(f"John {chapter}:{verse}: word {n} is not {word}")
            words[n - 1] = (word, lemma, code)
    return verses


def _phrase(words, at):
    """The codes after the preposition at this index, as far as its phrase reaches.

    The phrase ends at punctuation, at a finite verb, and at another preposition or a
    conjunction. Participles and infinitives can stand inside it (διὰ τὸ αὐτὸν γινώσκειν).
    """
    if words[at][0].endswith(CLOSING):
        return
    for text, lemma, code in words[at + 1 :]:
        finite = re.match(r"V-2?[PIFARL][AMPEDON][ISMO]", code)
        ends = finite or code == "PREP" or code.startswith("CONJ")
        if text.startswith(("(", "—")) or (ends and lemma not in POSTPOSITIVES):
            return
        yield code
        if text.endswith(CLOSING):
            return


def _meanings(folder):
    meanings = {}
    for row in _table(folder / "meanings.tsv", "lemma\tmeaning"):
        if len(row) != 2 or row[0] in meanings or row[1] != row[1].strip():
            raise DataError(f"meanings.tsv: wrong columns, spaces or a repeated lemma: {row}")
        meanings[row[0]] = row[1]
    return meanings


def _greek(words, meanings, place):
    greek = []
    for n, (text, lemma, code) in enumerate(words, 1):
        if not meanings.get(lemma):
            raise DataError(f"{place}: no meaning for {lemma}")
        greek.append(
            {
                "n": n,
                "text": text,
                "lemma": lemma,
                "code": code,
                "form": describe(code, lemma, governed_case(_phrase(words, n - 1))),
                "meaning": meanings[lemma],
            }
        )
    return greek


def _numbers(written, words, place):
    """Word numbers such as "4,5": in order, without repeats, each a word of the verse."""
    if not re.fullmatch(r"([0-9]+(,[0-9]+)*)?", written):
        raise DataError(f"{place}: not word numbers: {written!r}")
    numbers = [int(n) for n in written.split(",") if n]
    if numbers != sorted(set(numbers)) or not all(1 <= n <= words for n in numbers):
        raise DataError(f"{place}: wrong word numbers: {written!r}")
    return numbers


def _topics(folder):
    topics = {line for line in _lines(folder / "topics.txt") if line.strip()}
    if spaced := [topic for topic in topics if topic != topic.strip()]:
        raise DataError(f"topics.txt: spaces around {spaced}")
    return topics


def _by_verse(path, header, chapter, verses):
    """The rows of a hand-written file, as verse number to (place, the other cells)."""
    found = {verse: [] for verse in verses}
    for row in _table(path, header):
        place = f"John {chapter}:{row[0]}"
        verse = next((v for v in verses if str(v) == row[0]), None)
        if verse is None or len(row) != len(header.split("\t")):
            raise DataError(f"{place}: no such verse or wrong columns in {path.name}: {row}")
        found[verse].append((place, row[1:]))
    return found


def _separable(texts, place):
    # The reader of the links splits at these, so no text may hold one.
    if any(mark in text for text in texts for mark in "/="):
        raise DataError(f"{place}: a translation holds '/' or '='")


def _polish(rows, source, words, place):
    if len(rows) != 1:
        raise DataError(f"{place}: needs exactly one row of Polish links")
    place, (checked, written) = rows[0]
    _separable([source], place)
    segments = [segment.rsplit("=", 1) for segment in written.split("/")]
    # UBG is CC BY-ND: not a word or mark may differ from the source.
    if any(len(s) != 2 for s in segments) or " ".join(s[0] for s in segments) != source:
        raise DataError(f"{place}: the links do not repeat the UBG text: {written!r}")
    if checked not in CHECKED:
        raise DataError(f"{place}: checked must be 0 or 1, not {checked!r}")
    return {
        "checked": CHECKED[checked],
        "words": [{"text": t, "greek": _numbers(n, words, place)} for t, n in segments],
    }


def _english(root, chapter, verse, place):
    segments = links(root, chapter, verse)
    if segments is None:
        return None
    _separable([s.text for s in segments], place)
    # There is no place to record a teacher's check of the English links yet.
    return {"checked": False, "words": [{"text": s.text, "greek": s.greek} for s in segments]}


def _hint(cells, topics, words, place):
    kind, numbers, topic, checked, text = cells
    wrong_text = not text or text != text.strip()
    if kind not in KINDS or topic not in topics or checked not in CHECKED or wrong_text:
        raise DataError(f"{place}: wrong kind, topic, checked mark or text in a hint: {cells}")
    return {
        "kind": kind,
        "words": _numbers(numbers, words, place),
        "topic": topic,
        "text": text,
        "checked": CHECKED[checked],
    }


def _labels(rows, opened, chapter):
    """The hand-written kinds of link, as (verse, word number) to kinds and note.

    `opened` holds the words that open a dependent clause. Each needs its label.
    """
    labels = {}
    for verse, in_verse in rows.items():
        for place, (word, written, note) in in_verse:
            link = next((link for link in opened if (verse, word) == (link[0], str(link[1]))), None)
            if link is None or link in labels:
                raise DataError(f"{place}: word {word!r} opens no clause or has two labels")
            kinds = written.split("/")
            if len(set(kinds)) != len(kinds) or not backbone.KINDS.issuperset(kinds):
                raise DataError(f"{place}: wrong kinds of link: {written!r}")
            # Where scholars differ, the reader has to be told what the choice is about.
            if note != note.strip() or (len(kinds) > 1 and not note):
                raise DataError(f"{place}: no note for {written!r}, or spaces around it: {note!r}")
            labels[link] = {"kinds": kinds, "note": note}
    if missing := [f"{verse}, word {n}" for verse, n in opened if (verse, n) not in labels]:
        raise DataError(f"John {chapter}:{missing[0]}: no label for the link")
    return labels


def _check_syntax(rows, codes, chapter):
    """Refuses rows that do not fit the text or each other: the sentences would be wrong."""

    def refuse(verse, reason):
        raise DataError(f"John {chapter}:{verse}: syntax.tsv {reason}")

    for row, word in zip_longest(rows, codes):
        if row is None or row[:2] != word:
            refuse((word or row)[0], "has other words than the Greek text")
    parents = {(sentence, clause): parent for *_, sentence, clause, parent, _ in rows}
    linked = [(sentence, parent, n) for *_, sentence, n, parent, role in rows if role == "link"]
    for verse, _, sentence, clause, parent, role in rows:
        if role not in ROLES:
            refuse(verse, f"has an unknown role {role!r}")
        # A clause without a link of its own goes on under one that stands before it.
        if role == "verb" and not any(
            (sentence, parent) == (s, p) and n <= clause for s, p, n in linked
        ):
            refuse(verse, "has a dependent verb without a link")
        seen = {clause}
        while parent is not None:
            if parent in seen or (sentence, parent) not in parents:
                refuse(verse, f"has a clause that hangs on {parent}, itself or no clause")
            seen.add(parent)
            parent = parents[sentence, parent]


def _sentences(folder, chapter, greek):
    path = folder / "backbone" / f"{chapter:02}.tsv"
    # A chapter has all its sentences or none. Without labels it stays as it was.
    if not path.exists():
        return {}
    rows = []
    for row in _table(folder / "sources" / "syntax.tsv"):
        if row[0] == str(chapter):
            *numbers, parent, role = row[1:]
            rows.append((*map(int, numbers), int(parent) if parent else None, role))
    codes = {
        (verse, n): code
        for verse, words in greek.items()
        for n, (_, _, code) in enumerate(words, 1)
    }
    _check_syntax(rows, codes, chapter)
    labels = _by_verse(path, "verse\tword\tkinds\tnote", chapter, greek)
    opened = [(verse, n) for verse, n, *_, role in rows if role == "link"]
    return {
        "sentences": backbone.sentences(chapter, rows, codes, _labels(labels, opened, chapter))
    }


def build(root, chapter):
    """The chapter in the shape of its JSON file."""
    folder = Path(root) / "data" / "john"
    greek = _greek_words(folder, chapter)
    meanings = _meanings(folder)
    ubg = {}
    for row in _table(folder / "sources" / "ubg.tsv"):
        if row[0] == str(chapter):
            if len(row) != 3:
                raise DataError(f"John {row[0]}:{row[1]}: a tab in the UBG text")
            ubg[int(row[1])] = row[2]
    polish = _by_verse(
        folder / "links-pl" / f"{chapter:02}.tsv", "verse\tchecked\tlinks", chapter, greek
    )
    topics = _topics(folder)
    path = folder / "hints" / f"{chapter:02}.tsv"
    header = "verse\tkind\twords\ttopic\tchecked\ttext"
    hints = _by_verse(path, header, chapter, greek) if path.exists() else {}

    verses = []
    for verse, words in greek.items():
        place = f"John {chapter}:{verse}"
        if verse not in ubg:
            raise DataError(f"{place}: the UBG source lacks the verse")
        verses.append(
            {
                "verse": verse,
                "greek": _greek(words, meanings, place),
                "pl": _polish(polish[verse], ubg[verse], len(words), place),
                "en": _english(root, chapter, verse, place),
                "hints": [
                    _hint(cells, topics, len(words), row_place)
                    for row_place, cells in hints.get(verse, [])
                ],
            }
        )
    return {"chapter": chapter, "verses": verses} | _sentences(folder, chapter, greek)


def _report(root, data):
    """Prints the Greek words that a translation leaves out, for a person to look at."""
    for verse in data["verses"]:
        place = f"{data['chapter']}:{verse['verse']}"
        for name, translation in [("UBG", verse["pl"]), ("BSB", verse["en"])]:
            if translation is None:
                continue
            linked = {n for segment in translation["words"] for n in segment["greek"]}
            # Articles often have no counterpart and would drown the rest.
            missing = [
                w["text"] for w in verse["greek"] if w["n"] not in linked and w["lemma"] != "ὁ"
            ]
            if missing:
                print(f"{name} {place}: no counterpart for {' '.join(missing)}")
        if lost := unmatched(root, data["chapter"], verse["verse"]):
            print(f"SBLGNT {place}: linked words that Nestle lacks: {' '.join(lost)}")


def _chapters(folder):
    """The chapters that have links.

    A file under any other name would be passed over without a word, and the work in it
    would look lost, or a chapter would look as if it had no difficulties to hint at.
    """
    rows = _table(folder / "sources" / "nestle1904.tsv")
    known = {f"{int(row[0].removeprefix('John ').split(':')[0]):02}.tsv" for row in rows}
    names = {}
    for kind in ("links-pl", "hints", "backbone"):
        # Hidden files are left by the system and by editors, not written by a person.
        names[kind] = {p.name for p in (folder / kind).glob("*") if not p.name.startswith(".")}
        if unknown := names[kind] - known:
            raise DataError(f"{kind}: not named after a chapter, as 01.tsv: {sorted(unknown)}")
    for kind in ("hints", "backbone"):
        if alone := names[kind] - names["links-pl"]:
            raise DataError(f"{kind}: no links-pl file for {sorted(alone)}")
    return sorted(int(name.removesuffix(".tsv")) for name in names["links-pl"])


def main(root):
    folder = Path(root) / "data" / "john"
    # Every chapter is built before any is written, so a mistake leaves all files as they were.
    chapters = [build(root, chapter) for chapter in _chapters(folder)]
    for data in chapters:
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        path = folder / f"{data['chapter']:02}.json"
        path.write_text(text, encoding="utf-8", newline="\n")
    # Printing can fail on a terminal without Greek, so it comes after all the writing.
    for data in chapters:
        _report(root, data)


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[2])
