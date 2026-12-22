"""Writes the chapters of data/john into index.html.

Run: python3 tools/build_data.py
"""

import json
from pathlib import Path

# The data is one JSON value right after these words. Whatever stands around it is
# written by hand and kept as it is.
START = "const J="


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
    # Every "<" and not only "</": after "<!--<script" the browser also misses the end of
    # the script. JSON reads the escape back as the same character.
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def chapter(path):
    """The verses of one file, each as a line of JSON."""
    try:
        rows = [row(verse) for verse in json.loads(path.read_text(encoding="utf-8"))["verses"]]
        if not rows:
            raise ValueError("no verses")
    except (ValueError, KeyError, TypeError) as error:
        # The error alone would not say which of the 21 files to mend.
        raise ValueError(f"{path.name} cannot be put into the page: {error!r}") from error
    return rows


def main(root):
    chapters = [chapter(root / "data" / "john" / f"{n:02}.json") for n in range(1, 22)]
    page = root / "index.html"
    # Bytes, because text mode could change the line ends of the hand-written part.
    before, _, rest = page.read_bytes().decode("utf-8").partition(START)
    try:
        # The old data is read to find its end: a text in it may contain any end mark.
        _, end = json.JSONDecoder().raw_decode(rest)
    except ValueError as error:
        raise ValueError(f"index.html: no whole JSON value after '{START}'") from error
    # One verse on a line, so that a diff shows which verses a correction changed.
    data = ",\n".join("[\n" + ",\n".join(rows) + "\n]" for rows in chapters)
    page.write_bytes((before + START + "[\n" + data + "\n]" + rest[end:]).encode("utf-8"))


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[1])
