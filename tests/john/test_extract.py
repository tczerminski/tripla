import io
import json
import re
import unicodedata
import urllib.request
import urllib.response
from email.message import Message
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import pytest

from extract import main

ROOT = Path(__file__).resolve().parents[2]
SOURCES = Path("data") / "john" / "sources"
NAMES = ["nestle1904.tsv", "sblgnt.tsv", "bsb.tsv", "bsb-links.json", "ubg.tsv", "syntax.tsv"]

NESTLE_HEADER = "BCV\ttext\tfunc_morph\tform_morph\tstrongs\tlemma\tnormalized"
SBLGNT_HEADER = "id\taltId\ttext\tstrongs\tgloss\tgloss2\tlemma\tpos\tmorph"
BSB_HEADER = (
    "id\tsource_verse\ttext\tskip_space_after\texclude\tid_range_end\tsource_verse_range_end"
)
# Oxia (U+1F79), as upstream writes it; NFC turns it into omicron with tonos.
OXIA = "\u1f79"

# Small files in the exact upstream formats: byte order mark, CRLF and a trailing tab in
# Nestle, CRLF in SBLGNT, quoted commas in the Polish CSV. The rows of other books are the
# ones a loose match on "John" or "43" would let through.
UPSTREAM = {
    "Nestle1904.csv": "\ufeff"
    + "\r\n".join(
        [
            NESTLE_HEADER,
            "Luke 24:53\tΘεόν.\tN-ASM\tN-ASM\t2316\tθεός\tΘεόν\t",
            "John 1:1\tἘν\tPREP\tPREP\t1722\tἐν\tἘν\t",
            f"John 21:25\tΛ{OXIA}γος,\tN-NSM\tN-NSM\t3056\tλ{OXIA}γος\tΛ{OXIA}γος\t",
            "Acts 1:1\tΤὸν\tT-ASM\tT-ASM\t3588\tὁ\tΤὸν\t",
            "1John 1:1\tὋ\tR-NSN\tR-NSN\t3739\tὅς\tὋ\t",
            "3John 1:1\tὉ\tT-NSM\tT-NSM\t3588\tὁ\tὉ\t",
            "",
        ]
    ),
    "SBLGNT.tsv": "\r\n".join(
        [
            SBLGNT_HEADER,
            "n40001043001\tΒίβλος-1\tΒίβλος\tG0976\t[The] book\tbook\tβίβλος\tnoun\tN-NSF",
            "n43001001001\tἘν-1\tἘν\tG1722\tIn [the]\tin\tἐν\tprep\tPREP",
            f"n43021025001\tΛ{OXIA}γος-1\tΛ{OXIA}γος\tG3056\tWord\tword\tλ{OXIA}γος\tnoun\tN-NSM",
            "n62001001001\tὋ-1\tὋ\tG3739\tThat which\twho\tὅς\tpron\tR-NSN",
            "",
        ]
    ),
    "nt_BSB.tsv": "\n".join(
        [
            BSB_HEADER,
            "40001043001\t40001043\tThis\t\t\t\t",
            "43001001001\t43001001\tIn\t\t\t\t",
            "43001001007\t43001001\t,\t\ty\t\t",
            "43021025001\t43021025\tparalyzed\ty\t\t\t",
            "62001001001\t62001001\tThat\t\t\t\t",
            "",
        ]
    ),
    "SBLGNT-BSB-manual.json": json.dumps(
        {
            "documents": [
                {"docid": "SBLGNT", "scheme": "BCVWP"},
                {"docid": "BSB", "scheme": "BCVW"},
            ],
            "meta": {"conformsTo": "0.3", "creator": "BiblioNexus"},
            "roles": ["source", "target"],
            "type": "translation",
            "records": [
                {
                    "source": [source],
                    "target": targets,
                    "meta": {"id": "x", "origin": "manual", "status": "created"},
                }
                for source, targets in [
                    ("n40001043001", ["40001043001"]),
                    ("n43001001001", ["43001001001", "43001001002"]),
                    ("n43021025001", ["43021025001"]),
                    ("n62001001001", ["62001001001"]),
                ]
            ],
        }
    ),
    "PolUGdanska.csv": "\n".join(
        [
            "Book,Chapter,Verse,Text",
            "Luke,24,53,I byli zawsze w świątyni.",
            'John,1,1,"Na początku było Słowo, a Słowo było u Boga."',
            # The last letter of the first word is written as z and a combining dot.
            'John,21,25,"Jest tez\u0307 wiele innych rzeczy."',
            'I John,1,1,"To, co było od początku;"',
            "Revelation of John,1,1,Objawienie Jezusa Chrystusa.",
            "",
        ]
    ),
    # Two sentences without a verb, one word each. The trees keep the letter with oxia too.
    "04-john.xml": '<?xml version="1.0" encoding="UTF-8"?>\n<book lang="el" id="JHN">'
    + "".join(
        f'<sentence><p>{text}</p><wg class="cl"><w ref="JHN {place}!1" after=" " class="{kind}"'
        f' lemma="{lemma}" morph="{code}" unicode="{text}">{text.strip(",")}</w></wg></sentence>'
        for place, text, kind, lemma, code in [
            ("1:1", "Ἐν", "prep", "ἐν", "PREP"),
            ("21:25", f"Λ{OXIA}γος,", "noun", f"λ{OXIA}γος", "N-NSM"),
        ]
    )
    + "</book>\n",
}

EXTRACTS = {
    "nestle1904.tsv": [
        NESTLE_HEADER.split("\t"),
        ["John 1:1", "Ἐν", "PREP", "PREP", "1722", "ἐν", "Ἐν"],
        ["John 21:25", "Λόγος,", "N-NSM", "N-NSM", "3056", "λόγος", "Λόγος"],
    ],
    "sblgnt.tsv": [
        SBLGNT_HEADER.split("\t"),
        ["n43001001001", "Ἐν-1", "Ἐν", "G1722", "In [the]", "in", "ἐν", "prep", "PREP"],
        ["n43021025001", "Λόγος-1", "Λόγος", "G3056", "Word", "word", "λόγος", "noun", "N-NSM"],
    ],
    "bsb.tsv": [
        BSB_HEADER.split("\t"),
        ["43001001001", "43001001", "In", "", "", "", ""],
        ["43001001007", "43001001", ",", "", "y", "", ""],
        ["43021025001", "43021025", "paralyzed", "y", "", "", ""],
    ],
    "ubg.tsv": [
        ["chapter", "verse", "text"],
        ["1", "1", "Na początku było Słowo, a Słowo było u Boga."],
        ["21", "25", "Jest też wiele innych rzeczy."],
    ],
    "syntax.tsv": [
        ["chapter", "verse", "word", "sentence", "clause", "parent", "role"],
        ["1", "1", "1", "1", "1", "", ""],
        ["21", "25", "1", "2", "1", "", ""],
    ],
}


def upstream_file(url):
    return UPSTREAM[PurePosixPath(urlsplit(url).path).name].encode("utf-8")


def read_extract(path):
    """Rows of an extract; cells past the header's last column are upstream's trailing tab."""
    text = path.read_bytes().decode("utf-8")
    assert text.endswith("\n")
    rows = [line.split("\t") for line in text.removesuffix("\n").split("\n")]
    width = len(rows[0])
    assert not any("".join(row[width:]) for row in rows)
    return [row[:width] for row in rows]


def assert_small_extracts(root):
    for name, rows in EXTRACTS.items():
        assert read_extract(root / SOURCES / name) == rows, name
    assert json.loads((root / SOURCES / "bsb-links.json").read_text(encoding="utf-8")) == [
        {"source": ["n43001001001"], "target": ["43001001001", "43001001002"]},
        {"source": ["n43021025001"], "target": ["43021025001"]},
    ]


def test_main_keeps_only_john(tmp_path):
    main(tmp_path, upstream_file)
    assert_small_extracts(tmp_path)


def test_main_replaces_old_extracts(tmp_path):
    folder = tmp_path / SOURCES
    folder.mkdir(parents=True)
    for name in NAMES:
        (folder / name).write_text("old\n" * 100, encoding="utf-8")
    main(tmp_path, upstream_file)
    assert_small_extracts(tmp_path)


@pytest.mark.parametrize("fails_at", range(1, 7))
def test_failed_download_leaves_the_old_extracts(tmp_path, fails_at):
    folder = tmp_path / SOURCES
    folder.mkdir(parents=True)
    for name in NAMES:
        (folder / name).write_text("old\n", encoding="utf-8")
    calls = []

    def fetch(url):
        calls.append(url)
        if len(calls) == fails_at:
            raise OSError("connection lost")
        return upstream_file(url)

    with pytest.raises(OSError, match="connection lost"):
        main(tmp_path, fetch)
    assert {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()} == {
        name: "old\n" for name in NAMES
    }


def test_main_downloads_by_itself_when_given_no_fetch(tmp_path):
    # urllib's own hook for replacing the transport. Only a subclass of the default handler
    # takes its place; any other handler would run after it, over the real network.
    class Canned(urllib.request.HTTPSHandler):
        def https_open(self, request):
            response = urllib.response.addinfourl(
                io.BytesIO(upstream_file(request.full_url)), Message(), request.full_url, 200
            )
            response.msg = "OK"
            return response

    urllib.request.install_opener(urllib.request.build_opener(Canned))
    try:
        main(tmp_path)
    finally:
        urllib.request.install_opener(None)
    assert_small_extracts(tmp_path)


def fetched_urls(tmp_path):
    urls = []
    main(tmp_path, lambda url: urls.append(url) or upstream_file(url))
    return urls


def test_every_download_is_pinned_and_the_pins_are_documented(tmp_path):
    readme = (ROOT / SOURCES / "README.md").read_text(encoding="utf-8")
    urls = fetched_urls(tmp_path)
    assert len(urls) == 6
    for url in urls:
        commit = re.search(r"/([0-9a-f]{40})/", url)
        assert commit, url
        assert commit.group(1) in readme, url
    for licence in ("CC0 1.0", "CC BY 4.0", "CC BY-ND 4.0", "public domain"):
        assert licence.lower() in readme.lower(), licence


# The committed extracts


def committed(name):
    header, *rows = read_extract(ROOT / SOURCES / name)
    return [dict(zip(header, row, strict=True)) for row in rows]


def first_chapter(name):
    # The older file keeps upstream's Unicode form; the extracts are NFC.
    text = unicodedata.normalize("NFC", (ROOT / "data" / name).read_text(encoding="utf-8"))
    header, *rows = [line.split("\t") for line in text.removesuffix("\n").split("\n")]
    return [dict(zip(header, row)) for row in rows]


def verse(row):
    chapter, number = row["BCV"].removeprefix("John ").split(":")
    return int(chapter), int(number)


def id_verse(word_id):
    digits = word_id.removeprefix("n")
    assert digits.startswith("43")
    return int(digits[2:5]), int(digits[5:8])


@pytest.mark.parametrize("name", NAMES)
def test_committed_extract_is_clean_text(name):
    text = (ROOT / SOURCES / name).read_bytes().decode("utf-8")
    assert unicodedata.is_normalized("NFC", text)
    assert "\ufeff" not in text
    assert "\r" not in text


def test_greek_text_is_complete():
    rows = committed("nestle1904.tsv")
    verses = [verse(r) for r in rows]
    assert len(rows) == 15643
    assert len(set(verses)) == 879
    assert verses == sorted(verses)
    assert {chapter for chapter, _ in verses} == set(range(1, 22))
    chapter1 = first_chapter("nestle1904-jan1.tsv")
    assert rows[: len(chapter1)] == chapter1


def test_sblgnt_is_complete():
    rows = committed("sblgnt.tsv")
    verses = {id_verse(r["id"]) for r in rows}
    assert len(rows) == 15625
    assert len(verses) == 878
    assert (5, 4) not in verses
    chapter1 = first_chapter("sblgnt-jan1.tsv")
    assert rows[: len(chapter1)] == chapter1


def test_polish_text_is_complete():
    rows = committed("ubg.tsv")
    texts = {(int(r["chapter"]), int(r["verse"])): r["text"] for r in rows}
    assert len(rows) == len(texts) == 879
    assert set(texts) == {verse(r) for r in committed("nestle1904.tsv")}
    assert texts[3, 16].startswith("Tak bowiem Bóg umiłował świat,")
    assert texts[5, 4].startswith("Anioł bowiem co pewien czas zstępował do sadzawki")
    assert all(texts.values())
    page = (ROOT / "data" / "ubg-jan1.txt").read_text(encoding="utf-8").split("\n")
    assert [texts[1, n] for n in range(1, 19)] == page[:18]


def test_english_text_is_complete():
    rows = committed("bsb.tsv")
    verses = {id_verse(r["id"]) for r in rows}
    assert len(rows) == 22225
    assert len(verses) == 878
    assert (5, 4) not in verses
    chapter1 = first_chapter("bsb-jan1.tsv")
    assert rows[: len(chapter1)] == chapter1


def test_links_join_words_that_exist():
    links = json.loads((ROOT / SOURCES / "bsb-links.json").read_text(encoding="utf-8"))
    assert len(links) == 13083
    greek = {r["id"] for r in committed("sblgnt.tsv")}
    english = {r["id"] for r in committed("bsb.tsv")}
    for link in links:
        assert set(link) == {"source", "target"}
        assert link["source"] and set(link["source"]) <= greek
        assert link["target"] and set(link["target"]) <= english
    chapter1 = json.loads(
        (ROOT / "data" / "bsb-powiazania-jan1.json").read_text(encoding="utf-8")
    )
    assert links[: len(chapter1)] == chapter1
