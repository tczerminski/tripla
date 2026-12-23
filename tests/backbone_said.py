"""The translation of a sentence on the last screen of "Find the backbone": what it must hold,
worked out from the chapter's JSON, and how what the player saw is compared with it.

How a verse is painted is a text as long as the verse, with a letter below each of its letters:
"r" red, "." plain, "d" dimmed, and a space below a space.
"""

import re
from dataclasses import dataclass

from reader import RED

NAMES = {"pl": "UBG", "en": "BSB"}


@dataclass
class Said:
    lang: str
    # (number of the verse, its text, how it is painted)
    verses: list


def painted(parts):
    """A verse from its parts, each a text and the letter of its paint."""
    text = " ".join(text for text, _ in parts)
    paint = " ".join(re.sub(r"\S", letter, text) for text, letter in parts)
    return text, paint


def by_hand(lang, *verses):
    """A translation written out: "18 plain *red* [dimmed]"."""
    found = []
    for verse in verses:
        number, text = verse.split(" ", 1)
        parts = []
        for part in re.findall(r"\*[^*]+\*|\[[^]]+\]|[^*[\]]+", text):
            letter = {"*": "r", "[": "d"}.get(part[0], ".")
            parts.append((part.strip("*[] "), letter))
        found.append((int(number), *painted([p for p in parts if p[0]])))
    return Said(lang, found)


def _verse(translation, words, main):
    """The parts of a verse, for the numbers of the sentence's words and main verbs in it."""
    parts = translation["words"]
    linked = [i for i, part in enumerate(parts) if part["greek"]]
    found = []
    for i, part in enumerate(parts):
        # The part that decides: itself, or the nearest one before it with a counterpart, or,
        # where there is none, the first one after it.
        nearest = [k for k in linked if k <= i][-1:] or linked[:1]
        if main & set(part["greek"]):
            letter = "r"
        elif not nearest or words & set(parts[nearest[0]]["greek"]):
            letter = "."
        else:
            letter = "d"
        found.append((part["text"], letter))
    return painted(found)


def translations(data, lang):
    """The translation of every sentence of a chapter's JSON, by the id of the sentence."""
    verses, made = {v["verse"]: v[lang] for v in data["verses"]}, {}
    for s in data["sentences"]:
        words = {}
        for verse, n in (w for c in s["clauses"] for w in c["words"]):
            words.setdefault(verse, set()).add(n)
        made[s["id"]] = Said(
            lang,
            [
                (v, *_verse(verses[v], words[v], {n for verse, n in s["main"] if verse == v}))
                for v in sorted(words)
                if verses[v]
            ],
        )
    return made


def _letter(piece, plain):
    if piece["dim"]:
        # Dimmed is a colour of its own, not only a name.
        return "d" if piece["color"] not in (RED, plain) else "?"
    return {RED: "r", plain: "."}.get(piece["color"], "?")


def expect_said(seen, said):
    """Whether the player saw this translation, letter for letter, with the short name of the
    translation once beside it. seen: what "translation" in backbone_player.py returns."""
    if not said.verses:
        assert (seen["pieces"], seen["boxes"]) == ([], 0), "there is an empty block"
        return
    letters = [
        (char, _letter(piece, seen["plain"]), piece["lang"])
        for piece in seen["pieces"]
        for char in piece["text"]
    ]
    # Only the white space of the markup may be written in another way.
    flat = []
    for char, letter, lang in letters:
        if char not in " \n\t\r":
            flat.append((char, letter, lang))
        elif flat and flat[-1][0] != " ":
            flat.append((" ", " ", lang))
    text = "".join(char for char, _, _ in flat).strip()
    name = NAMES[said.lang]
    bare = text.removeprefix(name).removesuffix(name).strip()
    assert text.count(name) == 1 and name not in bare, f"{name} does not stand beside: {text}"
    # A number may stand close to its verse or apart from it.
    pattern = r" ?".join(rf"{n} ?({re.escape(verse)})" for n, verse, _ in said.verses)
    found = re.fullmatch(pattern, bare)
    assert found, f"{bare!r} is not {[verse[:2] for verse in said.verses]}"
    start = text.index(bare)
    for i, (_, verse, paint) in enumerate(said.verses, 1):
        a, b = (start + place for place in found.span(i))
        shown = "".join(letter for _, letter, _ in flat[a:b])
        assert shown == paint, f"\n{verse}\n{shown}\n{paint}"
        assert {lang for _, _, lang in flat[a:b]} == {said.lang}


def given_away(text, said):
    """What a view tells of this translation: its name, and three words of it in a row."""
    found = [name for name in NAMES.values() if name in text]
    for _, verse, _ in said.verses:
        words = verse.split()
        rows = [" ".join(words[i : i + 3]) for i in range(max(1, len(words) - 2))]
        found += [row for row in rows if row in text]
    return found
