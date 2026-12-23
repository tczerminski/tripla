"""tools/build_data.py: the chapters of data/john, written into index.html."""

import json
import re
import shutil
import subprocess
import sys

import pytest

from pages import JOHN, PAGE, ROOT, build_page, gospel, split_page, written


@pytest.fixture
def root(tmp_path):
    """A copy of the page with the chapters and nothing else, so nothing else can be read."""
    (tmp_path / JOHN).mkdir(parents=True)
    for n in range(1, 22):
        shutil.copy(ROOT / JOHN / f"{n:02}.json", tmp_path / JOHN)
    shutil.copy(PAGE, tmp_path)
    return tmp_path


def test_the_committed_page_is_what_the_builder_writes(root):
    # An edit of its data by hand, or a correction without a rebuild, would make them differ.
    before = PAGE.read_bytes(), PAGE.stat().st_mtime_ns
    build_page(root)
    assert (root / "index.html").read_bytes() == before[0]
    assert (PAGE.read_bytes(), PAGE.stat().st_mtime_ns) == before


def test_the_command_builds_the_page_beside_it(root):
    shutil.copytree(
        ROOT / "tools", root / "tools", ignore=shutil.ignore_patterns("__pycache__")
    )
    path = root / JOHN / "03.json"
    path.write_text(path.read_text(encoding="utf-8").replace("Nikodem", "Nikodemus"), "utf-8")
    # From another folder, so the page is found by the script and not by the shell.
    subprocess.run(
        [sys.executable, str(root / "tools" / "build_data.py")],
        cwd=root / "data",
        check=True,
        capture_output=True,
        timeout=60,
    )
    _, chapters, _ = split_page(root / "index.html")
    assert "Nikodemus" in chapters[2][0]["pl"]


def test_the_page_holds_every_chapter_as_its_file_does():
    _, chapters, _ = split_page()
    assert len(chapters) == 21
    for (number, verses), shown in zip(gospel().items(), chapters, strict=True):
        assert len(shown) == len(verses), number
        for verse, page in zip(verses, shown, strict=True):
            place = f"{number}:{verse['verse']}"
            greek = [
                [w["text"], "|".join((w["lemma"], w["form"], w["meaning"]))]
                for w in verse["greek"]
            ]
            assert page["gr"] == greek, place
            assert (page["pl"], page["en"]) == (written(verse["pl"]), written(verse["en"])), place
            hints = [[h["kind"], h["words"], h["text"]] for h in verse["hints"]]
            assert page["h"] == hints, place


def test_a_second_build_changes_nothing(root):
    page = root / "index.html"
    build_page(root)
    once = page.read_bytes()
    build_page(root)
    assert page.read_bytes() == once


def test_a_change_of_a_chapter_changes_only_the_data(root):
    page, path = root / "index.html", root / JOHN / "02.json"
    build_page(root)
    built, original = page.read_bytes(), path.read_text(encoding="utf-8")
    data = json.loads(original)
    # Backslashes and quotes, because a careless replacement would read them as its own.
    data["verses"][0]["hints"][0]["text"] = r'A "new" hint \1 \g<0> \n \u0041'
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(root)
    before, chapters, after = split_page(page)
    assert chapters[1][0]["h"][0][2] == r'A "new" hint \1 \g<0> \n \u0041'
    old_before, old_chapters, old_after = split_page(PAGE)
    assert (before, after) == (old_before, old_after)
    chapters[1][0]["h"][0][2] = old_chapters[1][0]["h"][0][2]
    assert chapters == old_chapters
    path.write_text(original, encoding="utf-8")
    build_page(root)
    assert page.read_bytes() == built


def assert_refused(root, shown):
    page = root / "index.html"
    before = page.read_bytes()
    # The message is one that the script or the system words, not a slip such as a KeyError.
    with pytest.raises((ValueError, OSError), match=shown):
        build_page(root)
    assert page.read_bytes() == before


@pytest.mark.parametrize("chapter", [1, 7, 21])
def test_a_missing_chapter_is_refused_by_name(root, chapter):
    (root / JOHN / f"{chapter:02}.json").unlink()
    assert_refused(root, rf"{chapter:02}\.json")


def test_a_page_without_a_place_for_the_data_is_refused(root):
    page = "<!DOCTYPE html>\n<title>Tripla</title>\n<script>\nlet C=0,T;\n</script>\n"
    (root / "index.html").write_text(page, encoding="utf-8")
    assert_refused(root, "index.html")


def test_a_page_whose_data_has_no_end_is_refused(root):
    # As a half-saved file would be. Whatever follows the data would be lost without a word.
    before, _, _ = split_page()
    (root / "index.html").write_bytes((before + '[[{"gr":[["Ἐν"').encode())
    assert_refused(root, "index.html")


@pytest.mark.parametrize(
    "text",
    ["", "{}", '{"chapter": 7}', '{"chapter": 7, "verses": []}', "[]", "null", "half"],
)
def test_a_damaged_chapter_is_refused_by_name(root, text):
    path = root / JOHN / "07.json"
    if text == "half":
        whole = path.read_text(encoding="utf-8")
        text = whole[: len(whole) // 2]
    path.write_text(text, encoding="utf-8")
    assert_refused(root, r"07\.json")


SEPARATORS = [("pl", "text", "/"), ("pl", "text", "="), ("en", "text", "/"), ("en", "text", "=")]
SEPARATORS += [("greek", name, "|") for name in ("lemma", "form", "meaning")]


@pytest.mark.parametrize(("key", "name", "mark"), SEPARATORS)
def test_a_text_that_holds_a_separator_of_the_page_is_refused(root, key, name, mark):
    # The page splits its data at these marks and would show a wrong word or a wrong link.
    path = root / JOHN / "07.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    verse = data["verses"][2]
    words = verse[key] if key == "greek" else verse[key]["words"]
    words[1][name] += mark
    path.write_text(json.dumps(data), encoding="utf-8")
    assert_refused(root, r"07\.json|\b7:3\b")


def test_a_text_that_looks_like_the_end_of_the_data_does_not_mislead_the_next_build(root):
    page, path = root / "index.html", root / JOHN / "02.json"
    original = path.read_text(encoding="utf-8")
    data = json.loads(original)
    data["verses"][0]["hints"][0]["text"] = "]}\n]\n];\nlet C, const J=[ ]]; \"]}]];"
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(root)
    assert page.read_bytes() != PAGE.read_bytes()
    path.write_text(original, encoding="utf-8")
    build_page(root)
    assert page.read_bytes() == PAGE.read_bytes()


def test_the_line_ends_of_the_hand_written_part_are_kept(root):
    page = root / "index.html"
    head, body = page.read_bytes().split(b"\n", 1)
    page.write_bytes(head + b"\r\n" + body)
    build_page(root)
    assert page.read_bytes() == head + b"\r\n" + body


# The sentences, on one line after the verses


WHY = ["relative", "participle", "infinitive", "pointer"]
KINDS = ["purpose", "result", "reason", "content", "condition", "time", "comparison"]


def sentences_in(page=PAGE):
    """The line of the sentences as it stands in the page, and what it holds."""
    _, _, after = split_page(page)
    end, line = after.split("\n")[:2]
    # Nothing but the end of the verses stands between the two.
    assert end == ";"
    assert line.startswith("const Z=[") and line.endswith(";"), line[:80]
    assert len(re.findall("^const Z", after, re.MULTILINE)) == 1
    text = line.removeprefix("const Z=").removesuffix(";")
    return text, json.loads(text)


def unpacked(chapter, sentence):
    """A sentence of the page in the form of the JSON files."""

    def place(number):
        return [number // 100, number % 100]

    def clause(depth, runs, link=None, kinds="", note=""):
        words = [
            place(n) for a, b in zip(runs[::2], runs[1::2], strict=True) for n in range(a, b + 1)
        ]
        if link is None:
            return {"words": words, "depth": depth}
        kinds = [KINDS[int(k)] for k in kinds]
        return {"words": words, "depth": depth, "link": place(link), "kinds": kinds, "note": note}

    def verb(word, why):
        if why < len(WHY):
            return {"word": place(word), "why": WHY[why]}
        return {"word": place(word), "why": "link", "link": place(why)}

    first, main, clauses, verbs = sentence
    return {
        "id": "{}:{}:{}".format(chapter, *place(first)),
        "main": [place(n) for n in main],
        "clauses": [clause(*c) for c in clauses],
        "verbs": [verb(*v) for v in verbs],
    }


def in_the_file(n):
    """The sentences of a chapter's file, without the mark of a teacher's review: like that of
    the hints, it is not shown."""
    data = json.loads((ROOT / JOHN / f"{n:02}.json").read_text(encoding="utf-8"))
    for clause in (c for s in data["sentences"] for c in s["clauses"]):
        clause.pop("checked", None)
    return data["sentences"]


def test_the_page_holds_every_sentence_as_its_file_does():
    _, chapters = sentences_in()
    assert len(chapters) == 21
    for n, sentences in enumerate(chapters, 1):
        assert [unpacked(n, s) for s in sentences] == in_the_file(n), n


def test_two_famous_sentences_are_packed_like_this():
    _, chapters = sentences_in()
    packed = {s[0]: s for s in chapters[2]}
    assert packed[1601] == [
        1601,
        [1603],
        [
            [0, [1601, 1607]],
            [1, [1608, 1613], 1608, "1"],
            [2, [1614, 1621], 1614, "0"],
            [2, [1622, 1625]],
        ],
        [[1613, 1608], [1617, 1], [1621, 1614], [1623, 1614]],
    ]
    note = "Does ὅτι tell what αὕτη stands for, or does it give a reason?"
    assert packed[1901][2][1] == [1, [1906, 1912], 1906, "32", note]


def test_the_sentences_are_as_short_as_json_allows():
    text, chapters = sentences_in()
    short = json.dumps(chapters, ensure_ascii=False, separators=(",", ":"))
    assert text == short.replace("<", "\\u003c")
    # Neighbours are one run, an empty note is left out.
    for clause in (c for sentences in chapters for s in sentences for c in s[2]):
        runs = clause[1]
        assert all(b + 1 < a for b, a in zip(runs[1::2], runs[2::2], strict=False)), clause
        assert clause[-1] != ""


def change(root, chapter, edit):
    path = root / JOHN / f"{chapter:02}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    edit(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def first_link(data):
    return next(c for s in data["sentences"] for c in s["clauses"] if "link" in c)


def test_a_chapter_without_sentences_gives_an_empty_list_and_the_verses_stay(root):
    page = root / "index.html"
    verses = page.read_text(encoding="utf-8").split("const Z")[0]
    change(root, 3, lambda data: data.pop("sentences"))
    build_page(root)
    # To the byte: the verses know nothing of the sentences.
    assert page.read_text(encoding="utf-8").split("const Z")[0] == verses
    _, sentences = sentences_in(page)
    _, old = sentences_in()
    assert sentences == [*old[:2], [], *old[3:]]


@pytest.mark.parametrize("why", WHY)
def test_every_reason_of_a_verb_reaches_the_page(root, why):
    verb = {"word": [1, 1], "why": why}
    change(root, 3, lambda data: data["sentences"][0]["verbs"].append(verb))
    build_page(root)
    _, chapters = sentences_in(root / "index.html")
    assert unpacked(3, chapters[2][0])["verbs"][-1] == verb


def test_a_note_that_looks_like_code_stays_a_note(root):
    page = root / "index.html"
    note = 'A "note" \\1 \\g<0> ];\nconst Z=[];\n</script><!--<script>'
    change(root, 3, lambda data: first_link(data).update(note=note))
    build_page(root)
    text, chapters = sentences_in(page)
    assert "<" not in text
    notes = [c[4] for s in chapters[2] for c in s[2] if len(c) > 4]
    assert note in notes
    # Nor does it mislead the next build.
    shutil.copy(ROOT / JOHN / "03.json", root / JOHN)
    build_page(root)
    assert page.read_bytes() == PAGE.read_bytes()


@pytest.mark.parametrize(
    "edit",
    [
        lambda data: data.update(sentences=5),
        lambda data: data["sentences"][0].pop("main"),
        lambda data: first_link(data).update(kinds=["cause"]),
        lambda data: data["sentences"][0]["verbs"].append({"word": [1, 1], "why": "noun"}),
    ],
    ids=["no list", "no main verb given", "an unknown kind", "an unknown reason"],
)
def test_damaged_sentences_are_refused_by_name(root, edit):
    change(root, 7, edit)
    assert_refused(root, r"07\.json")


def lengthen(data, count):
    """Makes the first verse as long as that, its new words a sentence of their own."""
    greek = data["verses"][0]["greek"]
    new = range(len(greek) + 1, count + 1)
    greek += [greek[0] | {"n": n} for n in new]
    clause = {"words": [[1, n] for n in new], "depth": 0}
    sentence = {"id": f"{data['chapter']}:1:{new[0]}", "main": [[1, count]], "clauses": [clause]}
    data["sentences"].append(sentence | {"verbs": []})
    return data["sentences"][-1]


def test_a_verse_of_99_words_reaches_the_page_whole(root):
    kept = []
    change(root, 7, lambda data: kept.append(lengthen(data, 99)))
    build_page(root)
    _, chapters = sentences_in(root / "index.html")
    assert unpacked(7, chapters[6][-1]) == kept[0]


@pytest.mark.parametrize("count", [100, 101, 250])
def test_a_verse_of_100_words_or_more_is_refused_by_name(root, count):
    # Verse and word are packed as one number: word 100 of verse 1 would be word 0 of verse 2.
    change(root, 7, lambda data: lengthen(data, count))
    assert_refused(root, r"07\.json")
