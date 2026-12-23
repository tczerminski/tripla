"""Writes the chapters of data/john into index.html.

Run: python3 tools/build_data.py
"""

import json
from pathlib import Path

# Each block of data is one JSON value right after these words: the verses, then the sentences.
# Whatever stands around them is written by hand and kept as it is.
VERSES, SENTENCES = "const J=", "const Z="
# In the sentences a name is its place in these lists; the page has the same lists.
KINDS = ["purpose", "result", "reason", "content", "condition", "time", "comparison"]
WHY = ["relative", "participle", "infinitive", "pointer"]


def whole(text, marks):
    """The text, refused if it holds a mark at which the page would split it."""
    if any(mark in text for mark in marks):
        raise ValueError(f"a separator of the page ({marks}) in the text '{text}'")
    return text


def notation(translation):
    """A translation as the page reads it, words=numbers/..., or None for a missing verse."""
    if translation is None:
        return None
    return "/".join(
        f"{whole(s['text'], '/=')}={','.join(map(str, s['greek']))}" for s in translation["words"]
    )


def compact(data):
    """The data as one line of JSON that a script can hold."""
    # Every "<" and not only "</": after "<!--<script" the browser also misses the end of
    # the script. JSON reads the escape back as the same character.
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def row(verse):
    """What the page needs of a verse, as one line of JSON."""
    data = {
        "gr": [
            [w["text"], "|".join(whole(w[k], "|") for k in ("lemma", "form", "meaning"))]
            for w in verse["greek"]
        ],
        "pl": notation(verse["pl"]),
        "en": notation(verse["en"]),
        "h": [[h["kind"], h["words"], h["text"]] for h in verse["hints"]],
    }
    return compact(data)


def number(word):
    """A word [verse, number in it] as one number."""
    verse, n = word
    if n > 99:
        # It would be read as a word of the next verse.
        raise ValueError(f"word {n} of verse {verse}: only 99 words of a verse can be packed")
    return verse * 100 + n


def runs(words):
    """The first and the last word of each unbroken run, one after another."""
    ends = []
    for n in map(number, words):
        if ends and ends[-1] == n - 1:
            ends[-1] = n
        else:
            ends += [n, n]
    return ends


def clause(c):
    """[depth, runs], and under a linking word also the word, its kinds and a note if there is one."""
    short = [c["depth"], runs(c["words"])]
    if "link" in c:
        short += [number(c["link"]), "".join(str(KINDS.index(kind)) for kind in c["kinds"])]
        short += [c["note"]] if c["note"] else []
    return short


def sentence(s):
    """[first word, main verbs, clauses, other verbs]. With the chapter the first word is the id."""
    return [
        number(map(int, s["id"].split(":")[1:])),
        [number(word) for word in s["main"]],
        [clause(c) for c in s["clauses"]],
        # A reason is below 100 and the number of a linking word above it, so one place holds both.
        [
            [number(v["word"]), number(v["link"]) if v["why"] == "link" else WHY.index(v["why"])]
            for v in s["verbs"]
        ],
    ]


def chapter(path):
    """The verses of one file, each as a line of JSON, and its sentences."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = [row(verse) for verse in data["verses"]]
        if not rows:
            raise ValueError("no verses")
        # A chapter without labels has none (ADR 0010).
        sentences = [sentence(s) for s in data.get("sentences", [])]
    except (ValueError, KeyError, TypeError) as error:
        # The error alone would not say which of the 21 files to mend.
        raise ValueError(f"{path.name} cannot be put into the page: {error!r}") from error
    return rows, sentences


def cut(page, start):
    """The page up to the end of these words, and after the JSON value that follows them."""
    before, _, rest = page.partition(start)
    try:
        # The old data is read to find its end: a text in it may contain any end mark.
        _, end = json.JSONDecoder().raw_decode(rest)
    except ValueError as error:
        raise ValueError(f"index.html: no whole JSON value after '{start}'") from error
    return before + start, rest[end:]


def main(root):
    chapters = [chapter(root / "data" / "john" / f"{n:02}.json") for n in range(1, 22)]
    page = root / "index.html"
    # Bytes, because text mode could change the line ends of the hand-written part.
    before, rest = cut(page.read_bytes().decode("utf-8"), VERSES)
    # Looked for only after the verses, whose texts may hold the same words.
    between, after = cut(rest, SENTENCES)
    # One verse on a line, so that a diff shows which verses a correction changed.
    verses = ",\n".join("[\n" + ",\n".join(rows) + "\n]" for rows, _ in chapters)
    sentences = compact([sentences for _, sentences in chapters])
    page.write_bytes(
        (before + "[\n" + verses + "\n]" + between + sentences + after).encode("utf-8")
    )


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[1])
