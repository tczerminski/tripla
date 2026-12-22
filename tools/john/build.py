"""Joins the sources and the hand-written files into data/john/NN.json.

Run: python3 tools/john/build.py
"""

import json
import re
import unicodedata
from pathlib import Path

from align import links, unmatched
from parsing import describe, governed_case

# Hand-written files (links-pl, hints, meanings, topics) are only ever read. Corrections
# and the teacher's marks are made there, so that rebuilding the JSON cannot lose them.

# Upstream lemmas that would mislead: lemma to (lemma, code or None to keep the code).
CORRECTED = {
    # The only πού in John is 1:39, "where he was staying": a question, not "somewhere".
    "πού": ("ποῦ", "ADV-I"),
    # A number telling homonyms apart and an optional letter are not part of the word.
    "δοῦλος (II)": ("δοῦλος", None),
    "ἔξεστι(ν)": ("ἔξεστι", None),
}
# These stand second in their clause, so one may follow a preposition without ending
# its phrase (μετὰ δὲ ταῦτα).
POSTPOSITIVES = {"δέ", "γάρ", "οὖν"}
CLOSING = tuple(",.·;)(")
KINDS = {"notice", "watch-out"}
CHECKED = {"0": False, "1": True}


class DataError(ValueError):
    """A source or a hand-written file is wrong."""


def _lines(path):
    text = unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))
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
        if len(row) != 2 or row[0] in meanings:
            raise DataError(f"meanings.tsv: wrong columns or a repeated lemma: {row}")
        meanings[row[0]] = row[1]
    return meanings


def _greek(words, meanings, place):
    greek = []
    for n, (text, lemma, code) in enumerate(words, 1):
        if not meanings.get(lemma, "").strip():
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


def _by_verse(path, header, chapter, verses):
    """The rows of a hand-written file, as verse number to (place, the other cells)."""
    found = {verse: [] for verse in verses}
    for row in _table(path, header):
        place = f"John {chapter}:{row[0]}"
        verse = next((v for v in verses if str(v) == row[0]), None)
        if verse is None or len(row) != len(header.split("\t")):
            raise DataError(f"{place}: no such verse or wrong columns in {path.name}")
        found[verse].append((place, row[1:]))
    return found


def _separable(texts, place):
    # The reader of the links splits at these, so no text may hold one.
    if any(mark in text for text in texts for mark in "/=\t"):
        raise DataError(f"{place}: a translation holds '/', '=' or a tab")


def _polish(rows, source, words, place):
    if len(rows) != 1:
        raise DataError(f"{place}: needs exactly one row of Polish links")
    place, (checked, written) = rows[0]
    _separable([source], place)
    segments = [segment.rsplit("=", 1) for segment in written.split("/")]
    # UBG is CC BY-ND: not a word or mark may differ from the source.
    if any(len(s) != 2 for s in segments) or " ".join(s[0] for s in segments) != source:
        raise DataError(f"{place}: the links do not repeat the UBG text")
    if checked not in CHECKED:
        raise DataError(f"{place}: checked must be 0 or 1")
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
    if kind not in KINDS or topic not in topics or checked not in CHECKED or not text.strip():
        raise DataError(f"{place}: wrong kind, topic, checked mark or empty text in a hint")
    return {
        "kind": kind,
        "words": _numbers(numbers, words, place),
        "topic": topic,
        "text": text,
        "checked": CHECKED[checked],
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
    topics = {line for line in _lines(folder / "topics.txt") if line.strip()}
    path = folder / "hints" / f"{chapter:02}.tsv"
    header = "verse\tkind\twords\ttopic\tchecked\ttext"
    hints = _by_verse(path, header, chapter, greek) if path.exists() else {}

    verses = []
    for verse, words in greek.items():
        place = f"John {chapter}:{verse}"
        verses.append(
            {
                "verse": verse,
                "greek": _greek(words, meanings, place),
                "pl": _polish(polish[verse], ubg.get(verse, ""), len(words), place),
                "en": _english(root, chapter, verse, place),
                "hints": [
                    _hint(cells, topics, len(words), row_place)
                    for row_place, cells in hints.get(verse, [])
                ],
            }
        )
    return {"chapter": chapter, "verses": verses}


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


def main(root):
    folder = Path(root) / "data" / "john"
    # Every chapter is built before any is written, so a mistake leaves all files as they were.
    chapters = [build(root, int(p.stem)) for p in sorted((folder / "links-pl").glob("*.tsv"))]
    for data in chapters:
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        path = folder / f"{data['chapter']:02}.json"
        path.write_text(text, encoding="utf-8", newline="\n")
        _report(root, data)


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[2])
