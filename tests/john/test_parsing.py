import csv
import json
import re
import unicodedata
from pathlib import Path

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from parsing import describe, governed_case

ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "N": "nominative",
    "G": "genitive",
    "D": "dative",
    "A": "accusative",
    "V": "vocative",
}


def read_tsv(path):
    # The older chapter 1 file keeps upstream's decomposed accents; the lemmas here are NFC.
    text = unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))
    return list(csv.DictReader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE))


# One row or more for every category of code in John, with a lemma that carries it there.
WORDING = [
    # Nouns, adjectives, article
    ("N-NSM", "λόγος", "noun, nominative singular, masculine"),
    ("N-GSF", "ζωή", "noun, genitive singular, feminine"),
    ("N-DPN", "ἔτος", "noun, dative plural, neuter"),
    ("N-VSM", "κύριος", "noun, vocative singular, masculine"),
    ("N-PRI", "Ἀβραάμ", "proper noun, indeclinable"),
    ("T-APF", "ὁ", "article, accusative plural, feminine"),
    ("A-ASF", "αἰώνιος", "adjective, accusative singular, feminine"),
    ("A-VSM", "ἅγιος", "adjective, vocative singular, masculine"),
    ("A-NSM-C", "μέγας", "adjective, nominative singular, masculine, comparative"),
    # Coded without the -C of the other comparatives, but the lemma is one (5:14).
    ("A-NSN", "χείρων", "adjective, nominative singular, neuter, comparative"),
    ("A-DSF-S", "ἔσχατος", "adjective, dative singular, feminine, superlative"),
    ("A-NSM-N", "οὐδείς", "negative pronoun, nominative singular, masculine"),
    ("A-ASM-N", "μηδείς", "negative pronoun, accusative singular, masculine"),
    # Declined numbers are coded as adjectives; ordinals stay adjectives.
    ("A-NSN", "εἷς", "numeral, nominative singular, neuter"),
    ("A-DPF", "τρεῖς", "numeral, dative plural, feminine"),
    ("A-APN", "τέσσαρες", "numeral, accusative plural, neuter"),
    ("A-GPN", "διακόσιοι", "numeral, genitive plural, neuter"),
    ("A-GPM", "τριακόσιοι", "numeral, genitive plural, masculine"),
    ("A-NPM", "πεντακισχίλιοι", "numeral, nominative plural, masculine"),
    ("A-NSF", "ἕκτος", "adjective, nominative singular, feminine"),
    ("A-NUI", "δώδεκα", "numeral, indeclinable"),
    # δύο has a dative, δυσί(ν), whatever its code says.
    ("A-NUI", "δύο", "numeral"),
    # Pronouns
    ("P-1DS", "ἐγώ", "personal pronoun, 1st person, dative singular"),
    ("P-2NP", "σύ", "personal pronoun, 2nd person, nominative plural"),
    ("P-GSM", "αὐτός", "personal pronoun, genitive singular, masculine"),
    ("P-1NS-K", "κἀγώ", "personal pronoun, 1st person, nominative singular, crasis"),
    ("D-ASN", "οὗτος", "demonstrative pronoun, accusative singular, neuter"),
    (
        "D-NSM-K",
        "κἀκεῖνος",
        "demonstrative pronoun, nominative singular, masculine, crasis",
    ),
    ("R-ASM", "ὅς", "relative pronoun, accusative singular, masculine"),
    ("R-GSN-ATT", "ὅστις", "relative pronoun, genitive singular, neuter"),
    ("K-APN", "ὅσος", "relative pronoun, accusative plural, neuter"),
    ("I-NSM", "τίς", "interrogative pronoun, nominative singular, masculine"),
    ("X-ASN", "τὶς", "indefinite pronoun, accusative singular, neuter"),
    ("C-GPM", "ἀλλήλων", "reciprocal pronoun, genitive plural, masculine"),
    (
        "F-1GSM",
        "ἐμαυτοῦ",
        "reflexive pronoun, 1st person, genitive singular, masculine",
    ),
    ("F-3DPM", "ἑαυτοῦ", "reflexive pronoun, 3rd person, dative plural, masculine"),
    # Two numbers: the possessor's first, then that of the thing possessed.
    (
        "S-1SAPF",
        "ἐμός",
        "possessive adjective, 1st person singular, accusative plural, feminine",
    ),
    (
        "S-2PNSM",
        "ὑμέτερος",
        "possessive adjective, 2nd person plural, nominative singular, masculine",
    ),
    # Words without endings
    ("ADV", "πάλιν", "adverb"),
    ("ADV-C", "ταχύς", "adverb, comparative"),
    ("ADV-S", "πρῶτος", "adverb, superlative"),
    ("ADV-I", "πόθεν", "interrogative adverb"),
    ("ADV-I", "ποῦ", "interrogative adverb"),
    ("ADV-I", "πῶς", "interrogative adverb"),
    # Coded as a particle, but the same kind of word as ποῦ and πῶς.
    ("PRT-I", "πότε", "interrogative adverb"),
    # The source gives μή ποτε (7:26) the lemma of the question word, though it asks nothing
    # about time. The build corrects that place; the code alone still reads as an adverb.
    ("ADV", "πότε", "adverb"),
    ("ADV-N", "οὔπω", "negative adverb"),
    # οὐκοῦν (18:37) means "so then"; the accent marks that οὐκ no longer negates.
    ("ADV-N", "οὐκοῦν", "adverb"),
    ("ADV-K", "κἀκεῖ", "adverb, crasis"),
    # Coded as present imperatives: adverbs used as commands, "come!", with no such verb.
    ("V-PAM-2P", "δεῦτε", "adverb"),
    ("V-PAM-2S", "δεῦρο", "adverb"),
    ("CONJ", "καί", "conjunction"),
    ("CONJ-N", "οὐδέ", "negative conjunction"),
    ("COND", "ἐάν", "conditional particle"),
    ("COND-K", "κἄν", "conditional particle, crasis"),
    ("PRT", "ἄν", "particle"),
    ("PRT-I", "μήτι", "interrogative particle"),
    ("PRT-N", "μή", "negative particle"),
    # ἰδού is a frozen particle, "behold"; the imperative it comes from is accented ἰδοῦ.
    # Other verbs with this code are real imperatives: παράθου, 2 Timothy 2:2.
    ("V-2AMM-2S", "ὁράω", "particle"),
    ("V-2AMM-2S", "παρατίθημι", "second aorist middle, imperative, 2nd person singular"),
    ("HEB", "ἀμήν", "Hebrew word"),
    ("ARAM", "πάσχα", "Aramaic word"),
    # Verbs: tense and voice. As on the page, "first" and "second" are said of aorists and the
    # rarer second future passive, not of the passive in -θη- or of perfects.
    ("V-PAI-3S", "ἔχω", "present active, 3rd person singular"),
    ("V-PPI-3S", "λέγω", "present passive, 3rd person singular"),
    ("V-PMP-NSM", "θερμαίνω", "participle, present middle, nominative singular, masculine"),
    ("V-PEM-2P", "ἐγείρω", "present middle-passive, imperative, 2nd person plural"),
    (
        "V-PNI-3S",
        "ἔρχομαι",
        "present middle-passive (deponent), 3rd person singular",
    ),
    ("V-IAI-3P", "λέγω", "imperfect active, 3rd person plural"),
    ("V-IAI-3S-ATT", "μέλλω", "imperfect active, 3rd person singular"),
    ("V-IDI-3P", "παραγίνομαι", "imperfect middle (deponent), 3rd person plural"),
    ("V-FAI-1S", "δίδωμι", "future active, 1st person singular"),
    ("V-FMI-3S", "ἀνίστημι", "future middle, 3rd person singular"),
    ("V-FPI-3S", "σῴζω", "future passive, 3rd person singular"),
    ("V-FDI-3S", "λαμβάνω", "future middle (deponent), 3rd person singular"),
    ("V-2FPI-3S", "συντρίβω", "second future passive, 3rd person singular"),
    ("V-2FOI-3S", "χαίρω", "second future passive (deponent), 3rd person singular"),
    ("V-AAI-3S", "ποιέω", "first aorist active, 3rd person singular"),
    ("V-AMI-1S", "νίπτω", "first aorist middle, 1st person singular"),
    ("V-ADI-3S", "ἀρνέομαι", "first aorist middle (deponent), 3rd person singular"),
    ("V-API-3S", "δοξάζω", "aorist passive, 3rd person singular"),
    ("V-AOI-3S", "φοβέω", "aorist passive (deponent), 3rd person singular"),
    ("V-2AAI-3S", "λέγω", "second aorist active, 3rd person singular"),
    ("V-2AMI-3S", "ἀπόλλυμι", "second aorist middle, 3rd person singular"),
    ("V-2ADI-3S", "γίνομαι", "second aorist middle (deponent), 3rd person singular"),
    ("V-2API-3S", "κρύπτω", "second aorist passive, 3rd person singular"),
    ("V-2AOI-3P", "χαίρω", "second aorist passive (deponent), 3rd person plural"),
    ("V-RAI-1S-ATT", "ὁράω", "perfect active, 1st person singular"),
    ("V-RPI-3S", "γράφω", "perfect passive, 3rd person singular"),
    ("V-RNI-1S", "θεάομαι", "perfect middle-passive (deponent), 1st person singular"),
    ("V-2RAI-3S", "ἔρχομαι", "perfect active, 3rd person singular"),
    ("V-2RAI-3S", "γίνομαι", "perfect active, 3rd person singular"),
    # Coded passive, but deponents: "had become" (2:9), "has fallen asleep" (11:11).
    (
        "V-RPP-ASN",
        "γίνομαι",
        "participle, perfect middle-passive (deponent), accusative singular, neuter",
    ),
    (
        "V-RPI-3S",
        "κοιμάομαι",
        "perfect middle-passive (deponent), 3rd person singular",
    ),
    # Deponent lemmas with a real passive: "have been done" (3:21), "was healed" (5:13).
    ("V-RPP-NPN", "ἐργάζομαι", "participle, perfect passive, nominative plural, neuter"),
    ("V-APP-NSM", "ἰάομαι", "participle, aorist passive, nominative singular, masculine"),
    ("V-LAI-3S", "ἵστημι", "pluperfect active, 3rd person singular"),
    ("V-LMI-3P", "συντίθημι", "pluperfect middle, 3rd person plural"),
    ("V-LPI-3S", "περιδέω", "pluperfect passive, 3rd person singular"),
    ("V-2LAI-3S", "οἶδα", "pluperfect active, 3rd person singular"),
    # Verbs: moods
    ("V-AAM-2P", "αἴρω", "first aorist active, imperative, 2nd person plural"),
    ("V-2AAM-2S", "ὁράω", "second aorist active, imperative, 2nd person singular"),
    ("V-PPM-3S", "ταράσσω", "present passive, imperative, 3rd person singular"),
    ("V-APS-3S", "πληρόω", "aorist passive, subjunctive, 3rd person singular"),
    ("V-PAN", "ποιέω", "infinitive, present active"),
    ("V-FAN", "χωρέω", "infinitive, future active"),
    ("V-2RAN", "γίνομαι", "infinitive, perfect active"),
    ("V-AAP-GSM", "πέμπω", "participle, first aorist active, genitive singular, masculine"),
    ("V-RPP-NSN", "γράφω", "participle, perfect passive, nominative singular, neuter"),
    (
        "V-2RAP-APM-ATT",
        "ἀκούω",
        "participle, perfect active, accusative plural, masculine",
    ),
    # John has no optative; this one is Luke 20:16, the commonest in the New Testament.
    (
        "V-2ADO-3S",
        "γίνομαι",
        "second aorist middle (deponent), optative, 3rd person singular",
    ),
    # εἰμί has no contrast of voice, so none is named.
    ("V-IAI-3S", "εἰμί", "imperfect, 3rd person singular"),
    ("V-IMI-1S", "εἰμί", "imperfect, 1st person singular"),
    ("V-FDI-3S", "εἰμί", "future, 3rd person singular"),
    ("V-PAS-3P", "εἰμί", "present, subjunctive, 3rd person plural"),
    ("V-PAN", "εἰμί", "infinitive, present"),
    ("V-PAP-GSF", "εἰμί", "participle, present, genitive singular, feminine"),
    # The code calls every aorist of ἀποκρίνομαι middle, but 72 of the 74 in John are
    # the passive form ἀπεκρίθη(σαν) and two are the middle ἀπεκρίνατο. Code and lemma
    # cannot tell them apart, so the voice is left unsaid: true for both.
    ("V-ADI-3S", "ἀποκρίνομαι", "first aorist (deponent), 3rd person singular"),
    ("V-ADI-3P", "ἀποκρίνομαι", "first aorist (deponent), 3rd person plural"),
    (
        "V-PNI-3S",
        "ἀποκρίνομαι",
        "present middle-passive (deponent), 3rd person singular",
    ),
    # Coded deponent, but these verbs have an active of their own in the same tense
    # and a real middle sense here (14:23, 11:53, 18:18).
    ("V-FDI-1P", "ποιέω", "future middle, 1st person plural"),
    ("V-ADI-3P", "βουλεύω", "first aorist middle, 3rd person plural"),
    ("V-INI-3P", "θερμαίνω", "imperfect middle-passive, 3rd person plural"),
]


@pytest.mark.parametrize(("code", "lemma", "text"), WORDING)
def test_wording(code, lemma, text):
    assert describe(code, lemma) == text


@pytest.mark.parametrize(
    ("lemma", "case"),
    [
        ("ἐν", "dative"),
        ("σύν", "dative"),
        ("εἰς", "accusative"),
        ("ἀνά", "accusative"),
        ("ἐκ", "genitive"),
        ("ἀπό", "genitive"),
        ("πρό", "genitive"),
        ("ἀντί", "genitive"),
        ("ἔμπροσθεν", "genitive"),
        ("ἐνώπιον", "genitive"),
    ],
)
# The next declined word is not always the object: ἐν Κανὰ τῆς Γαλιλαίας (2:1).
@pytest.mark.parametrize("governs", [None, "genitive", "accusative", "nominative"])
def test_preposition_with_one_case_ignores_the_words_around_it(lemma, case, governs):
    assert describe("PREP", lemma, governs) == f"preposition with {case}"


@pytest.mark.parametrize(
    "lemma", ["διά", "ἐπί", "κατά", "μετά", "παρά", "περί", "πρός", "ὑπέρ", "ὑπό"]
)
def test_preposition_with_several_cases_names_the_one_it_governs(lemma):
    for case in ("genitive", "dative", "accusative"):
        assert describe("PREP", lemma, case) == f"preposition with {case}"
    assert describe("PREP", lemma) == "preposition"
    # No preposition takes these: the declined word that follows is not its object.
    for case in ("nominative", "vocative"):
        assert describe("PREP", lemma, case) == "preposition"


@pytest.mark.parametrize(
    "lemma",
    [
        "χωρίς",
        "ὀπίσω",
        "πέραν",
        "ἐγγύς",
        "ἕως",
        "ἐπάνω",
        "ὑποκάτω",
        "πλησίον",
        "πλήν",
    ],
)
def test_adverb_used_as_a_preposition(lemma):
    assert describe("ADV", lemma, "genitive") == "preposition with genitive"
    # εἰς τὰ ὀπίσω (18:6), χωρὶς ἐντετυλιγμένον (20:7), ἐγγὺς ἦν τὸ πάσχα (2:13).
    assert describe("ADV", lemma) == "adverb"
    for case in ("nominative", "dative", "accusative"):
        assert describe("ADV", lemma, case) == "adverb"


def test_other_adverbs_ignore_the_governed_case():
    assert describe("ADV", "πάλιν", "genitive") == "adverb"


@pytest.mark.parametrize(
    ("following", "case"),
    [
        (["T-DSF", "N-GSF"], "dative"),
        (["N-ASM"], "accusative"),
        (["N-NSM"], "nominative"),
        (["N-VSM"], "vocative"),
        (["P-1GS"], "genitive"),
        (["P-1AS-K"], "accusative"),
        (["F-3DSM"], "dative"),
        (["S-1SDSM"], "dative"),
        (["S-2PASM"], "accusative"),
        (["R-GSN-ATT"], "genitive"),
        (["A-GSM-S"], "genitive"),
        (["V-PAP-GSM", "N-DSM"], "genitive"),
        (["V-2RAP-APM-ATT"], "accusative"),
        (["CONJ", "ADV-N", "PRT", "C-GPM"], "genitive"),
        # Codes that look as if they held a case letter but do not.
        (["A-NUI", "N-GPF"], "genitive"),
        (["N-PRI", "T-GSF"], "genitive"),
        (["V-PAI-3S", "V-2AAN", "V-ADM-2P", "N-ASF"], "accusative"),
        (["ADV", "ARAM", "V-PAN"], None),
        ([], None),
    ],
)
def test_governed_case(following, case):
    assert governed_case(following) == case


def test_first_verses_read_as_on_the_page():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    data = page[page.index("const T=[") : page.index("const KEY=")]
    shown = [
        json.loads(f'"{entry}"').split("|")[:2]
        for entry in re.findall(r'\["[^"]*", "((?:[^"\\]|\\.)*)"\]', data)
    ]
    rows = read_tsv(ROOT / "data" / "nestle1904-jan1.tsv")
    rows = [r for r in rows if int(r["BCV"].split(":")[1]) <= 18]
    assert len(rows) == len(shown) == 252
    for i, (row, (lemma, form)) in enumerate(zip(rows, shown)):
        rest = [r["func_morph"] for r in rows[i + 1 :] if r["BCV"] == row["BCV"]]
        text = describe(row["func_morph"], row["lemma"], governed_case(rest))
        assert text == form, (row["BCV"], row["text"], lemma)


VOICES = {
    "A": {"active"},
    "M": {"middle"},
    "P": {"passive"},
    "E": {"middle", "passive"},
    "D": {"middle", "deponent"},
    "O": {"passive", "deponent"},
    "N": {"middle", "passive", "deponent"},
}
TENSES = {
    "P": "present",
    "I": "imperfect",
    "F": "future",
    "A": "aorist",
    "R": "perfect",
    "L": "pluperfect",
}
MOODS = {
    "I": set(),
    "S": {"subjunctive"},
    "M": {"imperative"},
    "N": {"infinitive"},
    "P": {"participle"},
}
NUMBERS = {"S": "singular", "P": "plural"}
GENDERS = {"M": "masculine", "F": "feminine", "N": "neuter"}
PERSONS = {"1": "1st", "2": "2nd", "3": "3rd"}
TERMS = (
    set().union(*VOICES.values(), *MOODS.values())
    | {*CASES.values(), *TENSES.values(), *NUMBERS.values(), *GENDERS.values()}
    | {*PERSONS.values(), "first", "second"}
)
NOT_DEPONENT = {"ποιέω", "βουλεύω", "θερμαίνω"}
DEPONENT_PERFECTS = {"γίνομαι", "κοιμάομαι"}
# Coded as verbs, but words without grammar of their own.
FROZEN = {("V-PAM-2P", "δεῦτε"), ("V-PAM-2S", "δεῦρο"), ("V-2AMM-2S", "ὁράω")}


def grammar_in(code, lemma):
    """The grammatical terms a code stands for, read off letter by letter."""
    if (code, lemma) in FROZEN:
        return set()
    if verb := re.fullmatch(
        r"V-(2?)([PIFARL])([AMPEDON])([ISMNP])(?:-(?:([123])([SP])|([NGDAV])([SP])([MFN])))?(?:-ATT)?",
        code,
    ):
        second, tense, voice, mood, person, number, case, number2, gender = verb.groups()
        terms = {TENSES[tense]} | MOODS[mood]
        if lemma != "εἰμί":
            terms |= VOICES[voice]
        if lemma in DEPONENT_PERFECTS and tense == "R" and voice == "P":
            terms |= {"middle", "deponent"}
        if lemma in NOT_DEPONENT:
            terms -= {"deponent"}
        if lemma == "ἀποκρίνομαι" and tense == "A":
            terms -= {"middle"}
        if second and tense in "AF":
            terms.add("second")
        elif tense == "A" and voice not in "PO":
            terms.add("first")
        number = number or number2
    elif noun := re.fullmatch(
        r"[NATPDRKIXCFS]-([123]?)([SP]?)([NGDAV])([SP])([MFN]?)(?:-(?:[CSNK]|ATT))?", code
    ):
        person, possessor, case, number, gender = noun.groups()
        terms = {NUMBERS[possessor]} if possessor else set()
    else:
        return set()
    for table, letter in (
        (PERSONS, person),
        (NUMBERS, number),
        (CASES, case),
        (GENDERS, gender),
    ):
        if letter:
            terms.add(table[letter])
    return terms


def test_every_word_of_john_gets_exactly_the_grammar_of_its_code():
    rows = read_tsv(ROOT / "data" / "john" / "sources" / "nestle1904.tsv")
    pairs = {(r["func_morph"], r["lemma"]) for r in rows if r["func_morph"] != "PREP"}
    assert len({code for code, _ in pairs}) > 300
    for code, lemma in sorted(pairs):
        text = describe(code, lemma)
        assert text
        assert set(re.findall(r"\w+", text)) & TERMS == grammar_in(code, lemma), (
            code,
            lemma,
            text,
        )


def test_every_preposition_of_john_names_a_case():
    rows = read_tsv(ROOT / "data" / "john" / "sources" / "nestle1904.tsv")
    found = 0
    for i, row in enumerate(rows):
        if row["func_morph"] == "PREP":
            rest = [r["func_morph"] for r in rows[i + 1 : i + 60] if r["BCV"] == row["BCV"]]
            assert re.fullmatch(
                "preposition with (genitive|dative|accusative)",
                describe("PREP", row["lemma"], governed_case(rest)),
            ), (row["BCV"], row["text"])
            found += 1
    assert found == 1018


def test_adverbs_of_john_are_prepositions_only_where_they_take_a_genitive():
    rows = read_tsv(ROOT / "data" / "john" / "sources" / "nestle1904.tsv")
    found = {}
    for i, row in enumerate(rows):
        # χωρίς and ὀπίσω are left out: 6:66 needs the list cut at the end of the phrase.
        if row["func_morph"] == "ADV" and row["lemma"] not in ("χωρίς", "ὀπίσω"):
            rest = [r["func_morph"] for r in rows[i + 1 : i + 60] if r["BCV"] == row["BCV"]]
            if describe("ADV", row["lemma"], governed_case(rest)) != "adverb":
                found.setdefault(row["lemma"], []).append(row["BCV"].removeprefix("John "))
    assert found == {
        "πέραν": ["1:28", "3:26", "6:1", "6:17", "6:22", "6:25", "10:40", "18:1"],
        "ἐγγύς": ["3:23", "6:19", "6:23", "11:18", "11:54"],
        "ἐπάνω": ["3:31", "3:31"],
        "ὑποκάτω": ["1:50"],
        "πλησίον": ["4:5"],
        "πλήν": ["8:10"],
        "ἕως": ["8:9", "9:18", "13:38"],
    }


UNKNOWN = [
    "",
    "NUM",
    "V-XXX",
    "N",
    "N-",
    "N-NS",
    "N-XSM",
    "N-NXM",
    "N-NSX",
    "N-NSMM",
    "N-NSM-X",
    "N-NSM-",
    "Z-NSM",
    "n-nsm",
    " N-NSM",
    "N-NSM\n",
    "P-4NS",
    "P-1NX",
    "S-1XNSM",
    "PREP-X",
    "PREPX",
    "CONJ-X",
    "V",
    "V-PAI",
    "V-PAI-4S",
    "V-PAI-3X",
    "V-PAI-3S-X",
    "V-PAI-3S\n",
    "V-PAI-NSM",
    "V-PAP",
    "V-PAP-3S",
    "V-PAN-3S",
    "V-3AAI-3S",
]


@pytest.mark.parametrize("code", UNKNOWN)
def test_unknown_code_is_refused(code):
    with pytest.raises(ValueError):
        describe(code, "λόγος")


CODES = sorted({code for code, _, _ in WORDING} | {"PREP"})
LEMMAS = sorted({lemma for _, lemma, _ in WORDING} | {"διά", "ἐν", "χωρίς", "ὀπίσω"})


@st.composite
def mutated_codes(draw):
    code = draw(st.sampled_from(CODES))
    at = draw(st.integers(0, len(code)))
    cut = draw(st.integers(0, 2))
    extra = draw(st.text(alphabet="NGDAVSPMFICKRLOETX123- \n", max_size=2))
    return code[:at] + extra + code[at + cut :]


@pytest.mark.fuzz
@given(
    code=st.one_of(st.sampled_from(CODES), mutated_codes(), st.text(max_size=12)),
    lemma=st.one_of(st.sampled_from(LEMMAS), st.text(max_size=8)),
    governs=st.sampled_from([None, *CASES.values()]),
)
@example(code="V-", lemma="εἰμί", governs=None)
@example(code="S-1S", lemma="ἐμός", governs=None)
def test_any_string_is_described_or_refused(code, lemma, governs):
    try:
        text = describe(code, lemma, governs)
    except ValueError:
        return
    assert isinstance(text, str)
    assert text and text == text.strip()
    assert "None" not in text
