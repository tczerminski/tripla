"""Downloads the sources and keeps the Gospel of John. Run: python3 tools/john/extract.py"""

import csv
import json
import unicodedata
import urllib.request
from pathlib import Path

from syntax import syntax

# Pinned to commits: a later upstream change must not alter the text or renumber words
# under the hand-written links and hints.
NESTLE = (
    "https://raw.githubusercontent.com/biblicalhumanities/Nestle1904/"
    "713f28a3b7d4d66132f5aa809fa223fe79762e5d/"
)
ALIGNMENTS = (
    "https://raw.githubusercontent.com/Clear-Bible/Alignments/"
    "c99bd0ae6946775f932517656308ca19fc706921/data/"
)
BIBLES = (
    "https://raw.githubusercontent.com/scrollmapper/bible_databases/"
    "59b18c5af5845728c275d5b7178ad0d024172b1f/formats/csv/"
)
TREES = (
    "https://raw.githubusercontent.com/Clear-Bible/macula-greek/"
    "8423afe47b9e8f24b7772e808af45c7159a6fe7e/Nestle1904/lowfat/"
)


def download(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def john_lines(text, prefix):
    """The header and the lines of John, each exactly as upstream has it."""
    header, *lines = text.splitlines()
    return "".join(line + "\n" for line in [header, *(x for x in lines if x.startswith(prefix))])


def john_links(text):
    links = [
        {"source": record["source"], "target": record["target"]}
        for record in json.loads(text)["records"]
        if record["source"][0].startswith("n43")
    ]
    return json.dumps(links, ensure_ascii=False, indent=2) + "\n"


def john_polish(text):
    verses = [
        f"{row['Chapter']}\t{row['Verse']}\t{row['Text']}\n"
        for row in csv.DictReader(text.splitlines())
        if row["Book"] == "John"
    ]
    return "".join(["chapter\tverse\ttext\n", *verses])


def main(root, fetch=download):
    def read(url):
        return unicodedata.normalize("NFC", fetch(url).decode("utf-8-sig"))

    # Everything is downloaded before anything is written, so that a failed download
    # cannot leave extracts from two different versions side by side.
    nestle = john_lines(read(NESTLE + "morph/Nestle1904.csv"), "John ")
    extracts = {
        "nestle1904.tsv": nestle,
        "sblgnt.tsv": john_lines(read(ALIGNMENTS + "sources/SBLGNT.tsv"), "n43"),
        "bsb.tsv": john_lines(read(ALIGNMENTS + "eng/targets/BSB/nt_BSB.tsv"), "43"),
        "bsb-links.json": john_links(read(ALIGNMENTS + "eng/alignments/BSB/SBLGNT-BSB-manual.json")),
        "ubg.tsv": john_polish(read(BIBLES + "PolUGdanska.csv")),
        "syntax.tsv": syntax(read(TREES + "04-john.xml"), nestle),
    }
    folder = Path(root) / "data" / "john" / "sources"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in extracts.items():
        (folder / name).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[2])
