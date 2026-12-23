"""What a form can be, and what it only seems to be, written out by hand.

These lines come from the paradigms of Koine Greek and not from a rule. The rules of grammar.py
must agree with them: rules that check themselves would take their own mistakes for the truth.

In a line: a form, all that it can be, and after "not" what a learner might take it for.
"nom/acc sg n" is two parsings, and "acc sg mf" as well. A deponent verb has no voice here,
because the exercise does not ask for it. A nominative that would serve as a vocative too is not
noted: the exercise offers a vocative only where John has one.
"""

from itertools import product

from grammar import Parsing, letters

FORMS = """
Adjectives with one form for masculine and feminine
  αἰώνιον: adj acc sg mfn, nom sg n | not nom sg mf, gen pl mfn
  αἰώνιος: adj nom sg mf | not nom sg n
  αἰωνίου: adj gen sg mfn | not dat sg mfn
  πολυτίμου: adj gen sg mfn
  ἀποσυνάγωγος: adj nom sg mf | not nom sg n
  ἀποσυνάγωγοι: adj nom pl mf | not nom pl n
  ἀποσυναγώγους: adj acc pl mf | not nom pl mf
  ἀναμάρτητος: adj nom sg mf
  ἄπιστος: adj nom sg mf | not nom sg n
  ἄραφος: adj nom sg mf
  ἐπάρατοί: adj nom pl mf
  ἐπίγεια: adj nom/acc pl n | not nom sg f
  ἐπουράνια: adj nom/acc pl n | not nom sg f
Other adjectives in -ος
  ἀληθινός: adj nom sg m | not nom sg f
  ἕτοιμος: adj nom sg m | not nom sg f
  μακάριοι: adj nom pl m | not nom pl f
  καλόν: adj acc sg mn, nom sg n | not acc sg f, nom sg m
  δεξιόν: adj acc sg mn, nom sg n | not acc sg f
  τυφλοῦ: adj gen sg mn | not gen sg f
  ἰδίᾳ: adj dat sg f | not dat sg mn
  ἰδίους: adj acc pl m | not acc pl f
  πτωχοῖς: adj dat pl mn | not dat pl f
  ἐσχάτων: adj gen pl mfn
  μεγάλων: adj gen pl mfn
  πορφυροῦν: adj acc sg mn, nom sg n | not acc sg f, nom sg m
In -ά: a feminine singular and a neuter plural, where the accent does not tell them apart
  πονηρά: adj nom sg f, nom/acc pl n | not acc sg f
  δεξιά: adj nom sg f, nom/acc pl n | not acc sg f
  ἴδια: adj nom/acc pl n | not nom sg f
  καλά: adj nom/acc pl n | not nom sg f
  ἀρεστά: adj nom/acc pl n | not nom sg f
  φαῦλα: adj nom/acc pl n | not nom sg f
  δικαία: adj nom sg f | not nom/acc pl n
  ἑτέρα: adj nom sg f | not nom/acc pl n
Adjectives of the third declension, and comparatives
  ἀληθής: adj nom sg mf | not nom sg n
  ἀληθές: adj nom/acc sg n | not acc sg mf
  ἀληθῆ: adj acc sg mf, nom/acc pl n | not nom sg mf, acc sg n
  θεοσεβής: adj nom sg mf
  μονογενής: adj nom sg mf
  μονογενοῦς: adj gen sg mfn | not acc pl mf
  μονογενῆ: adj acc sg mf, nom/acc pl n | not nom sg f
  ὑγιής: adj nom sg mf | not nom sg n
  ὑγιῆ: adj acc sg mf, nom/acc pl n | not nom sg f
  μείζων: adj nom sg mf | not nom sg n, gen pl mfn
  μεῖζόν: adj nom/acc sg n | not acc sg mf
  μείζω: adj acc sg mf, nom/acc pl n | not nom sg mf
  μείζονα: adj acc sg mf, nom/acc pl n | not nom sg f
  ἐλάσσω: adj acc sg mf, nom/acc pl n | not nom sg mf
  πλείονα: adj acc sg mf, nom/acc pl n
  πλείονας: adj acc pl mf | not nom pl mf, gen sg f
  πλείους: adj nom/acc pl mf | not nom/acc pl n
  πλέον: adj nom/acc sg n | not acc sg m
  χεῖρόν: adj nom/acc sg n | not acc sg m
  βαθύ: adj nom/acc sg n
  πολύν: adj acc sg m | not nom/acc sg n
  πολλά: adj nom/acc pl n | not nom sg f
  πάντα: adj acc sg m, nom/acc pl n | not nom sg f
  ἅπαντα: adj acc sg m, nom/acc pl n
  πάντων: adj gen pl mn | not gen pl f
  πᾶν: adj nom/acc sg n | not acc sg m
Who and which
  τίς: pron nom sg mf | not nom sg n
  τις: pron nom sg mf | not nom sg n
  τί: pron nom/acc sg n | not nom sg mf
  τίνος: pron gen sg mfn
  τίνι: pron dat sg mfn
  τίνα: pron acc sg mf, nom/acc pl n | not nom sg f
  τινα: pron acc sg mf, nom/acc pl n | not nom sg f
  τίνες: pron nom pl mf | not nom pl n
  τινες: pron nom pl mf | not acc pl mf
  τίνας: pron acc pl mf | not gen sg f
  τινων: pron gen pl mfn
  ὅστις: pron nom sg m | not nom sg f
  ὅσον: pron acc sg mn, nom sg n | not acc sg f
  ὅσα: pron nom/acc pl n | not nom sg f
  ποῖον: pron acc sg mn, nom sg n | not acc sg f
  ποίῳ: pron dat sg mn | not dat sg f
  τοσοῦτον: pron acc sg mn, nom sg n | not acc sg f
Pronouns whose neuter ends in -ο
  ἐκεῖνον: pron acc sg m | not nom/acc sg n
  αὐτόν: pron acc sg m | not nom/acc sg n
  τοῦτον: pron acc sg m | not nom/acc sg n
  ὅν: pron acc sg m | not nom/acc sg n
  αὐτῶν: pron gen pl mfn
  τούτῳ: pron dat sg mn | not dat sg f
  ταύτης: pron gen sg f | not acc pl f
Nouns
  λόγος: noun nom sg m
  πατέρα: noun acc sg m | not nom pl n
  φῶς: noun nom/acc sg n | not nom sg m
  πρόβατα: noun nom/acc pl n | not nom sg f
  προβάτων: noun gen pl n | not gen pl mf
  ἡμέρας: noun gen sg f, acc pl f | not nom sg m
  ἐντολάς: noun acc pl f | not gen sg f
  στοάς: noun acc pl f | not gen sg f
  φωνῆς: noun gen sg f | not acc pl f
  χεῖρας: noun acc pl f | not gen sg f
  γραμματεῖς: noun nom/acc pl m | not gen sg m
Present
  ἀκούετε: ind/imp pres act 2pl | not subj pres act 2pl
  ποιεῖτε: ind/imp pres act 2pl | not subj pres act 2pl
  πιστεύητε: subj pres act 2pl | not ind/imp pres act 2pl
  ἀκολούθει: imp pres act 2sg | not ind pres act 3sg
  θέλεις: ind pres act 2sg | not subj pres act 2sg
  γινώσκω: ind/subj pres act 1sg
  ἀγαπῶ: ind/subj pres act 1sg
  ἀγαπᾷς: ind/subj pres act 2sg | not imp pres act 2sg
  δύναται: ind pres 3sg | not subj pres 3sg
  ἐργάζῃ: ind/subj pres 2sg | not imp pres 2sg, subj aor 2sg, subj pres 3sg
  ἀποκρίνῃ: ind/subj pres 2sg, subj aor 2sg | not imp pres 2sg, ind aor 2sg, subj pres 3sg
  ἔρχου: imp pres 2sg | not ind pres 2sg, ind impf 2sg
  ἔχουσιν: ind pres act 3pl, ptc pres act dat pl mn | not subj pres act 3pl, ptc pres act dat pl f
  ἀκούουσιν: ind pres act 3pl, ptc pres act dat pl mn | not ptc pres act dat pl f
Future, or aorist
  κατηγορήσω: ind fut act 1sg, subj aor act 1sg | not ind aor act 1sg, subj pres act 1sg
  ἐμφανίσω: ind fut act 1sg, subj aor act 1sg | not ind aor act 1sg
  ποιήσω: ind fut act 1sg, subj aor act 1sg | not ind aor act 1sg
  πέμψω: ind fut act 1sg, subj aor act 1sg | not ind pres act 1sg
  θήσω: ind fut act 1sg | not subj aor act 1sg
Aorist and perfect
  νίψαι: imp aor mid 2sg, inf aor act | not inf aor mid, inf aor pass, ind aor mid 2sg
  ἆραι: imp aor mid 2sg, inf aor act | not inf aor mid, inf aor pass, ind aor mid 2sg
  ποιῆσαι: inf aor act | not imp aor mid 2sg
  ἦλθον: ind aor act 1sg/3pl | not ind impf act 1sg/3pl
  ἦλθεν: ind aor act 3sg | not ind impf act 3sg
  ἠκούσατε: ind aor act 2pl | not imp aor act 2pl
  λύσατε: imp aor act 2pl | not ind aor act 2pl, subj aor act 2pl
  ἐτήρουν: ind impf act 1sg/3pl | not ind aor act 1sg/3pl
  οἴδατε: ind perf act 2pl | not imp perf act 2pl
  γεννηθῇ: subj aor pass 3sg | not ind aor pass 3sg, subj aor pass 2sg
Participles
  πιστεύων: ptc pres act nom sg m | not ptc pres act nom sg n, ptc pres act gen pl m
  πιστεύοντες: ptc pres act nom pl m | not ptc pres act nom pl f
  μένον: ptc pres act nom/acc sg n | not ptc pres act acc sg m
  ἔχοντα: ptc pres act acc sg m, ptc pres act nom/acc pl n | not ptc pres act nom sg f
  ἐρχόμενον: ptc pres acc sg mn, ptc pres nom sg n | not ptc pres acc sg f
  ἀπεσταλμένος: ptc perf mid/pass nom sg m | not ptc perf mid/pass nom sg f
"""

WORDS = {
    "adj": "adjective",
    "pron": "pronoun",
    "ind": "indicative",
    "subj": "subjunctive",
    "imp": "imperative",
    "inf": "infinitive",
    "ptc": "participle",
    "pres": "present",
    "impf": "imperfect",
    "fut": "future",
    "aor": "aorist",
    "perf": "perfect",
    "act": "active",
    "mid": "middle",
    "pass": "passive",
    "nom": "nominative",
    "gen": "genitive",
    "dat": "dative",
    "acc": "accusative",
    "sg": "singular",
    "pl": "plural",
    "m": "masculine",
    "f": "feminine",
    "n": "neuter",
}
FIELDS = {
    "kind": {"noun", "adjective", "pronoun"},
    "mood": {"indicative", "subjunctive", "imperative", "infinitive", "participle"},
    "tense": {"present", "imperfect", "future", "aorist", "perfect"},
    "voice": {"active", "middle", "passive"},
    "case": {"nominative", "genitive", "dative", "accusative"},
    "number": {"singular", "plural"},
    "gender": {"masculine", "feminine", "neuter"},
}


def one(kind, words):
    found = {"kind": kind or "verb"}
    for word in words:
        if word[0] in "123":
            ordinal = {"1": "1st", "2": "2nd", "3": "3rd"}[word[0]]
            found["person"] = f"{ordinal} person {WORDS[word[1:]]}"
            continue
        full = WORDS.get(word, word)
        [field] = [f for f, words in FIELDS.items() if full in words]
        found[field] = full
    return Parsing(**found)


def spelled(kind, text):
    """The parsings that a list like "acc sg mf, nom/acc pl n" names."""
    found = set()
    for part in text.split(", "):
        choices = [list(w) if set(w) <= set("mfn") else w.split("/") for w in part.split()]
        found |= {one(kind, words) for words in product(*choices)}
    return found


def by_hand():
    """What a form can and cannot be, by its letters."""
    table = {}
    for line in FORMS.strip().splitlines():
        if line.startswith(" "):
            form, rest = line.strip().split(": ")
            can, _, cannot = rest.partition(" | not ")
            kind = can.split()[0]
            kind = kind if kind in ("noun", "adj", "pron") else ""
            can = can.removeprefix(kind).strip()
            kind = WORDS.get(kind, kind)
            assert letters(form) not in table, form
            table[letters(form)] = (
                spelled(kind, can),
                spelled(kind, cannot) if cannot else set(),
            )
    return table
