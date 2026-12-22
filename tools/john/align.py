"""Converts the published Greek to BSB links from SBLGNT word numbers to Nestle 1904 ones."""

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from itertools import pairwise
from pathlib import Path


@dataclass
class Word:
    text: str
    lemma: str


@dataclass
class Segment:
    text: str
    greek: list[int]


def _letters(text):
    """Without accents, case and punctuation."""
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if c.isalpha()).casefold()
    # SBLGNT assimilates the nu of syn- before sigma (19:32), so the lemmas differ too.
    return re.sub("^συνσ", "συσ", bare)


def _common(a, b):
    """Index pairs of a longest common subsequence, taking the earliest of equal choices.

    difflib.SequenceMatcher would not do: it takes the longest unbroken run first, which
    in a verse that repeats words can be on other occurrences and lose the rest.
    """
    length = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in reversed(range(len(a))):
        for j in reversed(range(len(b))):
            if a[i] == b[j]:
                length[i][j] = length[i + 1][j + 1] + 1
            else:
                length[i][j] = max(length[i + 1][j], length[i][j + 1])
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            yield i, j
            i, j = i + 1, j + 1
        elif length[i + 1][j] >= length[i][j + 1]:
            i += 1
        else:
            j += 1


def match(nestle, sblgnt):
    """SBLGNT word number to Nestle word number, both from 1.

    A word without a clear counterpart is left out, to be reported: a link guessed from the
    position alone would look as trustworthy as the published ones.
    """
    forms = list(_common([_letters(w.text) for w in nestle], [_letters(w.text) for w in sblgnt]))
    pairs = list(forms)
    # Between two words of the same form, the editions differ: there the lemmas decide.
    for (i, j), (end_i, end_j) in pairwise([(-1, -1), *forms, (len(nestle), len(sblgnt))]):
        lemmas = _common(
            [_letters(w.lemma) for w in nestle[i + 1 : end_i]],
            [_letters(w.lemma) for w in sblgnt[j + 1 : end_j]],
        )
        pairs += [(i + 1 + x, j + 1 + y) for x, y in lemmas]
    return {j + 1: i + 1 for i, j in pairs}


def _rows(path):
    _header, *lines = path.read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines]


def _reference(identifier):
    """Chapter and verse of an id such as n43001001001."""
    digits = identifier.removeprefix("n")
    return int(digits[2:5]), int(digits[5:8])


# Parsing the files for each of the 878 verses would take minutes. A run reads them once.
@cache
def _read(root):
    folder = Path(root) / "data" / "john" / "sources"
    nestle, sblgnt, bsb, sources = (defaultdict(list), defaultdict(list), defaultdict(list), {})
    for row in _rows(folder / "nestle1904.tsv"):
        chapter, verse = row[0].removeprefix("John ").split(":")
        nestle[int(chapter), int(verse)].append(Word(row[1], row[5]))
    for row in _rows(folder / "sblgnt.tsv"):
        sblgnt[_reference(row[0])].append((row[0], Word(row[2], row[6])))
    for row in _rows(folder / "bsb.tsv"):
        bsb[_reference(row[0])].append((row[0], row[2], "" if row[3] else " "))
    for record in json.loads((folder / "bsb-links.json").read_text(encoding="utf-8")):
        for target in record["target"]:
            sources.setdefault(target, set()).update(record["source"])

    # Some published links are wrong at the source (17:23 joins "the world" to ἵνα), and no
    # conversion can repair them. A corrected verse replaces the converted one.
    corrections = {}
    path = Path(root) / "data" / "john" / "links-en" / "corrections.tsv"
    for chapter, verse, written in _rows(path) if path.exists() else []:
        key = int(chapter), int(verse)
        text = "".join(token + space for _, token, space in bsb.get(key, [])).strip()
        if key in corrections or not _is_sound(written, text, len(nestle.get(key, []))):
            raise ValueError(f"wrong correction of the links in John {chapter}:{verse}")
        corrections[key] = written
    return nestle, sblgnt, bsb, sources, corrections


def _is_sound(written, text, words):
    """Whether a correction has the verse's text and numbers of its Greek words."""
    segments = [segment.rsplit("=", 1) for segment in written.split("/")]
    return (
        all(len(s) == 2 and re.fullmatch(r"([0-9]+(,[0-9]+)*)?", s[1]) for s in segments)
        and " ".join(s[0] for s in segments) == text
        and all(1 <= n <= words for s in segments for n in _numbers(s[1]))
    )


def _numbers(written):
    return [int(n) for n in written.split(",") if n]


def _pairs(root, chapter, verse):
    nestle, sblgnt, *_ = _read(root)
    key = chapter, verse
    numbers = match(nestle.get(key, []), [word for _, word in sblgnt.get(key, [])])
    return {identifier: numbers.get(n) for n, (identifier, _) in enumerate(sblgnt.get(key, []), 1)}


def links(root, chapter, verse):
    """The verse of BSB in segments with their Greek words, or None if BSB lacks it."""
    _, _, bsb, sources, corrections = _read(root)
    if written := corrections.get((chapter, verse)):
        parts = (segment.rsplit("=", 1) for segment in written.split("/"))
        return [Segment(text, _numbers(numbers)) for text, numbers in parts]
    if (chapter, verse) not in bsb:
        return None
    pairs = _pairs(root, chapter, verse)
    segments, gap = [], ""
    for identifier, text, space in bsb[chapter, verse]:
        if not any(c.isalnum() for c in text):
            gap += text + space
            continue
        greek = sorted({pairs[s] for s in sources.get(identifier, ()) if pairs[s]})
        if segments and " " not in gap:
            # No space between two words ("heaven—the"): a cut would add one to the text.
            segments[-1].text += gap + text
            segments[-1].greek = sorted({*segments[-1].greek, *greek})
        else:
            closing = gap.split(" ", 1)[0] if segments else ""
            opening = gap[len(closing) :].strip()
            if segments:
                segments[-1].text += closing
            last = segments[-1] if segments else None
            if last and greek == last.greek and greek and last.text[-1].isalnum() and not opening:
                last.text += " " + text
            else:
                segments.append(Segment(opening + text, greek))
        gap = space
    segments[-1].text += gap.rstrip()
    return segments


def unmatched(root, chapter, verse):
    """The linked SBLGNT words that have no Nestle counterpart, so their links are lost."""
    _, sblgnt, _, sources, corrections = _read(root)
    if (chapter, verse) in corrections:
        return []
    linked = set().union(*sources.values())
    pairs = _pairs(root, chapter, verse)
    return [
        word.text
        for identifier, word in sblgnt.get((chapter, verse), [])
        if identifier in linked and not pairs[identifier]
    ]
