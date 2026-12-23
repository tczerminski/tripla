"""The clauses of John: from the syntax trees to data/john/sources/syntax.tsv."""

import re
import unicodedata
from pathlib import Path
from xml.etree.ElementTree import ParseError
from xml.sax.saxutils import quoteattr

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from backbone_by_hand import SENTENCES, marked, places, rows
from extract import main
from test_extract import NESTLE_HEADER, UPSTREAM, upstream_file

ROOT = Path(__file__).resolve().parents[2]
SOURCES = Path("data") / "john" / "sources"
HEADER = "chapter\tverse\tword\tsentence\tclause\tparent\trole"
COMMIT = "8423afe47b9e8f24b7772e808af45c7159a6fe7e"

# Small trees in the shapes of the upstream file. A tree is made with wg(); in it a number is
# the word with that number, and "v:3" is word 3 with the role v.

LEXICON = {
    "ἀγαπᾷς": ("V-PAI-2S", "ἀγαπάω"),
    "αἰτήσασθε": ("V-AMM-2P", "αἰτέω"),
    "αἰτήσητε": ("V-AAS-2P", "αἰτέω"),
    "ἀλλ’": ("CONJ", "ἀλλά"),
    "ἀλλὰ": ("CONJ", "ἀλλά"),
    "ἀμὴν": ("HEB", "ἀμήν"),
    "ἂν": ("PRT", "ἄν"),
    "ἄν": ("PRT", "ἄν"),
    "ἄνθρωπος": ("N-NSM", "ἄνθρωπος"),
    "ἀντλῆσαι": ("V-AAN", "ἀντλέω"),
    "ἀπεκρίθη": ("V-ADI-3S", "ἀποκρίνομαι"),
    "ἀπέστειλεν": ("V-AAI-3S", "ἀποστέλλω"),
    "ἀπόληται": ("V-2AMS-3S", "ἀπόλλυμι"),
    "ἄρτι": ("ADV", "ἄρτι"),
    "αὕτη": ("D-NSF", "οὗτος"),
    "αὐτόν": ("P-ASM", "αὐτός"),
    "αὐτῷ": ("P-DSM", "αὐτός"),
    "γὰρ": ("CONJ", "γάρ"),
    "γέγονεν": ("V-2RAI-3S", "γίνομαι"),
    "γεγραμμένα": ("V-RPP-NPN", "γράφω"),
    "δὲ": ("CONJ", "δέ"),
    "δεκάτη": ("A-NSF", "δέκατος"),
    "διδάσκαλε": ("N-VSM", "διδάσκαλος"),
    "δός": ("V-2AAM-2S", "δίδωμι"),
    "δώσει": ("V-FAI-3S", "δίδωμι"),
    "ἐὰν": ("COND", "ἐάν"),
    "ἐγὼ": ("P-1NS", "ἐγώ"),
    "ἔδωκεν": ("V-AAI-3S", "δίδωμι"),
    "εἰ": ("COND", "εἰ"),
    "εἶδεν": ("V-2AAI-3S", "ὁράω"),
    "εἶπεν": ("V-2AAI-3S", "λέγω"),
    "εἶπον": ("V-2AAI-1S", "λέγω"),
    "ἐκεῖνός": ("D-NSM", "ἐκεῖνος"),
    "ἐλθὼν": ("V-2AAP-NSM", "ἔρχομαι"),
    "ἐμοί": ("P-1DS", "ἐγώ"),
    "ἐν": ("PREP", "ἐν"),
    "ἐποίησεν": ("V-AAI-3S", "ποιέω"),
    "ἔρχεται": ("V-PNI-3S", "ἔρχομαι"),
    "ἐρχόμενος": ("V-PNP-NSM", "ἔρχομαι"),
    "ἐστὶν": ("V-PAI-3S", "εἰμί"),
    "ἔστιν": ("V-PAI-3S", "εἰμί"),
    "ἔχῃ": ("V-PAS-3S", "ἔχω"),
    "ἕως": ("ADV", "ἕως"),
    "ζωήν": ("N-ASF", "ζωή"),
    "ἡμεῖς": ("P-1NP", "ἐγώ"),
    "ἠγάπα": ("V-IAI-3S", "ἀγαπάω"),
    "ἠγάπησεν": ("V-AAI-3S", "ἀγαπάω"),
    "ἦλθεν": ("V-2AAI-3S", "ἔρχομαι"),
    "ἦν": ("V-IAI-3S", "εἰμί"),
    "ἠρώτησαν": ("V-AAI-3P", "ἐρωτάω"),
    "θέλητε": ("V-PAS-2P", "θέλω"),
    "θεός": ("N-NSM", "θεός"),
    "θεὸς": ("N-NSM", "θεός"),
    "ἰδὼν": ("V-2AAP-NSM", "ὁράω"),
    "ἰησοῦς": ("N-NSM", "Ἰησοῦς"),
    "ἵνα": ("CONJ", "ἵνα"),
    "καὶ": ("CONJ", "καί"),
    "καίτοιγε": ("CONJ", "καίτοιγε"),
    "κἀγὼ": ("P-1NS-K", "κἀγώ"),
    "κλέψῃ": ("V-AAS-3S", "κλέπτω"),
    "κρίνῃ": ("V-PAS-3S", "κρίνω"),
    "κρίσις": ("N-NSF", "κρίσις"),
    "λέγει": ("V-PAI-3S", "λέγω"),
    "λέγεται": ("V-PPI-3S", "λέγω"),
    "λέγοντες": ("V-PAP-NPM", "λέγω"),
    "λέγω": ("V-PAI-1S", "λέγω"),
    "μέντοι": ("CONJ", "μέντοι"),
    "μὴ": ("PRT-N", "μή"),
    "μή": ("PRT-N", "μή"),
    "μοι": ("P-1DS", "ἐγώ"),
    "ὁ": ("T-NSM", "ὁ"),
    "ἡ": ("T-NSF", "ὁ"),
    "ὃ": ("R-ASN", "ὅς"),
    "ἃ": ("R-NPN", "ὅς"),
    "ὃν": ("R-ASM", "ὅς"),
    "ὃς": ("R-NSM", "ὅς"),
    "οὗ": ("R-GSM", "ὅς"),
    "οἶδα": ("V-RAI-1S", "οἶδα"),
    "ὅπου": ("ADV", "ὅπου"),
    "ὅτε": ("ADV", "ὅτε"),
    "ὅτι": ("CONJ", "ὅτι"),
    "οὐ": ("PRT-N", "οὐ"),
    "οὔ": ("PRT-N", "οὐ"),
    "οὐκ": ("PRT-N", "οὐ"),
    "οὖν": ("CONJ", "οὖν"),
    "οὗτος": ("D-NSM", "οὗτος"),
    "πάτερ": ("N-VSM", "πατήρ"),
    "πατὴρ": ("N-NSM", "πατήρ"),
    "πατρὶ": ("N-DSM", "πατήρ"),
    "πεῖν": ("V-2AAN", "πίνω"),
    "ἐπίστευσεν": ("V-AAI-3S", "πιστεύω"),
    "πιστεύετε": ("V-PAM-2P", "πιστεύω"),
    "πνεῦμα": ("N-NSN", "πνεῦμα"),
    "πόθεν": ("ADV-I", "πόθεν"),
    "ποιήσας": ("V-AAP-NSM", "ποιέω"),
    "ποῦ": ("ADV-I", "ποῦ"),
    "ῥαββουνεί": ("ARAM", "Ῥαββουνεί"),
    "σημεῖα": ("N-APN", "σημεῖον"),
    "σοί": ("P-2DS", "σύ"),
    "σοι": ("P-2DS", "σύ"),
    "σύ": ("P-2NS", "σύ"),
    "σωθῇ": ("V-APS-3S", "σῴζω"),
    "τι": ("X-ASN", "τὶς"),
    "τίς": ("I-NSM", "τίς"),
    "τῷ": ("T-DSM", "ὁ"),
    "ὑμῖν": ("P-2DP", "σύ"),
    "ὑπάγει": ("V-PAI-3S", "ὑπάγω"),
    "ὡς": ("ADV", "ὡς"),
    "ὥστε": ("CONJ", "ὥστε"),
    "καθὼς": ("ADV", "καθώς"),
    "ὅταν": ("CONJ", "ὅταν"),
    "ὥσπερ": ("ADV", "ὥσπερ"),
    "ἐπεὶ": ("CONJ", "ἐπεί"),
    "πρὶν": ("ADV", "πρίν"),
    "ὅπως": ("ADV", "ὅπως"),
    "κἂν": ("COND-K", "κἄν"),
    "αὐτὸς": ("P-NSM", "αὐτός"),
    "γράφηται": ("V-PPS-3S", "γράφω"),
    "δεῦρο": ("V-PAM-2S", "δεῦρο"),
    "δεῦτε": ("V-PAM-2P", "δεῦτε"),
    "θεόν": ("N-ASM", "θεός"),
    "θεὸν": ("N-ASM", "θεός"),
    "κἀκεῖνος": ("D-NSM-K", "κἀκεῖνος"),
    "λέγων": ("V-PAP-NSM", "λέγω"),
    "με": ("P-1AS", "ἐγώ"),
    "μηδὲ": ("CONJ-N", "μηδέ"),
    "ναί": ("PRT", "ναί"),
    "οὔτε": ("CONJ-N", "οὔτε"),
    "πατέρα": ("N-ASM", "πατήρ"),
    "ποιήσατε": ("V-AAM-2P", "ποιέω"),
    "τὸν": ("T-ASM", "ὁ"),
    "υἱόν": ("N-ASM", "υἱός"),
    "ἅτινα": ("R-NPN", "ὅστις"),
    "ἐλθόντες": ("V-2AAP-NPM", "ἔρχομαι"),
    "ἔλεγεν": ("V-IAI-3S", "λέγω"),
    "ἔρχου": ("V-PNM-2S", "ἔρχομαι"),
    "ἠγάπησέν": ("V-AAI-3S", "ἀγαπάω"),
    "ἰδοὺ": ("V-2AMM-2S", "ὁράω"),
    "ἴδε": ("V-2AAM-2S", "ὁράω"),
    "ἴδετε": ("V-2AAM-2P", "ὁράω"),
    "ὑπάγω": ("V-PAI-1S", "ὑπάγω"),
    "ὢν": ("V-PAP-NSM", "εἰμί"),
}
SUBORDINATING = [
    "ὅτι", "ἵνα", "ὥστε", "ἐὰν", "εἰ", "ὅτε", "ὅταν", "καθὼς", "ὡς", "ἕως", "ὥσπερ", "ἐπεὶ",
    "πρὶν", "ὅπως", "κἂν", "ἄν",
]  # fmt: skip
CLASSES = {"V": "verb", "T": "det", "N": "noun", "A": "adj", "PREP": "prep", "CONJ": "conj"}
MOODS = {"I": "indicative", "S": "subjunctive", "M": "imperative", "O": "optative"}
MOODS |= {"P": "participle", "N": "infinitive"}
MARKS = ",.·;"


def tagged(text):
    """The words of a text as (word, code, lemma)."""
    return [
        (word, *LEXICON[unicodedata.normalize("NFC", word.rstrip(MARKS).lower())])
        for word in text.split(" ")
    ]


def wg(rule, *children, role="", cls="cl", **other):
    return rule, children, {"class": cls, "role": role, **other}


def group(*children, rule="", role=""):
    return wg(rule, *children, role=role, cls="", type="group")


def phrase(*children, role="", rule="DetNP", cls="np"):
    return wg(rule, *children, role=role, cls=cls)


def nominalized(*children, role="", rule="ADV-V"):
    return wg(rule, *children, role=role, clauseType="nominalized")


def attributes(values):
    return "".join(f" {name}={quoteattr(value)}" for name, value in values.items() if value)


def word_xml(place, tagged_word, role="", cls=None):
    (chapter, verse, n), (word, code, lemma) = place, tagged_word
    plain = word.rstrip(MARKS)
    mood = MOODS[re.match(r"V-2?..(.)", code)[1]] if code.startswith("V-") else ""
    if cls is None:
        opens = plain.lower() in SUBORDINATING and lemma != "ἄν"
        cls = "conj" if opens else CLASSES.get(code.split("-")[0], "adv")
    values = {
        "role": role,
        "ref": f"JHN {chapter}:{verse}!{n}",
        "after": word[len(plain) :] or " ",
        "class": cls,
        "xml:id": f"n43{chapter:03}{verse:03}{n:03}",
        "lemma": lemma,
        "normalized": plain,
        "mood": mood,
        "morph": code,
        "unicode": word,
    }
    return f"<w{attributes(values)}>{plain}</w>"


def tree_xml(node, words):
    """A tree over words, which are (place, tagged word) in the order of the text."""
    if isinstance(node, (int, str)):
        role, _, n = str(node).rpartition(":")
        role, _, cls = role.partition("/")
        return word_xml(*words[int(n) - 1], role, cls or None)
    rule, children, values = node
    # Upstream spells the attribute with a capital in the clauses that it has mended.
    name = "Rule" if rule.startswith("ClCl") else "rule"
    inside = "".join(tree_xml(child, words) for child in children)
    return f"<wg{attributes({name: rule, **values})}>{inside}</wg>"


def book_xml(*sentences):
    """The upstream file: each sentence is (its verses, its tree)."""
    parts = []
    for verses, tree in sentences:
        words = [
            ((*place, n), word)
            for place, first, text in verses
            for n, word in enumerate(tagged(text), first)
        ]
        shown = "".join(
            f'<milestone unit="verse" id="JHN {c}:{v}">JHN {c}:{v}</milestone> {text} '
            for (c, v), _, text in verses
        )
        parts.append(f"<sentence><p>{shown}</p>{tree_xml(tree, words)}</sentence>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<?xml-stylesheet href="treedown.css"?>\n'
        f'<book lang="el" id="JHN">{"".join(parts)}</book>\n'
    )


def nestle(*verses):
    lines = [
        f"John {c}:{v}\t{word}\t{code}\t{code}\t0\t{lemma}\t{word}\t"
        for (c, v), text in verses
        for word, code, lemma in tagged(text)
    ]
    return "\n".join([NESTLE_HEADER, *lines, ""])


def extract(root, trees, words):
    """The rows that the extract writes for these two upstream files."""
    files = UPSTREAM | {"04-john.xml": trees, "Nestle1904.csv": words}

    def fetch(url):
        return files[url.rsplit("/", 1)[1]].encode("utf-8")

    main(root, fetch)
    return read_rows(root)


def read_rows(root):
    path = root / SOURCES / "syntax.tsv"
    assert path.exists(), "the extract wrote no syntax.tsv"
    text = path.read_bytes().decode("utf-8")
    assert text.endswith("\n")
    header, *lines = text.removesuffix("\n").split("\n")
    assert header == HEADER
    return [line.split("\t") for line in lines]


def expected(*sentences):
    """The rows of chapter 1, verse 1, from sentences taken apart by hand."""
    found = {}
    for number, sentence in enumerate(sentences, 1):
        for (verse, n), cells in rows(sentence).items():
            clause, parent, role = cells
            found[verse, n] = ["1", str(verse), str(n), str(number), clause, parent, role]
    return [found[place] for place in sorted(found)]


THREE = wg("Conj3CL", wg("V", "v:1"), group(2, wg("V", "v:3")), group(4, "v:5"))
HE_CAME = wg("V", "v:1")

# Name: the text, its tree, and its sentences taken apart by hand.
CASES = {
    "clauses joined by and": (
        "Ἦλθεν καὶ εἶδεν καὶ ἐπίστευσεν.",
        THREE,
        [
            [
                ("1:1-1", None, "Ἦλθεν*"),
                ("1:2-3", None, "καὶ εἶδεν*"),
                ("1:4-5", None, "καὶ ἐπίστευσεν.*"),
            ]
        ],
    ),
    "a connective in second place": (
        "Ἦλθεν οὖν ὁ Ἰησοῦς.",
        wg("Conj-CL", 2, wg("V-S", "v:1", phrase(3, 4, role="s"))),
        [[("1:1-4", None, "Ἦλθεν* οὖν ὁ Ἰησοῦς.")]],
    ),
    "a second clause under the same link has no link": (
        "Ἠγάπησεν ὥστε ἔδωκεν ἵνα μὴ ἀπόληται ἀλλ’ ἔχῃ ζωήν.",
        wg(
            "ClCl",
            "v:1",
            wg(
                "sub-CL",
                2,
                wg(
                    "ClCl",
                    "v:3",
                    wg(
                        "sub-CL",
                        4,
                        wg("CLaCL", wg("ADV-V", "adv:5", "v:6"), group(7, wg("V-O", "v:8", "o:9"))),
                        role="adv",
                    ),
                ),
                role="o",
            ),
        ),
        [
            [
                ("1:1-1", None, "Ἠγάπησεν*"),
                ("1:2-3", 1, ">ὥστε ἔδωκεν^"),
                ("1:4-6", 2, ">ἵνα μὴ ἀπόληται^"),
                ("1:7-9", 2, "ἀλλ’ ἔχῃ^ ζωήν."),
            ]
        ],
    ),
    "a second clause may repeat the link": (
        "Οὐκ ἦλθεν ἵνα κρίνῃ ἀλλ’ ἵνα σωθῇ.",
        group(
            1,
            wg("ClCl", "v:2", wg("sub-CL", 3, wg("V", "v:4"), role="adv")),
            5,
            wg("sub-CL", 6, wg("V", "v:7")),
            rule="notCLbutCL2CL",
        ),
        [
            [
                ("1:1-2", None, "Οὐκ ἦλθεν*"),
                ("1:3-4", 1, ">ἵνα κρίνῃ^"),
                ("1:5-7", 1, "ἀλλ’ >ἵνα σωθῇ.^"),
            ]
        ],
    ),
    "two links joined by and": (
        "Οἶδα ὅτι ἦλθεν καὶ ὅτι ὑπάγει.",
        wg(
            "V-O",
            "v:1",
            wg(
                "CLaCL",
                wg("that-VP", 2, wg("V", "v:3")),
                group(4, wg("that-VP", 5, wg("V", "v:6"))),
                role="o",
            ),
        ),
        [
            [
                ("1:1-1", None, "Οἶδα*"),
                ("1:2-3", 1, ">ὅτι ἦλθεν^"),
                ("1:4-6", 1, "καὶ >ὅτι ὑπάγει.^"),
            ]
        ],
    ),
    "for after a link starts a main clause": (
        "Αὕτη ἐστὶν ἡ κρίσις, ὅτι ἦλθεν καὶ εἶδεν· ἔστιν γὰρ ὁ Θεός.",
        wg(
            "ClCl",
            wg("P-VC-S", "p:1", "vc:2", phrase(3, 4, role="s"), role="o"),
            5,
            wg(
                "CLaCL",
                wg("V", "v:6"),
                group(
                    7,
                    wg(
                        "ClCl",
                        wg("V", "v:8"),
                        wg("sub-CL", 10, wg("VC-S", "vc:9", phrase(11, 12, role="s"))),
                    ),
                ),
            ),
        ),
        [
            [
                ("1:1-4", None, "Αὕτη ἐστὶν* ἡ κρίσις,"),
                ("1:5-6", 1, ">ὅτι ἦλθεν^"),
                ("1:7-8", 1, "καὶ εἶδεν·^"),
                ("1:9-12", None, "ἔστιν* γὰρ ὁ Θεός."),
            ]
        ],
    ),
    # οὖν joins the whole sentence to what went before, but it stays in the clause where it stands:
    # a clause is shown as a line, and "οὖν εἶδεν." would be a line that cannot open like that.
    "a dependent clause before the main one": (
        "Ὅτε οὖν ἦλθεν, εἶδεν.",
        wg("Conj-CL", 2, wg("ADV-V", wg("sub-CL", 1, wg("V", "v:3"), role="adv"), "v:4")),
        [[("1:1-3", 2, ">Ὅτε οὖν ἦλθεν,^"), ("1:4-4", None, "εἶδεν.*")]],
    ),
    # The tree has these words in the dependent clause. A subject goes with the main verb as well;
    # what is said of the dependent verb alone stays with it.
    "a subject before the link": (
        "Ὁ Ἰησοῦς ὅτε ἦλθεν εἶδεν.",
        wg(
            "ClCl2",
            wg("sub-CL", "/conj:3", wg("S-V", phrase(1, 2, role="s"), "v:4"), role="adv"),
            "v:5",
        ),
        [[("1:1-2,1:5-5", None, "Ὁ Ἰησοῦς εἶδεν.*"), ("1:3-4", 1, ">ὅτε ἦλθεν^")]],
    ),
    "a phrase before the link": (
        "Ἐν ἐμοί ἐὰν σωθῇ, δώσει.",
        wg(
            "ClCl2",
            wg(
                "sub-CL",
                "/conj:3",
                wg("ADV-V", phrase(1, 2, rule="PrepNp", cls="pp", role="adv"), "v:4"),
                role="adv",
            ),
            "v:5",
        ),
        [[("1:1-4", 2, "Ἐν ἐμοί >ἐὰν σωθῇ,^"), ("1:5-5", None, "δώσει.*")]],
    ),
    # "Whom he saw" says who came, so it stays with the main clause.
    "a relative clause before the link": (
        "Ἦλθεν ὁ Ἰησοῦς, ὃν εἶδεν ὅτι ἔρχεται.",
        wg(
            "ClCl",
            wg("V-S", "v:1", phrase(2, 3, role="s"), role="o"),
            nominalized("adv:4", "v:5", role="adv"),
            6,
            wg("V", "v:7"),
        ),
        [[("1:1-5", None, "Ἦλθεν* ὁ Ἰησοῦς, ὃν εἶδεν~"), ("1:6-7", 1, ">ὅτι ἔρχεται.^")]],
    ),
    # "Not to have life but signs": the signs are what he would have, so they go on with ἵνα.
    "a second object after a dependent clause": (
        "Ἦλθεν οὐκ ἵνα ἔχῃ ζωήν ἀλλὰ σημεῖα.",
        wg(
            "ClCl",
            "v:1",
            group(
                "adv:2",
                wg("sub-CL", 3, wg("V-O", "v:4", "o:5")),
                "/conj:6",
                "o:7",
                rule="notCLbutCL2CL",
            ),
        ),
        [[("1:1-2", None, "Ἦλθεν* οὐκ"), ("1:3-7", 1, ">ἵνα ἔχῃ^ ζωήν ἀλλὰ σημεῖα.")]],
    ),
    "a dependent clause inside the main one": (
        "Ὁ Ἰησοῦς ὅτε ἦλθεν εἶδεν.",
        wg("S-ADV-V", phrase(1, 2, role="s"), wg("sub-CL", 3, wg("V", "v:4"), role="adv"), "v:5"),
        [[("1:1-2,1:5-5", None, "Ὁ Ἰησοῦς εἶδεν.*"), ("1:3-4", 1, ">ὅτε ἦλθεν^")]],
    ),
    "a relative clause with its noun": (
        "Ἔστιν ἄνθρωπος ὃς εἶδεν.",
        wg("VC-S", "vc:1", phrase(2, nominalized("s:3", "v:4"), rule="NpRel", role="s")),
        [[("1:1-4", None, "Ἔστιν* ἄνθρωπος ὃς εἶδεν.~")]],
    ),
    "a relative clause as the object": (
        "Εἶδεν ὃν ἠγάπα.",
        wg("V-O", "v:1", nominalized("o:2", "v:3", role="o")),
        [[("1:1-3", None, "Εἶδεν* ὃν ἠγάπα.~")]],
    ),
    "a relative clause beside its antecedent": (
        "Σημεῖα ἐποίησεν ὁ Ἰησοῦς, ἃ οὐκ ἔστιν γεγραμμένα.",
        wg(
            "ClCl",
            wg("O-V-S", "o:1", "v:2", phrase(3, 4, role="s"), role="o"),
            "s:5",
            "adv:6",
            wg("BeVerb", 7, 8, role="v", cls="vp"),
        ),
        [[("1:1-8", None, "Σημεῖα ἐποίησεν* ὁ Ἰησοῦς, ἃ οὐκ ἔστιν~ γεγραμμένα.+")]],
    ),
    "a clause of place": (
        "Ἦλθεν ὅπου ἦν ὁ Ἰησοῦς.",
        wg("V-ADV", "v:1", nominalized("p/conj:2", "vc:3", phrase(4, 5, role="s"), role="adv")),
        [[("1:1-5", None, "Ἦλθεν* ὅπου ἦν~ ὁ Ἰησοῦς.")]],
    ),
    "indirect questions": (
        "Οὐκ οἶδα πόθεν ἔρχεται καὶ ποῦ ὑπάγει.",
        wg(
            "ADV-V-O",
            "adv:1",
            "v:2",
            wg(
                "CLaCL",
                wg("ADV-V", "adv:3", "v:4"),
                group(5, wg("ADV-V", "adv:6", "v:7")),
                role="o",
            ),
        ),
        [[("1:1-7", None, "Οὐκ οἶδα* πόθεν ἔρχεται~ καὶ ποῦ ὑπάγει.~")]],
    ),
    "a link inside a relative clause": (
        "Εἶδεν ὃν ἀπέστειλεν ἵνα σωθῇ.",
        wg(
            "V-O",
            "v:1",
            nominalized("o:2", "v:3", wg("sub-CL", 4, wg("V", "v:5"), role="adv"), role="o"),
        ),
        [[("1:1-3", None, "Εἶδεν* ὃν ἀπέστειλεν~"), ("1:4-5", 1, ">ἵνα σωθῇ.^")]],
    ),
    "participles and infinitives": (
        "Ἐλθὼν καὶ ἰδὼν ἀπέστειλεν ἀντλῆσαι.",
        wg(
            "ADV-V-ADV",
            wg("CLaCL", wg("V", "v:1"), group(2, wg("V", "v:3")), role="adv"),
            "v:4",
            wg("V", "v:5", role="adv"),
        ),
        [[("1:1-5", None, "Ἐλθὼν+ καὶ ἰδὼν+ ἀπέστειλεν* ἀντλῆσαι.=")]],
    ),
    "speech": (
        "Λέγει αὐτῷ ὁ Ἰησοῦς Δός μοι πεῖν.",
        wg(
            "ClCl",
            "v:1",
            "io:2",
            phrase(3, 4, role="s"),
            wg("V-IO-O", "v:5", "io:6", "v:7", role="o"),
        ),
        [
            [("1:1-4", None, "Λέγει* αὐτῷ ὁ Ἰησοῦς")],
            [("1:5-7", None, "Δός* μοι πεῖν.=")],
        ],
    ),
    "speech of several clauses after a participle": (
        "Ἠρώτησαν αὐτόν λέγοντες Τίς ἦλθεν ἵνα σωθῇ; καὶ τίς εἶδεν;",
        wg(
            "V-O-ADV",
            "v:1",
            "o:2",
            wg(
                "ClCl",
                "v:3",
                wg(
                    "CLaCL",
                    wg("ClCl", "s:4", "v:5", wg("sub-CL", 6, wg("V", "v:7"), role="adv")),
                    group(8, wg("S-V", "s:9", "v:10")),
                    role="o",
                ),
                role="adv",
            ),
        ),
        [
            [("1:1-3", None, "Ἠρώτησαν* αὐτόν λέγοντες+")],
            [
                ("1:4-5", None, "Τίς ἦλθεν*"),
                ("1:6-7", 1, ">ἵνα σωθῇ;^"),
                ("1:8-10", None, "καὶ τίς εἶδεν;*"),
            ],
        ],
    ),
    "speech after a link": (
        "Λέγει ὅτι Οὐκ οἶδα.",
        wg("V-O", "v:1", wg("that-VP", 2, wg("ADV-V", "adv:3", "v:4"), role="o")),
        [[("1:1-1", None, "Λέγει*"), ("1:2-4", 1, ">ὅτι Οὐκ οἶδα.^")]],
    ),
    "speech after I say to you": (
        "Ἀμὴν ἀμὴν λέγω ὑμῖν, ἐὰν σωθῇ, δώσει.",
        wg(
            "ClCl",
            wg("AdvpAdvp", 1, 2, role="adv", cls="advp"),
            "v:3",
            "io:4",
            wg("ADV-V", wg("sub-CL", 5, wg("V", "v:6"), role="adv"), "v:7", role="o"),
        ),
        [
            [("1:1-4", None, "Ἀμὴν ἀμὴν λέγω* ὑμῖν,")],
            [("1:5-6", 2, ">ἐὰν σωθῇ,^"), ("1:7-7", None, "δώσει.*")],
        ],
    ),
    "a sentence that goes on after the speech": (
        "Εἶπεν Δός μοι, καὶ ἦλθεν.",
        wg("CLaCL", wg("V-O", "v:1", wg("V-IO", "v:2", "io:3", role="o")), group(4, "v:5")),
        [
            [("1:1-1", None, "Εἶπεν*"), ("1:4-5", None, "καὶ ἦλθεν.*")],
            [("1:2-3", None, "Δός* μοι,")],
        ],
    ),
    # In the next three the tree does not set the speech apart; the capital letter does.
    "speech without a verb": (
        "Ἀπεκρίθη αὐτῷ Οὔ.",
        wg("ClCl", "v:1", "io:2", "adv:3"),
        [[("1:1-2", None, "Ἀπεκρίθη* αὐτῷ")], [("1:3-3", None, "Οὔ.")]],
    ),
    "speech inside a relative clause": (
        "Οὗτος ἦν ὃν εἶπον Ὁ ἐρχόμενος γέγονεν, ὅτι ἦν.",
        wg(
            "S-VC-P",
            "s:1",
            "vc:2",
            wg(
                "ClCl",
                nominalized("adv:3", "v:4", role="adv"),
                wg("DetCL", 5, nominalized("v:6", rule="V"), role="s"),
                "vc:7",
                wg("sub-CL", 8, wg("VC", "vc:9"), role="adv"),
                role="p",
            ),
        ),
        [
            [("1:1-4", None, "Οὗτος ἦν* ὃν εἶπον~")],
            [("1:5-7", None, "Ὁ ἐρχόμενος+ γέγονεν,*"), ("1:8-9", 1, ">ὅτι ἦν.^")],
        ],
    ),
    # The tree has the first words of the speech as a phrase beside the verb, not as its object.
    "speech that opens with a subject": (
        "Οὗτος ἦν ὃν εἶπον Ὁ Θεὸς ἔρχεται.",
        wg(
            "S-VC-P",
            "s:1",
            "vc:2",
            wg("ClCl", nominalized("o:3", "v:4", role="adv"), phrase(5, 6, role="s"), "v:7"),
        ),
        [
            [("1:1-4", None, "Οὗτος ἦν* ὃν εἶπον~")],
            [("1:5-7", None, "Ὁ Θεὸς ἔρχεται.*")],
        ],
    ),
    "speech of a phrase": (
        "Λέγει αὐτῷ Ῥαββουνεί ὃ λέγεται Διδάσκαλε.",
        wg(
            "ClCl",
            "v:1",
            "io:2",
            phrase(3, nominalized("s:4", "vc:5", "aux:6"), rule="NP-CL", role="aux"),
        ),
        [
            [("1:1-2", None, "Λέγει* αὐτῷ")],
            [("1:3-6", None, "Ῥαββουνεί ὃ λέγεται~ Διδάσκαλε.")],
        ],
    ),
    "speech inside speech": (
        "Ὃς δὲ ἀπεκρίθη αὐτῷ Ὁ ποιήσας ἐκεῖνός μοι εἶπεν Δός μοι.",
        wg(
            "Conj-CL",
            2,
            wg(
                "ClCl2",
                wg("S-V-IO", "s:1", "v:3", "io:4", role="o"),
                wg("DetCL", 5, nominalized("v:6", rule="V"), role="aux"),
                "s:7",
                "io:8",
                "v:9",
                wg("V-IO", "v:10", "io:11", role="o"),
            ),
        ),
        [
            [("1:1-4", None, "Ὃς δὲ ἀπεκρίθη* αὐτῷ")],
            [("1:5-9", None, "Ὁ ποιήσας+ ἐκεῖνός μοι εἶπεν*")],
            [("1:10-11", None, "Δός* μοι.")],
        ],
    ),
    "a question without a verb before the next clause": (
        "Λέγει αὐτῷ Τίς ὑμῖν; οὗτος ἔρχεται.",
        wg(
            "ClCl",
            "v:1",
            "io:2",
            group(
                wg("S-IO", "s:3", "io:4", predication="elided"),
                wg("S-V", "s:5", "v:6"),
                rule="ClCl",
                role="o2",
            ),
        ),
        [
            [("1:1-2", None, "Λέγει* αὐτῷ")],
            [("1:3-4", None, "Τίς ὑμῖν;"), ("1:5-6", None, "οὗτος ἔρχεται.*")],
        ],
    ),
    # The narrator explains, and does not go on with "he says to him".
    "a remark after the speech": (
        "Λέγει αὐτῷ Τίς ἦλθεν; οὐ γὰρ εἶδεν.",
        wg(
            "ClCl",
            "v:1",
            "io:2",
            wg("S-V", "s:3", "v:4", role="o"),
            wg("sub-CL", "/conj:6", wg("ADV-V", "adv:5", "v:7"), role="adv"),
        ),
        [
            [("1:1-2", None, "Λέγει* αὐτῷ")],
            [("1:3-4", None, "Τίς ἦλθεν;*")],
            [("1:5-7", None, "οὐ γὰρ εἶδεν.*")],
        ],
    ),
    "an address before a dependent clause": (
        "Τίς ἦλθεν, Πάτερ, ἵνα σωθῇ;",
        wg("ClCl", "s:1", "v:2", "aux:3", wg("sub-CL", 4, wg("V", "v:5"), role="adv")),
        [[("1:1-3", None, "Τίς ἦλθεν,* Πάτερ,"), ("1:4-5", 1, ">ἵνα σωθῇ;^")]],
    ),
    # "Having seen him" belongs to what stands before it: καί and γάρ open the next clause.
    "a participle before the next clause": (
        "Ἦλθεν ὁ Ἰησοῦς, ἰδὼν αὐτόν· καὶ οὗτος γὰρ εἶδεν.",
        wg(
            "ClCl",
            "v:1",
            phrase(2, 3, role="s"),
            wg("V-O", "v:4", "o:5", role="adv"),
            wg(
                "sub-CL",
                "/conj:8",
                wg("S-V", phrase("/adv:6", 7, rule="AdvpNp", role="s"), "v:9"),
                role="adv",
            ),
        ),
        [
            [
                ("1:1-5", None, "Ἦλθεν* ὁ Ἰησοῦς, ἰδὼν+ αὐτόν·"),
                ("1:6-9", None, "καὶ οὗτος γὰρ εἶδεν.*"),
            ]
        ],
    ),
    "a copula left out": (
        "Πνεῦμα ὁ Θεός.",
        wg("P-S", "p:1", phrase(2, 3, role="s")),
        [[("1:1-3", None, "Πνεῦμα ὁ Θεός.")]],
    ),
    "copulas left out under a link": (
        "Πιστεύετε ὅτι ἐγὼ ἐν τῷ Πατρὶ καὶ ὁ Πατὴρ ἐν ἐμοί.",
        wg(
            "V-O",
            "v:1",
            wg(
                "that-VP",
                2,
                wg(
                    "CLaCL",
                    wg("S-P", "s:3", phrase(4, phrase(5, 6), rule="PrepNp", cls="pp", role="p")),
                    group(
                        7,
                        wg(
                            "S-P",
                            phrase(8, 9, role="s"),
                            phrase(10, 11, rule="PrepNp", cls="pp", role="p"),
                        ),
                    ),
                ),
                role="o",
            ),
        ),
        [
            [
                ("1:1-1", None, "Πιστεύετε*"),
                ("1:2-6", 1, ">ὅτι ἐγὼ ἐν τῷ Πατρὶ"),
                ("1:7-11", 1, "καὶ ὁ Πατὴρ ἐν ἐμοί."),
            ]
        ],
    ),
    # "Otherwise", "except", "as we": εἰ, ἐάν, ὡς and καθώς without a finite verb of their own open
    # no clause, although the tree has one. To ask for a condition there would teach it wrongly.
    "if not": (
        "Εἰ μή, ἦλθεν.",
        wg("ADV-V", wg("sub-CL", 1, wg("ADV", "adv:2"), role="adv"), "v:3"),
        [[("1:1-3", None, "Εἰ μή, ἦλθεν.*")]],
    ),
    "as we": (
        "Ἦλθεν καθὼς ἡμεῖς.",
        wg("V-ADV", "v:1", wg("sub-CL", 2, wg("S", "s:3"), role="adv")),
        [[("1:1-3", None, "Ἦλθεν* καθὼς ἡμεῖς.")]],
    ),
    "as you in me and I in you": (
        "Ἔδωκεν ἵνα σωθῇ, καθὼς σύ ἐν ἐμοί κἀγὼ ἐν σοί.",
        wg(
            "ClCl",
            "v:1",
            wg(
                "sub-CL",
                2,
                wg(
                    "ClCl",
                    "v:3",
                    wg(
                        "sub-CL",
                        4,
                        wg(
                            "ClCl2",
                            wg("S-P", "s:5", phrase(6, 7, rule="PrepNp", cls="pp", role="p")),
                            wg("S-P", "s:8", phrase(9, 10, rule="PrepNp", cls="pp", role="p")),
                        ),
                        role="adv",
                    ),
                ),
                role="adv",
            ),
        ),
        [
            [
                ("1:1-1", None, "Ἔδωκεν*"),
                ("1:2-10", 1, ">ἵνα σωθῇ,^ καθὼς σύ ἐν ἐμοί κἀγὼ ἐν σοί."),
            ]
        ],
    ),
    # The verb belongs to ἵνα, not to εἰ, so only ἵνα opens a clause.
    "except in order to": (
        "Οὐκ ἔρχεται εἰ μὴ ἵνα κλέψῃ.",
        wg(
            "ADV-V-ADV",
            "adv:1",
            "v:2",
            wg("sub-CL", 3, wg("ADV-ADV", "adv:4", wg("sub-CL", 5, wg("V", "v:6"), role="adv"))),
        ),
        [[("1:1-4", None, "Οὐκ ἔρχεται* εἰ μὴ"), ("1:5-6", 1, ">ἵνα κλέψῃ.^")]],
    ),
    # Nothing in the sentence for the clause to hang on, so it stands at the top itself. Its verb
    # still carries no main clause.
    "a dependent clause alone": (
        "Ἐὰν οὖν θέλητε;",
        wg("Conj-CL", 2, wg("sub-CL", 1, wg("V", "v:3"))),
        [[("1:1-3", None, ">Ἐὰν οὖν θέλητε;^")]],
    ),
    # Words that open a clause elsewhere, but not here.
    "until now": (
        "Ἦλθεν ἕως ἄρτι.",
        wg("V-ADV", "v:1", phrase("/prep:2", 3, rule="PrepNp", cls="pp", role="adv")),
        [[("1:1-3", None, "Ἦλθεν* ἕως ἄρτι.")]],
    ),
    "about the tenth": (
        "Ἦν ὡς δεκάτη.",
        wg("VC-P", "vc:1", phrase("/prep:2", 3, rule="PrepNp", cls="pp", role="p")),
        [[("1:1-3", None, "Ἦν* ὡς δεκάτη.")]],
    ),
    "whatever you wish": (
        "Ὃ ἐὰν θέλητε αἰτήσασθε.",
        wg("O-V", wg("PtclCL", "/ptcl:2", nominalized("o:1", "v:3"), role="o"), "v:4"),
        [[("1:1-4", None, "Ὃ ἐὰν θέλητε~ αἰτήσασθε.*")]],
    ),
    "would not have come": (
        "Οὐκ ἂν ἦλθεν.",
        wg("PtclCL", "/ptcl:2", wg("ADV-V", "adv:1", "v:3")),
        [[("1:1-3", None, "Οὐκ ἂν ἦλθεν.*")]],
    ),
    # And the other way round: tagged as something else, but opening a clause.
    "ἄν for ἐάν": (
        "Ἄν τι αἰτήσητε, δώσει.",
        wg("O-V", wg("PtclCL", "/ptcl:1", wg("O-V", "o:2", "v:3"), role="o"), "v:4"),
        [[("1:1-3", 2, ">Ἄν τι αἰτήσητε,^"), ("1:4-4", None, "δώσει.*")]],
    ),
    "until with its relative": (
        "Ἦλθεν ἕως οὗ εἶδεν.",
        wg(
            "V-ADV",
            "v:1",
            phrase("/prep:2", nominalized("adv:3", "v:4"), rule="PrepNp", cls="pp", role="adv"),
        ),
        [[("1:1-1", None, "Ἦλθεν*"), ("1:2-4", 1, ">ἕως οὗ εἶδεν.^")]],
    ),
    "a link tagged as an adverb": (
        "Ἔδωκεν ἵνα σωθῇ.",
        wg("ClCl", wg("V", "v:1", role="o"), "/adv:2", wg("V", "v:3")),
        [[("1:1-1", None, "Ἔδωκεν*"), ("1:2-3", 1, ">ἵνα σωθῇ.^")]],
    ),
    # A full stop of the edition ends a sentence, whatever the tree joins over it.
    "a full stop inside a tree": (
        "Ἦλθεν ὁ Ἰησοῦς. οὗτος ἔδωκεν ζωήν.",
        group(
            wg("V-S", "v:1", phrase(2, 3, role="s")),
            wg("S-V-O", "s:4", "v:5", "o:6"),
            rule="ClCl",
        ),
        [
            [("1:1-3", None, "Ἦλθεν* ὁ Ἰησοῦς.")],
            [("1:4-6", None, "οὗτος ἔδωκεν* ζωήν.")],
        ],
    ),
    "a dependent clause and its main one after a full stop": (
        "Δώσει. ἐὰν δὲ θέλητε, αἰτήσασθε.",
        wg(
            "ClCl",
            "v:1",
            wg("Conj-CL", 3, wg("ClCl2", wg("sub-CL", 2, wg("V", "v:4"), role="adv"), "v:5")),
        ),
        [
            [("1:1-1", None, "Δώσει.*")],
            [("1:2-4", 2, ">ἐὰν δὲ θέλητε,^"), ("1:5-5", None, "αἰτήσασθε.*")],
        ],
    ),
    # What it hung on stands in another sentence, so it is at the top, as in 18:9.
    "only a dependent clause after a full stop": (
        "Ἦλθεν. ἵνα σωθῇ.",
        wg("ClCl", "v:1", wg("sub-CL", 2, wg("V", "v:3"), role="adv")),
        [[("1:1-1", None, "Ἦλθεν.*")], [("1:2-3", None, ">ἵνα σωθῇ.^")]],
    ),
    # The link stands in the other sentence, so the second clause does not go on under it.
    "a clause joined by and after a full stop": (
        "Οἶδα ὅτι ἦλθεν. καὶ ὑπάγει.",
        wg(
            "V-O",
            "v:1",
            wg("that-VP", 2, wg("CLaCL", wg("V", "v:3"), group(4, wg("V", "v:5"))), role="o"),
        ),
        [
            [("1:1-1", None, "Οἶδα*"), ("1:2-3", 1, ">ὅτι ἦλθεν.^")],
            [("1:4-5", None, "καὶ ὑπάγει.*")],
        ],
    ),
    "a speech that ends with a full stop": (
        "Εἶπεν Δός μοι. καὶ ἦλθεν.",
        wg("CLaCL", wg("V-O", "v:1", wg("V-IO", "v:2", "io:3", role="o")), group(4, "v:5")),
        [
            [("1:1-1", None, "Εἶπεν*")],
            [("1:2-3", None, "Δός* μοι.")],
            [("1:4-5", None, "καὶ ἦλθεν.*")],
        ],
    ),
    # "Look" and "come" only point where another verb carries the clause.
    "look before a verb": (
        "Ἴδε ὁ Ἰησοῦς ἔρχεται.",
        wg("ClCl", "aux:1", wg("S-V", phrase(2, 3, role="s"), "v:4")),
        [[("1:1-4", None, "Ἴδε! ὁ Ἰησοῦς ἔρχεται.*")]],
    ),
    "behold before a verb": (
        "Ἦλθεν καὶ ἰδοὺ ἔρχεται ὁ Ἰησοῦς.",
        wg("CLaCL", "v:1", group(2, wg("ClCl", "aux:3", wg("V-S", "v:4", phrase(5, 6, role="s"))))),
        [
            [
                ("1:1-1", None, "Ἦλθεν*"),
                ("1:2-6", None, "καὶ ἰδοὺ! ἔρχεται* ὁ Ἰησοῦς."),
            ]
        ],
    ),
    # ἴδετε is what they are to do.
    "come before see": (
        "Δεῦτε ἴδετε αὐτόν.",
        wg("ClCl2", "v:1", wg("V-O", "v:2", "o:3")),
        [[("1:1-3", None, "Δεῦτε! ἴδετε* αὐτόν.")]],
    ),
    "come before a request": (
        "Δεῦρο δός μοι.",
        wg("ClCl2", "v:1", wg("V-IO", "v:2", "io:3")),
        [[("1:1-3", None, "Δεῦρο! δός* μοι.")]],
    ),
    "look without another verb": (
        "Ἴδε ὁ Ἰησοῦς ἐρχόμενος.",
        wg("V-P", "v:1", phrase(2, phrase(3, nominalized("v:4", rule="V")), role="p")),
        [[("1:1-4", None, "Ἴδε* ὁ Ἰησοῦς ἐρχόμενος.+")]],
    ),
    # The verbs of the other clauses do not carry this one.
    "look before a relative clause": (
        "Ἴδε ἄνθρωπος ὃς ἦλθεν.",
        wg("V-P", "v:1", phrase(2, nominalized("s:3", "v:4"), rule="NpRel", role="p")),
        [[("1:1-4", None, "Ἴδε* ἄνθρωπος ὃς ἦλθεν.~")]],
    ),
    "look before a dependent clause": (
        "Ἴδε ὅτι ἔρχεται.",
        wg("V-O", "v:1", wg("that-VP", 2, wg("V", "v:3"), role="o")),
        [[("1:1-1", None, "Ἴδε*"), ("1:2-3", 1, ">ὅτι ἔρχεται.^")]],
    ),
    "come and look": (
        "Ἔρχου καὶ ἴδε.",
        wg("CLaCL", "v:1", group(2, "v:3")),
        [[("1:1-1", None, "Ἔρχου*"), ("1:2-3", None, "καὶ ἴδε.*")]],
    ),
    "neither and nor": (
        "Οὔτε ἦλθεν οὔτε ἀπέστειλεν.",
        wg("aCLaCL", group(1, wg("V", "v:2")), group(3, wg("V", "v:4"))),
        [[("1:1-2", None, "Οὔτε ἦλθεν*"), ("1:3-4", None, "οὔτε ἀπέστειλεν.*")]],
    ),
    "a second clause with nor under the same link": (
        "Ἦλθεν ἵνα μὴ κρίνῃ μηδὲ κλέψῃ.",
        wg(
            "ClCl",
            "v:1",
            wg(
                "sub-CL",
                2,
                wg("CLaCL", wg("ADV-V", "adv:3", "v:4"), group(5, wg("V", "v:6"))),
                role="adv",
            ),
        ),
        [
            [
                ("1:1-1", None, "Ἦλθεν*"),
                ("1:2-4", 1, ">ἵνα μὴ κρίνῃ^"),
                ("1:5-6", 1, "μηδὲ κλέψῃ.^"),
            ]
        ],
    ),
    # "And he" and "and I" are one word each, and open a clause as "and" does.
    "a clause that opens with and he": (
        "Ἠγάπησεν αὐτόν κἀκεῖνος ἐπίστευσεν.",
        group(wg("V-O", "v:1", "o:2"), wg("S-V", "s:3", "v:4"), rule="ClCl"),
        [[("1:1-2", None, "Ἠγάπησεν* αὐτόν"), ("1:3-4", None, "κἀκεῖνος ἐπίστευσεν.*")]],
    ),
    # The tree has the second clause as an object of the first.
    "a clause that opens with and I": (
        "Ἠγάπησέν με ὁ Πατὴρ κἀγὼ οἶδα αὐτόν.",
        wg(
            "ClCl",
            "v:1",
            "o:2",
            phrase(3, 4, role="s"),
            wg("S-V-O", "s:5", "v:6", "o:7", role="o"),
        ),
        [
            [
                ("1:1-4", None, "Ἠγάπησέν* με ὁ Πατὴρ"),
                ("1:5-7", None, "κἀγὼ οἶδα* αὐτόν."),
            ]
        ],
    ),
    # He called God his Father. The noun has its capital everywhere, so no speech begins there.
    "a noun with a capital after a verb of saying": (
        "Πατέρα ἔλεγεν τὸν Θεόν.",
        wg("O2-V-O", "o2:1", "v:2", phrase(3, 4, role="o")),
        [[("1:1-4", None, "Πατέρα ἔλεγεν* τὸν Θεόν.")]],
    ),
    # And so has a name. After the comma nothing is waited for that he might have said.
    "a name after a comma": (
        "Ἀπεκρίθη αὐτῷ, Ἰησοῦς δὲ ὑπάγει.",
        wg("ClCl", wg("V-IO", "v:1", "io:2"), wg("Conj-CL", 4, wg("S-V", "s:3", "v:5"))),
        [[("1:1-2", None, "Ἀπεκρίθη* αὐτῷ,"), ("1:3-5", None, "Ἰησοῦς δὲ ὑπάγει.*")]],
    ),
    # The tree gives the last two clauses together the role of an object.
    "two clauses with one role": (
        "Ἦλθεν καὶ εἶδεν, ἠγάπησεν δὲ αὐτόν.",
        wg(
            "CLaCL",
            "v:1",
            group(
                2,
                group(
                    wg("V", "v:3"),
                    wg("Conj-CL", 5, wg("V-O", "v:4", "o:6")),
                    rule="ClCl",
                    role="o",
                ),
            ),
        ),
        [
            [
                ("1:1-1", None, "Ἦλθεν*"),
                ("1:2-3", None, "καὶ εἶδεν,*"),
                ("1:4-6", None, "ἠγάπησεν* δὲ αὐτόν."),
            ]
        ],
    ),
    "a verb of two words": (
        "Ὁ Ἰησοῦς ἦν ἐρχόμενος.",
        wg("S-V", phrase(1, 2, role="s"), wg("BeVerb", 3, 4, role="v", cls="vp")),
        [[("1:1-4", None, "Ὁ Ἰησοῦς ἦν* ἐρχόμενος.+")]],
    ),
    # "And saying" goes with "he came": neither the verb of the speech nor the mark at its end
    # makes a clause of it.
    "a speech after and saying": (
        "Ἦλθεν ἰδὼν καὶ λέγων Κἀγὼ οἶδα.",
        wg(
            "CLaCL",
            wg("V-ADV", "v:1", wg("V", "v:2", role="adv")),
            group(3, wg("ClCl", "v:4", wg("S-V", "s:5", "v:6", role="o"))),
        ),
        [
            [("1:1-4", None, "Ἦλθεν* ἰδὼν+ καὶ λέγων+")],
            [("1:5-6", None, "Κἀγὼ οἶδα.*")],
        ],
    ),
    "a question after and saying": (
        "Ἦλθεν ἰδὼν καὶ λέγων Τίς ἔρχεται;",
        wg(
            "CLaCL",
            wg("V-ADV", "v:1", wg("V", "v:2", role="adv")),
            group(3, wg("ClCl", "v:4", wg("S-V", "s:5", "v:6", role="o"))),
        ),
        [
            [("1:1-4", None, "Ἦλθεν* ἰδὼν+ καὶ λέγων+")],
            [("1:5-6", None, "Τίς ἔρχεται;*")],
        ],
    ),
    "an indirect question after a comma": (
        "Οὐκ οἶδα, πόθεν ἔρχεται.",
        wg("ADV-V-O", "adv:1", "v:2", wg("ADV-V", "adv:3", "v:4", role="o")),
        [[("1:1-4", None, "Οὐκ οἶδα,* πόθεν ἔρχεται.~")]],
    ),
    # The copula is there, as a participle, so this is no clause that has left it out.
    "a copula that is a participle": (
        "Ἦλθεν ὁ Ἰησοῦς, αὐτὸς ὢν ἄνθρωπος.",
        wg("ClCl", "v:1", phrase(2, 3, role="s"), wg("S-VC-P", "s:4", "vc:5", "p:6")),
        [[("1:1-6", None, "Ἦλθεν* ὁ Ἰησοῦς, αὐτὸς ὢν+ ἄνθρωπος.")]],
    ),
    "an answer before a colon": (
        "Ναί, Πάτερ· ἐγὼ οἶδα.",
        wg("ClCl2", wg("ClCl", "aux:1", "aux:2"), wg("S-V", "s:3", "v:4")),
        [[("1:1-2", None, "Ναί, Πάτερ·"), ("1:3-4", None, "ἐγὼ οἶδα.*")]],
    ),
    "speech after I say to you, one person": (
        "Ἀμὴν ἀμὴν λέγω σοι, οὐκ ἔρχεται.",
        wg(
            "ClCl",
            wg("AdvpAdvp", 1, 2, role="adv", cls="advp"),
            "v:3",
            "io:4",
            wg("ADV-V", "adv:5", "v:6", role="o"),
        ),
        [
            [("1:1-4", None, "Ἀμὴν ἀμὴν λέγω* σοι,")],
            [("1:5-6", None, "οὐκ ἔρχεται.*")],
        ],
    ),
    # "To you" brings in speech after "I say" only.
    "what he says to you": (
        "Ὃ λέγει ὑμῖν, ποιήσατε.",
        wg("O-V", nominalized("o:1", "v:2", "io:3", role="o"), "v:4"),
        [[("1:1-4", None, "Ὃ λέγει~ ὑμῖν, ποιήσατε.*")]],
    ),
    # Two things that he says, joined by "and": the second capital opens no new speech.
    "a second quotation after and": (
        "Λέγει ὅτι Ἦλθεν καὶ Ὅτι ὑπάγει.",
        wg(
            "V-O",
            "v:1",
            wg(
                "CLaCL",
                wg("that-VP", 2, wg("V", "v:3")),
                group(4, wg("that-VP", 5, wg("V", "v:6"))),
                role="o",
            ),
        ),
        [
            [
                ("1:1-1", None, "Λέγει*"),
                ("1:2-3", 1, ">ὅτι Ἦλθεν^"),
                ("1:4-6", 1, "καὶ >Ὅτι ὑπάγει.^"),
            ]
        ],
    ),
    # It is the subject of the dependent verb alone.
    "a relative word before the link": (
        "Ἅτινα ἐὰν γράφηται, οἶδα.",
        wg("ClCl2", wg("sub-CL", 2, wg("S-V", "s:1", "v:3"), role="adv"), "v:4"),
        [[("1:1-3", 2, "Ἅτινα >ἐὰν γράφηται,^"), ("1:4-4", None, "οἶδα.*")]],
    ),
    "a subject after the link": (
        "Οἶδα ὅτι ὁ Ἰησοῦς ἔρχεται.",
        wg("V-O", "v:1", wg("that-VP", 2, wg("S-V", phrase(3, 4, role="s"), "v:5"), role="o")),
        [[("1:1-1", None, "Οἶδα*"), ("1:2-5", 1, ">ὅτι ὁ Ἰησοῦς ἔρχεται.^")]],
    ),
    # γάρ in second place shows where the next clause begins.
    "a participle before a clause with for": (
        "Ἦλθεν ὁ Ἰησοῦς, ἰδὼν αὐτόν· οὗτος γὰρ εἶδεν.",
        wg(
            "ClCl",
            "v:1",
            phrase(2, 3, role="s"),
            wg("V-O", "v:4", "o:5", role="adv"),
            wg("sub-CL", "/conj:7", wg("S-V", "s:6", "v:8"), role="adv"),
        ),
        [
            [
                ("1:1-5", None, "Ἦλθεν* ὁ Ἰησοῦς, ἰδὼν+ αὐτόν·"),
                ("1:6-8", None, "οὗτος γὰρ εἶδεν.*"),
            ]
        ],
    ),
    # The tree joins "also" to both clauses at once. It goes with the one where it stands.
    "a word that the tree joins to two clauses": (
        "Ἄρτι καὶ ὁ Ἰησοῦς ἔρχεται, ἐγὼ δὲ ὑπάγω.",
        wg(
            "Conj-CL",
            2,
            wg(
                "ClCl",
                wg("ADV-S-V", "adv:1", phrase(3, 4, role="s"), "v:5"),
                group(7, wg("S-V", "s:6", "v:8")),
            ),
        ),
        [
            [
                ("1:1-5", None, "Ἄρτι καὶ ὁ Ἰησοῦς ἔρχεται,*"),
                ("1:6-8", None, "ἐγὼ δὲ ὑπάγω.*"),
            ]
        ],
    ),
    # He sent him, the Son: the words after the dependent clause go with the main verb.
    "an apposition after a dependent clause": (
        "Ἀπέστειλεν αὐτόν ἵνα κρίνῃ, τὸν Υἱόν.",
        wg(
            "ClCl",
            wg("ClCl", "v:1", "o:2", wg("sub-CL", 3, wg("V", "v:4"), role="adv")),
            phrase(5, 6),
        ),
        [
            [
                ("1:1-2,1:5-6", None, "Ἀπέστειλεν* αὐτόν τὸν Υἱόν."),
                ("1:3-4", 1, ">ἵνα κρίνῃ,^"),
            ]
        ],
    ),
    # They had come to draw water: that is no part of what they asked.
    "a participle after the speech": (
        "Ἠρώτησαν αὐτόν λέγοντες Τίς ἔρχεται; ἐλθόντες ἀντλῆσαι.",
        wg(
            "V-O-ADV-ADV",
            "v:1",
            "o:2",
            wg("ClCl", "v:3", wg("S-V", "s:4", "v:5", role="o"), role="adv"),
            wg("V-ADV", "v:6", wg("V", "v:7", role="adv"), role="adv"),
        ),
        [
            [("1:1-3,1:6-7", None, "Ἠρώτησαν* αὐτόν λέγοντες+ ἐλθόντες+ ἀντλῆσαι.=")],
            [("1:4-5", None, "Τίς ἔρχεται;*")],
        ],
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_a_tree_becomes_sentences_and_clauses(tmp_path, name):
    text, tree, sentences = CASES[name]
    found = extract(tmp_path, book_xml(([((1, 1), 1, text)], tree)), nestle(((1, 1), text)))
    assert found == expected(*sentences)


# By the ids of the sentences that a tree, or a list of trees, holds.
TREES_OF_JOHN = {
    "2:9:1": wg(
        "Conj-CL",
        2,
        wg(
            "ClCl2",
            wg(
                "sub-CL",
                1,
                wg(
                    "CLaCL",
                    wg(
                        "V-S-O",
                        "v:3",
                        phrase(4, 5, role="s"),
                        phrase(
                            phrase(6, 7),
                            nominalized("p:8", "vc:9", rule="P-VC"),
                            rule="Np-Appos",
                            role="o",
                        ),
                    ),
                    group(
                        10,
                        wg(
                            "CLaCL",
                            wg("ClCl", "adv:11", "v:12", wg("P-VC", "p:13", "vc:14", role="o")),
                            group(
                                16,
                                wg(
                                    "V-S",
                                    "v:18",
                                    phrase(
                                        phrase(15, 17),
                                        wg(
                                            "DetCL",
                                            19,
                                            nominalized(
                                                "v:20", phrase(21, 22, role="o"), rule="V-O"
                                            ),
                                        ),
                                        rule="Np-Appos",
                                        role="s",
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            wg("V-O-S", "v:23", phrase(24, 25, role="o"), phrase(26, 27, role="s")),
            group(28, wg("ClCl", "v:29", "io:30")),
        ),
    ),
    "4:1:1": wg(
        "Conj-CL",
        2,
        wg(
            "ClCl2",
            wg(
                "sub-CL",
                1,
                wg(
                    "ClCl",
                    "v:3",
                    phrase(4, 5, role="s"),
                    wg(
                        "that-VP",
                        6,
                        wg(
                            "ClCl",
                            "v:7",
                            phrase(8, 9, role="s"),
                            wg(
                                "that-VP",
                                10,
                                wg(
                                    "ClCl",
                                    wg(
                                        "S-O-V",
                                        "s:11",
                                        phrase(12, 13, role="o"),
                                        wg("Conj2VP", 14, group(15, 16), cls="vp", role="v"),
                                    ),
                                    group(17, "s:18"),
                                    wg(
                                        "sub-CL",
                                        19,
                                        wg(
                                            "CLaCL",
                                            wg(
                                                "S-ADV-V",
                                                phrase(20, 21, role="s"),
                                                "adv:22",
                                                "v:23",
                                            ),
                                            group(24, phrase(25, 26, 27, role="s")),
                                        ),
                                    ),
                                ),
                                role="o",
                            ),
                        ),
                        role="o",
                    ),
                ),
            ),
            wg("V-O", "v:28", phrase(29, 30, role="o")),
            group(
                31,
                wg(
                    "V-ADV-ADV",
                    "v:32",
                    "adv:33",
                    phrase(34, 35, 36, rule="PrepNp", cls="pp", role="adv"),
                ),
            ),
        ),
    ),
    "6:46:1": wg(
        "AdvpCL",
        1,
        wg(
            "that-VP",
            2,
            wg(
                "ClCl",
                phrase(3, 4, role="o"),
                "v:5",
                "s:6",
                wg(
                    "sub-CL",
                    7,
                    wg(
                        "PtclCL",
                        8,
                        wg(
                            "ClCl2",
                            wg(
                                "DetCL",
                                9,
                                nominalized(
                                    "vc:10",
                                    phrase(11, 12, 13, rule="PrepNp", cls="pp", role="p"),
                                    rule="VC-P",
                                ),
                                role="aux",
                            ),
                            "s:14",
                            "v:15",
                            phrase(16, 17, role="o"),
                        ),
                    ),
                    role="adv",
                ),
            ),
        ),
    ),
    "7:29:1": group(
        wg(
            "ClCl",
            "s:1",
            "v:2",
            "o:3",
            wg(
                "sub-CL",
                4,
                wg("P-VC", phrase(5, 6, rule="PrepNp", cls="pp", role="p"), "vc:7"),
                role="adv",
            ),
        ),
        wg("S-O-V", "s:8", "o:9", "v:10"),
        rule="ClCl",
    ),
    "9:31:1": wg(
        "CLaCL",
        wg(
            "ClCl",
            "v:1",
            wg(
                "that-VP",
                2,
                wg("S-O-ADV-V", phrase(3, 4, role="s"), "o:5", "adv:6", "v:7"),
                role="o",
            ),
        ),
        group(
            8,
            wg(
                "ClCl2",
                wg(
                    "sub-CL",
                    9,
                    wg(
                        "CLaCL",
                        wg("S-P-VC", "s:10", "p:11", "vc:12"),
                        group(13, wg("O-V", phrase(14, 15, 16, role="o"), "v:17")),
                    ),
                    role="adv",
                ),
                "o:18",
                "v:19",
            ),
        ),
    ),
    "14:19:1": wg(
        "Conj-CL",
        3,
        wg(
            "ClCl",
            wg(
                "ADV-S-O-ADV-V",
                phrase(1, 2, cls="advp", role="adv"),
                phrase(4, 5, role="s"),
                "o:6",
                "adv:7",
                "v:8",
            ),
            group(10, wg("S-V-O", "s:9", "v:11", "o:12")),
            wg(
                "sub-CL",
                13,
                group(
                    wg("S-V", "s:14", "v:15"),
                    wg("S-V", phrase(16, 17, role="s"), "v:18"),
                    rule="ClCl",
                ),
            ),
        ),
    ),
    "16:17:1 16:17:9 16:17:15": wg(
        "Conj-CL",
        2,
        wg(
            "ClCl",
            "v:1",
            phrase(3, 4, 5, 6, rule="PrepNp", cls="pp", role="s"),
            phrase(7, 8, rule="PrepNp", cls="pp", role="adv"),
            wg(
                "ClCl",
                "p:9",
                "vc:10",
                phrase(
                    11, nominalized("o:12", "v:13", "io:14", rule="O-V-IO"), rule="NP-CL", role="s"
                ),
                wg(
                    "Conj3CL",
                    wg("CLaCL", "adv:15", group(16, wg("ADV-V-O", "adv:17", "v:18", "o:19"))),
                    group(
                        20,
                        wg(
                            "CLaCL",
                            wg("ADV-ADV", "adv:21", "adv:22"),
                            group(23, wg("V-O", "v:24", "o:25")),
                        ),
                    ),
                    group(
                        26,
                        wg(
                            "sub-CL",
                            27,
                            wg(
                                "V-ADV",
                                "v:28",
                                phrase(29, 30, 31, rule="PrepNp", cls="pp", role="adv"),
                            ),
                        ),
                    ),
                    role="o",
                ),
                role="o",
            ),
        ),
    ),
    # Two sentences of upstream, because the verse has to begin with its first word.
    "14:30:1 14:30:12": [
        wg(
            "ClCl",
            "adv:1",
            "o:2",
            "v:3",
            phrase(4, 5, rule="PrepNp", cls="pp", role="adv"),
            wg("sub-CL", 7, wg("V-S", "v:6", phrase(8, 9, 10, 11, role="s")), role="adv"),
        ),
        wg(
            "Conj-CL",
            12,
            wg(
                "CLaCL",
                wg(
                    "ADV-ADV-V-O",
                    phrase(13, 14, rule="PrepNp", cls="pp", role="adv"),
                    "adv:15",
                    "v:16",
                    "o:17",
                ),
                group(
                    18,
                    wg(
                        "sub-CL",
                        19,
                        wg(
                            "ClCl",
                            "v:20",
                            phrase(21, 22, role="s"),
                            wg(
                                "that-VP",
                                23,
                                wg(
                                    "CLaCL",
                                    wg("V-O", "v:24", phrase(25, 26, role="o")),
                                    group(
                                        27,
                                        wg(
                                            "ClCl2",
                                            wg(
                                                "sub-CL",
                                                28,
                                                wg(
                                                    "V-IO-S",
                                                    "v:29",
                                                    "io:30",
                                                    phrase(31, 32, role="s"),
                                                ),
                                                role="adv",
                                            ),
                                            "adv:33",
                                            "v:34",
                                        ),
                                    ),
                                ),
                                role="o",
                            ),
                        ),
                    ),
                ),
            ),
        ),
    ],
}


# Upstream's own trees of these sentences, the insides of plain phrases left out. The sense and
# not the shape decides here: other sentences have a tree of the same shape and are read otherwise.
@pytest.mark.parametrize("names", TREES_OF_JOHN)
def test_a_tree_of_john_that_misleads_is_read_as_by_hand(tmp_path, names):
    chapter = int(names.split(":")[0])
    wanted = {
        place: [str(number), *cells]
        for number, name in enumerate(names.split(" "), 1)
        for place, cells in rows(SENTENCES[name]).items()
    }
    text = gospel()
    words = [((chapter, *place), text[chapter, *place]) for place in sorted(wanted)]
    trees = TREES_OF_JOHN[names]
    trees = trees if isinstance(trees, list) else [trees]
    parts = [f"<sentence>{tree_xml(tree, words)}</sentence>" for tree in trees]
    lines = [
        f"John {c}:{v}\t{w}\t{code}\t{code}\t0\t{lemma}\t{w}\t"
        for (c, v, _), (w, code, lemma) in words
    ]
    found = extract(
        tmp_path, f"<book>{''.join(parts)}</book>", "\n".join([NESTLE_HEADER, *lines, ""])
    )
    assert found == [[str(chapter), *map(str, place), *wanted[place]] for place in sorted(wanted)]


@pytest.mark.parametrize("word", SUBORDINATING)
def test_a_subordinating_conjunction_opens_a_dependent_clause(tmp_path, word):
    text = f"Ἦλθεν {word} σωθῇ."
    tree = wg("ClCl", "v:1", wg("sub-CL", "/conj:2", wg("V", "v:3"), role="adv"))
    found = extract(tmp_path, book_xml(([((1, 1), 1, text)], tree)), nestle(((1, 1), text)))
    assert found == expected([("1:1-1", None, "Ἦλθεν*"), ("1:2-3", 1, f">{word} σωθῇ.^")])


# The tree calls these subordinate as well, γάρ 39 times.
@pytest.mark.parametrize("word", ["γὰρ", "οὖν", "δὲ", "καὶ", "ἀλλ’", "μέντοι", "καίτοιγε"])
def test_a_coordinating_conjunction_never_does(tmp_path, word):
    # γάρ, οὖν, δέ and μέντοι never stand first.
    first = word in ("καὶ", "ἀλλ’", "καίτοιγε")
    second = f"{word} εἶδεν.*" if first else f"εἶδεν* {word}."
    text = f"Ἦλθεν, {second.replace('*', '')}"
    conj, verb = (2, 3) if first else (3, 2)
    tree = wg("ClCl", "v:1", wg("sub-CL", f"/conj:{conj}", wg("V", f"v:{verb}"), role="adv"))
    found = extract(tmp_path, book_xml(([((1, 1), 1, text)], tree)), nestle(((1, 1), text)))
    assert found == expected([("1:1-1", None, "Ἦλθεν,*"), ("1:2-3", None, second)])


TWO_VERSES = [((1, 1), 1, "Ἦλθεν ὁ Ἰησοῦς,"), ((1, 2), 1, "ἵνα σωθῇ.")]
OVER_VERSES = wg("ClCl", "v:1", phrase(2, 3, role="s"), wg("sub-CL", 4, wg("V", "v:5"), role="adv"))
SMALL = {
    "trees": book_xml(
        (TWO_VERSES, OVER_VERSES),
        # The second sentence of a verse, and the first of the next chapter.
        ([((1, 2), 3, "Εἶδεν αὐτόν.")], wg("V-O", "v:1", "o:2")),
        ([((2, 1), 1, "Ἐπίστευσεν.")], wg("V", "v:1")),
    ),
    "words": nestle(
        ((1, 1), "Ἦλθεν ὁ Ἰησοῦς,"), ((1, 2), "ἵνα σωθῇ. Εἶδεν αὐτόν."), ((2, 1), "Ἐπίστευσεν.")
    ),
}
SMALL_ROWS = [
    ["1", "1", "1", "1", "1", "", "main"],
    ["1", "1", "2", "1", "1", "", ""],
    ["1", "1", "3", "1", "1", "", ""],
    ["1", "2", "1", "1", "2", "1", "link"],
    ["1", "2", "2", "1", "2", "1", "verb"],
    ["1", "2", "3", "2", "1", "", "main"],
    ["1", "2", "4", "2", "1", "", ""],
    # The numbers of the sentences run on through the Gospel.
    ["2", "1", "1", "3", "1", "", "main"],
]


def test_sentences_are_numbered_through_verses_and_chapters(tmp_path):
    assert extract(tmp_path, **SMALL) == SMALL_ROWS


def test_two_extracts_give_the_same_bytes(tmp_path):
    extract(tmp_path, **SMALL)
    first = (tmp_path / SOURCES / "syntax.tsv").read_bytes()
    extract(tmp_path, **SMALL)
    assert (tmp_path / SOURCES / "syntax.tsv").read_bytes() == first


def test_accents_case_and_punctuation_may_differ(tmp_path):
    # Upstream has Ἠ for Ἡ in 15 places, and its punctuation stands apart from the word.
    words = SMALL["words"].replace("Ἦλθεν", "ἠλθὲν").replace("Ἰησοῦς,", "(ἸΗΣΟΥΣ·")
    assert extract(tmp_path, SMALL["trees"], words) == SMALL_ROWS


def test_the_trees_come_from_the_pinned_commit(tmp_path):
    urls = []
    main(tmp_path, lambda url: urls.append(url) or upstream_file(url))
    assert [url for url in urls if "macula-greek" in url] == [
        f"https://raw.githubusercontent.com/Clear-Bible/macula-greek/{COMMIT}/Nestle1904/lowfat/04-john.xml"
    ]


# Refusals


def without(text, pattern):
    changed, count = re.subn(pattern, "", text, count=1)
    assert count == 1
    return changed


REFUSALS = {
    "another word": (SMALL["trees"].replace("αὐτόν", "αὐτήν"), SMALL["words"], "1:2"),
    "a word without its text": (
        SMALL["trees"].replace(">αὐτόν</w>", "></w>"),
        SMALL["words"],
        "1:2",
    ),
    "a word less in the trees": (
        without(SMALL["trees"], r'<w [^>]*ref="JHN 1:1!3".*?</w>'),
        SMALL["words"],
        "1:1",
    ),
    "a word less in the text": (
        SMALL["trees"],
        without(SMALL["words"], r"John 1:2\tαὐτόν.*\n"),
        "1:2",
    ),
    "a verse less in the trees": (
        without(SMALL["trees"], r"<sentence>(?:(?!<sentence>).)*Ἐπίστευσεν.*?</sentence>"),
        SMALL["words"],
        "2:1",
    ),
    "a verse less in the text": (
        SMALL["trees"],
        without(SMALL["words"], r"John 2:1\t.*\n"),
        "2:1",
    ),
    "a word twice in the trees": (
        re.sub(r'(<w [^>]*ref="JHN 2:1!1".*?</w>)', r"\1\1", SMALL["trees"]),
        SMALL["words"],
        "2:1",
    ),
    "words in another order": (
        SMALL["trees"]
        .replace("1:1!2", "1:1!x")
        .replace("1:1!3", "1:1!2")
        .replace("1:1!x", "1:1!3"),
        SMALL["words"],
        "1:1",
    ),
}


@pytest.fixture
def old(tmp_path):
    """A root with extracts of an earlier run, and what they hold."""
    folder = tmp_path / SOURCES
    folder.mkdir(parents=True)
    for name in (
        "nestle1904.tsv",
        "sblgnt.tsv",
        "bsb.tsv",
        "bsb-links.json",
        "ubg.tsv",
        "syntax.tsv",
    ):
        (folder / name).write_text("old\n", encoding="utf-8")
    return tmp_path


def held(root):
    return {p.name: p.read_bytes() for p in (root / SOURCES).iterdir()}


@pytest.mark.parametrize("reason", REFUSALS)
def test_trees_of_another_text_are_refused(old, reason):
    trees, words, place = REFUSALS[reason]
    before = held(old)
    with pytest.raises(ValueError, match=rf"(?<!\d){place}(?!\d)"):
        extract(old, trees, words)
    assert held(old) == before


def one_verse(place, words):
    """The upstream files of a Gospel of one verse, its words under one node of the tree."""
    numbered = [((*place, n), word) for n, word in enumerate(words, 1)]
    tree = tree_xml(wg("ClCl", *range(1, len(words) + 1)), numbered)
    verse = f"John {place[0]}:{place[1]}"
    lines = [f"{verse}\t{w}\t{code}\t{code}\t0\t{lemma}\t{w}\t" for w, code, lemma in words]
    return f"<book><sentence>{tree}</sentence></book>", "\n".join([NESTLE_HEADER, *lines, ""])


# The trees mislead at a word of these verses, and only a correction by place can mend that. Where
# both sources have lost a word before it, they still agree with each other, but the correction
# would fall on the next word.
@pytest.mark.parametrize("place", [(6, 46), (15, 6), (16, 17)])
def test_a_correction_of_a_word_that_has_moved_is_refused(old, place):
    words = [word for at, word in gospel().items() if at[:2] == place]
    before = held(old)
    with pytest.raises(ValueError, match=rf"(?<!\d){place[0]}:{place[1]}(?!\d)"):
        extract(old, *one_verse(place, words[1:]))
    assert held(old) == before
    # The verse as it stands is read.
    assert len(extract(old, *one_verse(place, words))) == len(words)


@pytest.mark.parametrize("trees", ["", "not XML", SMALL["trees"][:-20], "<book>&unknown;</book>"])
def test_broken_xml_is_refused(old, trees):
    before = held(old)
    with pytest.raises((ValueError, ParseError)):
        extract(old, trees, SMALL["words"])
    assert held(old) == before


# What must hold for any extract


def finite(code):
    return re.match(r"V-2?[A-Z]{2}[ISMO]", code) is not None


def assert_consistent(found, words):
    """The rows cover the words, (chapter, verse, n) to code, and agree with one another."""
    assert [tuple(map(int, row[:3])) for row in found] == list(words)
    sentences, clauses = {}, {}
    for *place, sentence, clause, parent, role in found:
        place = tuple(map(int, place))
        sentences.setdefault(int(sentence), {}).setdefault(int(clause), []).append((place, role))
        # A clause hangs on one clause only, whichever of its words is asked.
        assert clauses.setdefault((int(sentence), int(clause)), parent) == parent, place
        assert role in ("main", "verb", "link", "relative", "pointer", ""), place
        assert finite(words[place]) == (role in ("main", "verb", "relative", "pointer")), place
    # Both numbers count from 1 in the order of first words.
    assert list(sentences) == list(range(1, len(sentences) + 1))
    for number, inside in sentences.items():
        assert list(inside) == list(range(1, len(inside) + 1)), number
        parents = {n: clauses[number, n] for n in inside}
        assert "" in parents.values(), number
        linked = set()
        for n, held_words in inside.items():
            links = [place for place, role in held_words if role == "link"]
            assert len(links) <= 1, held_words
            # A clause is dependent when it hangs on another one or opens with a link.
            unlike = "main" if parents[n] or links else "verb"
            roles = [role for _, role in held_words]
            assert unlike not in roles, held_words
            # A word points only beside a verb that carries the clause.
            assert "pointer" not in roles or "main" in roles, held_words
            if links:
                linked.add(parents[n])
            elif parents[n]:
                # Without a link of its own it goes on under an earlier one.
                assert parents[n] in linked, held_words
            seen, at = set(), n
            while parents[at]:
                assert at not in seen, number
                seen.add(at)
                at = int(parents[at])
                assert at in parents, number


SMALL_WORDS = {
    (1, 1, 1): "V-2AAI-3S",
    (1, 1, 2): "T-NSM",
    (1, 1, 3): "N-NSM",
    (1, 2, 1): "CONJ",
    (1, 2, 2): "V-APS-3S",
    (1, 2, 3): "V-2AAI-3S",
    (1, 2, 4): "P-ASM",
    (2, 1, 1): "V-AAI-3S",
}


@st.composite
def broken_trees(draw):
    # The declaration of the encoding stays: the bytes are decoded before the trees are read.
    declaration, book, text = SMALL["trees"].partition("<book")
    text = book + text
    for _ in range(draw(st.integers(1, 3))):
        kind = draw(st.sampled_from(["characters", "attribute", "element", "swap"]))
        if kind == "characters":
            at = draw(st.integers(0, len(text)))
            cut = draw(st.integers(0, 3))
            hostile = st.sampled_from(["<", ">", "&", '"', "&x;", "]]>", "<!--", "\x00", "\u0301"])
            extra = draw(hostile | st.text(max_size=3))
            extra = extra.encode("utf-8", "ignore").decode("utf-8")
            text = text[:at] + extra + text[at + cut :]
        elif kind == "attribute" and (found := re.findall(r' [\w:]+="[^"]*"', text)):
            # Without the attribute, or with the value of another one.
            one, other = draw(st.sampled_from(found)), draw(st.sampled_from(found))
            name = one.split("=")[0]
            text = text.replace(
                one, draw(st.sampled_from(["", f"{name}={other.split('=')[1]}"])), 1
            )
        elif kind == "element" and (found := re.findall(r"<w .*?</w>|</?wg[^>]*>", text)):
            one = draw(st.sampled_from(found))
            text = text.replace(one, draw(st.sampled_from(["", one * 2])), 1)
        elif kind == "swap" and len(found := re.findall(r"<w .*?</w>", text)) > 1:
            one, other = draw(st.sampled_from(found)), draw(st.sampled_from(found))
            text = text.replace(one, "\0", 1).replace(other, one, 1).replace("\0", other)
    return declaration + text


@pytest.fixture(scope="session")
def fuzzed(tmp_path_factory):
    return tmp_path_factory.mktemp("fuzzed")


@pytest.mark.fuzz
@given(trees=broken_trees())
@example(trees=SMALL["trees"])
@example(trees=SMALL["trees"].replace(' ref="JHN 1:1!1"', ""))
@example(trees=SMALL["trees"].replace("JHN 1:1!1", "JHN 1:1"))
@example(trees=SMALL["trees"].replace(' lemma="ἵνα"', ""))
@example(trees=re.sub(r"</?wg[^>]*>", "", SMALL["trees"]))
def test_any_trees_are_read_faithfully_or_refused(fuzzed, trees):
    folder = fuzzed / SOURCES
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "syntax.tsv").write_text("old\n", encoding="utf-8")
    before = held(fuzzed)
    try:
        found = extract(fuzzed, trees, SMALL["words"])
    except (ValueError, ParseError):
        assert held(fuzzed) == before
        return
    # Every word is there once, and the clauses hold together, whatever the tree says.
    assert_consistent(found, SMALL_WORDS)
    # σωθῇ. and Εἶδεν: a full stop stands between them.
    assert found[4][3] != found[5][3]


# The committed extract, against the Greek text alone


def gospel():
    """Every word of John in order: place to (text, code, lemma)."""
    text = (ROOT / SOURCES / "nestle1904.tsv").read_text(encoding="utf-8")
    words, last, n = {}, None, 0
    for line in text.removesuffix("\n").split("\n")[1:]:
        cells = line.split("\t")
        verse = tuple(map(int, cells[0].removeprefix("John ").split(":")))
        n = n + 1 if verse == last else 1
        last = verse
        words[*verse, n] = (cells[1], cells[2], cells[5])
    return words


def committed():
    """The committed rows by place: (sentence, clause, parent, role)."""
    return {tuple(map(int, row[:3])): tuple(row[3:]) for row in read_rows(ROOT)}


def test_the_clauses_of_john_hold_together():
    assert_consistent(read_rows(ROOT), {place: code for place, (_, code, _) in gospel().items()})


ALWAYS = {"ὅτι", "ἵνα", "ὥστε", "ἐάν", "εἰ", "ὅτε", "ὅταν", "καθώς", "ὡς", "ἕως", "ὥσπερ"}
ALWAYS |= {"ἐπεί", "πρίν", "ὅπως", "κἄν"}
# Read one by one. Before a noun or a number: "as of an only one", "about the tenth hour".
NOT_LINKS = {(1, 14, 16), (1, 32, 10), (1, 39, 21), (4, 6, 21), (6, 10, 21), (6, 19, 3)}
NOT_LINKS |= {(7, 10, 17), (11, 18, 7), (19, 14, 8), (19, 39, 17), (21, 8, 16)}
# "Like the branch, and it withers": the verb after καί is not that of ὡς.
NOT_LINKS |= {(15, 6, 9)}
# No finite verb of its own: "except one", "otherwise", "as we". In 10:10 the verb is that of ἵνα.
NOT_LINKS |= {(3, 13, 7), (6, 22, 17), (6, 46, 7), (10, 10, 5), (13, 10, 9), (14, 2, 10)}
NOT_LINKS |= {(14, 6, 19), (14, 11, 13), (17, 11, 31), (17, 12, 22), (17, 21, 5), (17, 22, 12)}
NOT_LINKS |= {(18, 23, 11), (19, 15, 22)}
# "Up to": ἕως ἄνω, ἕως ἄρτι, ἕως πότε, ἕως τῶν ἐσχάτων.
NOT_LINKS |= {(2, 7, 12), (2, 10, 21), (5, 17, 8), (8, 9, 16), (10, 24, 9), (16, 24, 1)}
# "Whatever": ὃ ἐάν.
NOT_LINKS |= {(15, 7, 13)}
# ἄν that stands for ἐάν.
IF = {(5, 19, 20), (13, 20, 7), (16, 23, 14), (20, 23, 1), (20, 23, 8)}


def test_the_links_of_john_are_its_subordinating_conjunctions():
    words = gospel()
    assert NOT_LINKS <= {place for place, (_, _, lemma) in words.items() if lemma in ALWAYS}
    assert {words[place][2] for place in IF} == {"ἄν"}
    links = {place for place, (_, _, lemma) in words.items() if lemma in ALWAYS} - NOT_LINKS | IF
    assert {place for place, row in committed().items() if row[3] == "link"} == links
    # Such words stand in a clause that has a verb, not in a line of their own.
    verbs = {row[:2] for row in committed().values() if row[3] in ("main", "verb")}
    assert [place for place in sorted(NOT_LINKS) if committed()[place][:2] not in verbs] == []


def test_a_postpositive_of_john_stays_in_the_clause_where_it_stands():
    words, rows = gospel(), committed()
    places = sorted(words)
    apart = [
        place
        for before, place in zip(places, places[1:])
        if words[place][2] in {"δέ", "γάρ", "οὖν", "μέν", "μέντοι", "τε"}
        and rows[before][:2] != rows[place][:2]
    ]
    assert apart == []


def test_a_full_stop_of_john_ends_a_sentence():
    words, held_words = gospel(), {}
    for place, row in committed().items():
        held_words.setdefault(row[0], []).append(place)
    inside = [
        place for places_ in held_words.values() for place in places_[:-1] if "." in words[place][0]
    ]
    assert inside == []


def test_what_follows_a_full_stop_of_john_is_a_new_sentence():
    # Also where the stop ends a speech: "We have seen the Lord." and then "But he said to them".
    words, rows_ = gospel(), committed()
    order, seen, wrong = list(words), set(), []
    for before, place in zip(order, order[1:]):
        seen.add(rows_[before][0])
        if "." in words[before][0] and rows_[place][0] in seen:
            wrong.append(place)
    assert wrong == []


POINTING = {"ιδου", "ιδε", "δευτε", "δευρο"}
# "Look, he speaks openly": read one by one, beside a verb that carries the clause.
POINTERS = {(3, 26, 20), (4, 29, 1), (4, 35, 12), (5, 14, 13), (7, 26, 2), (11, 3, 9), (12, 15, 5)}
POINTERS |= {(12, 19, 12), (16, 29, 5), (16, 32, 1), (18, 21, 10), (19, 4, 10), (21, 12, 5)}
# "Look, the Lamb of God", "go and look", "Lazarus, come out": nothing else carries the clause.
NOT_POINTERS = {(1, 29, 11), (1, 36, 7), (1, 46, 17), (1, 47, 12), (7, 52, 14), (11, 34, 11)}
NOT_POINTERS |= {(11, 36, 5), (11, 43, 8), (19, 5, 17), (19, 14, 14), (19, 26, 16), (19, 27, 5)}
NOT_POINTERS |= {(20, 27, 11)}


def letters(text):
    plain = unicodedata.normalize("NFD", text)
    return "".join(c for c in plain if c.isalpha()).casefold()


def test_a_pointing_word_of_john_carries_a_clause_only_alone():
    rows_ = committed()
    pointing = {place for place, word in gospel().items() if letters(word[0]) in POINTING}
    assert pointing == POINTERS | NOT_POINTERS
    assert {place for place, row in rows_.items() if row[3] == "pointer"} == POINTERS
    assert {rows_[place][3] for place in NOT_POINTERS} == {"main"}
    # And the rule itself, from the other verbs of the clause.
    carried = {
        row[:2] for place, row in rows_.items() if row[3] == "main" and place not in pointing
    }
    assert {place for place in pointing if rows_[place][:2] in carried} == POINTERS


SAYING = {"λέγω", "ἀποκρίνομαι", "ἐρωτάω", "ἐπερωτάω", "κράζω", "κραυγάζω", "φημί"}
# A translation of a name in brackets: "which is said, Teacher".
GLOSSES = {(1, 38, 21), (20, 16, 13)}


# Speeches that open with a noun or an adjective, read one by one.
OPENED_BY_A_NOUN = {(2, 3, 11), (2, 10, 4), (2, 20, 5), (4, 13, 6), (5, 10, 7), (6, 7, 5)}
OPENED_BY_A_NOUN |= {(6, 60, 9), (7, 20, 4), (7, 21, 6), (8, 33, 4), (8, 57, 7), (9, 15, 14)}
OPENED_BY_A_NOUN |= {(10, 20, 6), (10, 32, 5), (10, 34, 15), (10, 36, 16), (11, 11, 8)}
OPENED_BY_A_NOUN |= {(11, 14, 8), (11, 43, 7), (12, 29, 13), (16, 17, 15), (16, 19, 17)}
OPENED_BY_A_NOUN |= {(18, 5, 3), (18, 7, 10), (19, 21, 19), (20, 16, 4), (20, 19, 34)}
OPENED_BY_A_NOUN |= {(20, 21, 7), (20, 26, 28), (21, 15, 10), (21, 16, 5), (21, 17, 5)}
# οὐδείς has the code of an adjective: "Οὐδείς, Κύριε."
OPENED_BY_A_NOUN |= {(8, 11, 4)}


# A comma stands between the verb of saying and the speech, or there is no such verb: a voice from
# heaven, and Scripture after "that it might be fulfilled".
OTHER_SPEECHES = {(7, 51, 1), (12, 28, 12), (13, 18, 15), (19, 24, 18)}


def speeches(words):
    """Where a speech begins after a verb of saying, by the capital letter of the edition.

    The edition writes a capital there, mostly without a mark before it. In a few places, five of
    them in 8:1-11, a comma or a colon stands right before the capital. Names and words such as
    Θεός have a capital everywhere, so nouns and adjectives are left out, except a vocative. After
    ὅτι the speech is a dependent clause.
    """
    found, said, paused, before = [], False, False, None
    for place, (text, code, lemma) in words.items():
        capital = text[0].isupper() and lemma[0].islower()
        capital = capital and (code.startswith("N-V") or not code.startswith(("N-", "A-")))
        if capital and said and before != "ὅτι" and place not in GLOSSES:
            found.append(place)
        if capital or paused:
            said = False
        if text.startswith("("):
            said = False
        said = said or lemma in SAYING
        if text[-1] in ".;)—":
            said = False
        # A comma or a colon ends the wait, unless the speech is the very next word.
        paused = text[-1] in ",·"
        before = lemma
    return found


def test_every_speech_of_john_is_a_sentence_of_its_own():
    words = gospel()
    found = speeches(words)
    assert len(found) > 300
    after_a_mark = {(8, 4, 3), (8, 7, 10), (8, 10, 13), (8, 11, 11), (18, 36, 3), (20, 16, 10)}
    assert after_a_mark <= set(found)
    assert all(words[place][0][0].isupper() for place in OPENED_BY_A_NOUN)
    found = sorted({*found, *OPENED_BY_A_NOUN, *OTHER_SPEECHES})
    firsts, seen = set(), set()
    for place, row in committed().items():
        if row[0] not in seen:
            firsts.add(place)
            seen.add(row[0])
    assert [place for place in found if place not in firsts] == []
    # "I say to you" without ὅτι: the edition has a comma there and no capital.
    order = list(words)
    after = [
        order[i + 1]
        for i in range(1, len(order))
        if words[order[i]][0] in ("ὑμῖν,", "σοι,") and words[order[i - 1]][0] == "λέγω"
    ]
    assert len(after) == 20
    assert [place for place in after if place not in firsts] == []


def test_no_sentence_of_john_begins_in_the_middle_of_a_clause():
    words = gospel()
    order, seen, wrong = list(words), set(), []
    rows_ = committed()
    for i, place in enumerate(order):
        if rows_[place][0] in seen:
            continue
        seen.add(rows_[place][0])
        if (
            i
            and words[order[i - 1]][0][-1] not in ",.·;)—"
            and not words[place][0].lstrip("(—")[0].isupper()
        ):
            wrong.append(place)
    assert wrong == []


# Every sentence that may be without a main verb, read one by one: a copula or a verb left out,
# an answer or a greeting of a word or two, a dependent clause that stands alone.
WITHOUT_A_MAIN_VERB = """
1:16:1 1:21:4 1:21:19 1:23:2 6:46:1 6:62:1 8:11:4 12:13:13 13:9:5 13:18:10 15:4:7 15:25:1 16:9:1
18:5:3 18:7:10 18:9:1 18:32:1 18:40:5 19:24:14 20:16:4 20:16:10 20:19:34 20:26:28 20:28:6 21:5:12
21:21:9 21:23:25
"""


def test_a_sentence_of_john_has_a_main_verb_where_the_text_has_one():
    names, carried = {}, set()
    for place, (sentence, _, _, role) in committed().items():
        names.setdefault(sentence, ":".join(map(str, place)))
        if role == "main":
            carried.add(sentence)
    without = {name for sentence, name in names.items() if sentence not in carried}
    assert without - set(WITHOUT_A_MAIN_VERB.split()) == set()


# Read one by one, where the tree puts the verb under another one or beside it.
MAIN_VERBS = {
    # The relative clause comes first: "him of whom Moses wrote we have found", "all that the
    # Father has is mine", "of him whom the Father made holy do you say".
    *{(1, 45, 17), (5, 36, 25), (10, 36, 11), (16, 15, 7)},
    # "I have food to eat" and what he is, before a relative clause.
    *{(4, 32, 7), (8, 26, 13)},
    # He, who is from God, has seen the Father.
    (6, 46, 15),
    # Questions that are asked, not reported: "how do we know the way?", "whom do you seek?"
    *{(14, 5, 10), (20, 15, 8)},
    *{(13, 23, 1), (14, 16, 8), (21, 14, 4)},
}
RELATIVE_VERBS = {
    # Who, what, as much as, whatever, where.
    *{(1, 33, 18), (3, 26, 11), (3, 26, 19), (5, 4, 26), (6, 11, 18), (8, 38, 3), (11, 22, 7)},
    *{(12, 26, 9), (13, 23, 14), (14, 17, 9), (15, 7, 14), (16, 13, 22), (19, 20, 17)},
    # Indirect questions: where he stays, how he sees, who opened, how he loved, what to say.
    *{(1, 39, 11), (9, 21, 4), (9, 21, 9), (11, 36, 7), (12, 49, 17), (12, 49, 20), (13, 28, 9)},
}
VERBS = dict.fromkeys(MAIN_VERBS, "main") | dict.fromkeys(RELATIVE_VERBS, "relative")
# That the love may be in them; "with which you loved me" is the relative clause.
VERBS[17, 26, 17] = "verb"
# "And Scripture cannot be broken" goes on with "if he called them gods".
VERBS[10, 35, 14] = "verb"


@pytest.mark.parametrize("place", sorted(VERBS))
def test_a_verb_of_john_has_the_role_that_the_sense_gives_it(place):
    assert committed()[place][3] == VERBS[place]


def test_you_in_me_and_i_in_you_is_no_clause_of_its_own():
    # John 17:21: no verb of its own, so all of it stands with "that they may all be one".
    rows = [row for place, row in committed().items() if (17, 21, 1) <= place <= (17, 21, 12)]
    assert len({row[:2] for row in rows}) == 1
    assert [row[3] for row in rows] == ["link", "", "", "verb", *[""] * 8]


JOINING = {"καί", "ἀλλά", "δέ", "οὐδέ", "μηδέ"}


def test_clauses_of_john_joined_by_a_conjunction_are_apart():
    # ἴδε, ἰδού and a repeated imperative leave two verbs in one clause, with nothing between.
    words, last, joined, wrong = gospel(), {}, set(), []
    for place, (sentence, clause, _, role) in committed().items():
        key = sentence, clause
        if words[place][2] in JOINING:
            joined.add(key)
        if role in ("main", "verb"):
            if key in last and key in joined:
                wrong.append((last[key], place))
            last[key] = place
            joined.discard(key)
    assert wrong == []


def test_the_hand_written_sentences_are_text_of_john():
    # A slip of the hand would otherwise be taken for a mistake of the extract.
    words = gospel()
    for name, sentence in SENTENCES.items():
        chapter, *first = map(int, name.split(":"))
        assert min(place for clause in sentence for place in places(clause[0])) == tuple(first)
        for clause in sentence:
            for place, text, mark in marked(clause):
                assert words[chapter, *place][0] == text, (name, place)
                code = words[chapter, *place][1]
                assert finite(code) == (mark in tuple("*^~!")), (name, place)
                assert (re.match(r"V-2?[A-Z]{2}P", code) is not None) == (mark == "+")
                assert (re.match(r"V-2?[A-Z]{2}N", code) is not None) == (mark == "=")


@pytest.mark.parametrize("name", SENTENCES)
def test_a_sentence_of_john_as_taken_apart_by_hand(name):
    chapter = int(name.split(":")[0])
    found = committed()
    wanted = {(chapter, *place): cells for place, cells in rows(SENTENCES[name]).items()}
    numbers = {found[place][0] for place in wanted}
    assert len(numbers) == 1, "the sentence is split"
    whole = {place: cells[1:] for place, cells in found.items() if cells[0] in numbers}
    assert whole == wanted
