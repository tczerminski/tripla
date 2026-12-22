"""tools/build_data.py: the chapters of data/john, written into index.html."""

import json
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
