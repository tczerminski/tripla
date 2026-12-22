"""Writes the chapters of data/john into index.html.

Run: python3 tools/build_data.py
"""

import json
from pathlib import Path

# The data is one JSON value right after these words. Whatever stands around it is
# written by hand and kept as it is.
START = "const J="


def notation(translation):
    """A translation as the page reads it, words=numbers/..., or None for a missing verse."""
    if translation is None:
        return None
    return "/".join(
        f"{s['text']}={','.join(map(str, s['greek']))}" for s in translation["words"]
    )


def row(verse):
    """What the page needs of a verse, as one line of JSON."""
    data = {
        "gr": [
            [w["text"], "|".join((w["lemma"], w["form"], w["meaning"]))] for w in verse["greek"]
        ],
        "pl": notation(verse["pl"]),
        "en": notation(verse["en"]),
        "h": [[h["kind"], h["words"], h["text"]] for h in verse["hints"]],
    }
    # Every "<" and not only "</": after "<!--<script" the browser also misses the end of
    # the script. JSON reads the escape back as the same character.
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def main(root):
    chapters = []
    for n in range(1, 22):
        text = (root / "data" / "john" / f"{n:02}.json").read_text(encoding="utf-8")
        chapters.append(json.loads(text)["verses"])
    page = root / "index.html"
    # Bytes, because text mode could change the line ends of the hand-written part.
    before, _, rest = page.read_bytes().decode("utf-8").partition(START)
    try:
        # The old data is read to find its end: a text in it may contain any end mark.
        _, end = json.JSONDecoder().raw_decode(rest)
    except ValueError as error:
        raise ValueError(f"index.html: no whole JSON value after '{START}'") from error
    # One verse on a line, so that a diff shows which verses a correction changed.
    data = ",\n".join("[\n" + ",\n".join(map(row, verses)) + "\n]" for verses in chapters)
    page.write_bytes((before + START + "[\n" + data + "\n]" + rest[end:]).encode("utf-8"))


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[1])
