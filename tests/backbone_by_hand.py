"""Sentences of John taken apart by hand, and the notation they are written in.

They come from reading the Greek text and not from the syntax trees or from a rule: tests that
shared the rules of the tools would repeat their mistakes.

A sentence is a list of clauses in the order of their first words. A clause is (its words, the
number of the clause it hangs on or None, its text). The words are "verse:first-last", joined by
commas where something else stands in between. In the text a mark after a word says what it is:
  *  the finite verb that carries a main clause
  ^  the finite verb of another clause
  ~  a finite verb inside a relative clause or another clause that stands for a noun
  +  a participle
  =  an infinitive
and ">" before a word says that it opens the clause.
"""

import re

ROLES = {"*": "main", "^": "verb", "~": "relative"}
FORMS = {"+": "participle", "=": "infinitive"}

# By the chapter, verse and number of the first word, which is the id of the sentence.
SENTENCES = {
    "1:1:1": [
        ("1:1-5", None, "Ἐν ἀρχῇ ἦν* ὁ Λόγος,"),
        ("1:6-12", None, "καὶ ὁ Λόγος ἦν* πρὸς τὸν Θεόν,"),
        ("1:13-17", None, "καὶ Θεὸς ἦν* ὁ Λόγος."),
    ],
    # Speech inside speech: John cries out, and quotes what he said before.
    "1:15:1": [
        ("15:1-4", None, "Ἰωάνης μαρτυρεῖ* περὶ αὐτοῦ"),
        ("15:5-7", None, "καὶ κέκραγεν* λέγων+"),
    ],
    "1:15:8": [("15:8-11", None, "Οὗτος ἦν* ὃν εἶπον~")],
    "1:15:12": [
        ("15:12-18", None, "Ὁ ὀπίσω μου ἐρχόμενος+ ἔμπροσθέν μου γέγονεν,*"),
        ("15:19-22", 1, ">ὅτι πρῶτός μου ἦν.^"),
    ],
    # A question mark or a colon ends a clause, although the verb is left out before it.
    "1:21:4": [
        ("21:4-5", None, "Τί οὖν;"),
        ("21:6-8", None, "σὺ Ἡλείας εἶ;*"),
    ],
    "1:30:7": [
        ("30:7-14", None, "Ὀπίσω μου ἔρχεται* ἀνὴρ ὃς ἔμπροσθέν μου γέγονεν,~"),
        ("30:15-18", 1, ">ὅτι πρῶτός μου ἦν.^"),
    ],
    "2:4:6": [
        ("4:6-10", None, "Τί ἐμοὶ καὶ σοί, γύναι;"),
        ("4:11-15", None, "οὔπω ἥκει* ἡ ὥρα μου."),
    ],
    # "I say to you" brings in speech as well, also where no capital letter shows it.
    "3:3:1": [
        ("3:1-2", None, "ἀπεκρίθη* Ἰησοῦς"),
        ("3:3-5", None, "καὶ εἶπεν* αὐτῷ"),
    ],
    "3:3:6": [("3:6-9", None, "Ἀμὴν ἀμὴν λέγω* σοι,")],
    "3:3:10": [
        ("3:10-14", 2, ">ἐὰν μή τις γεννηθῇ^ ἄνωθεν,"),
        ("3:15-21", None, "οὐ δύναται* ἰδεῖν= τὴν βασιλείαν τοῦ Θεοῦ."),
    ],
    # A clause of place and two indirect questions: they stay inside.
    "3:8:1": [
        ("8:1-5", None, "τὸ πνεῦμα ὅπου θέλει~ πνεῖ,*"),
        ("8:6-10", None, "καὶ τὴν φωνὴν αὐτοῦ ἀκούεις,*"),
        ("8:11-18", None, "ἀλλ’ οὐκ οἶδας* πόθεν ἔρχεται~ καὶ ποῦ ὑπάγει·~"),
    ],
    "3:16:1": [
        ("16:1-7", None, "Οὕτως γὰρ ἠγάπησεν* ὁ Θεὸς τὸν κόσμον,"),
        ("16:8-13", 1, ">ὥστε τὸν Υἱὸν τὸν μονογενῆ ἔδωκεν,^"),
        ("16:14-21", 2, ">ἵνα πᾶς ὁ πιστεύων+ εἰς αὐτὸν μὴ ἀπόληται^"),
        ("16:22-25", 2, "ἀλλ’ ἔχῃ^ ζωὴν αἰώνιον."),
    ],
    "3:17:1": [
        ("17:1-10", None, "οὐ γὰρ ἀπέστειλεν* ὁ Θεὸς τὸν Υἱὸν εἰς τὸν κόσμον"),
        ("17:11-14", 1, ">ἵνα κρίνῃ^ τὸν κόσμον,"),
        ("17:15-21", 1, "ἀλλ’ >ἵνα σωθῇ^ ὁ κόσμος δι’ αὐτοῦ."),
    ],
    "3:18:1": [("18:1-6", None, "ὁ πιστεύων+ εἰς αὐτὸν οὐ κρίνεται·*")],
    "3:18:7": [
        ("18:7-11", None, "ὁ μὴ πιστεύων+ ἤδη κέκριται,*"),
        ("18:12-22", 1, ">ὅτι μὴ πεπίστευκεν^ εἰς τὸ ὄνομα τοῦ μονογενοῦς Υἱοῦ τοῦ Θεοῦ."),
    ],
    "3:19:1": [
        ("19:1-5", None, "αὕτη δέ ἐστιν* ἡ κρίσις,"),
        ("19:6-12", 1, ">ὅτι τὸ φῶς ἐλήλυθεν^ εἰς τὸν κόσμον"),
        ("19:13-22", 1, "καὶ ἠγάπησαν^ οἱ ἄνθρωποι μᾶλλον τὸ σκότος ἢ τὸ φῶς·"),
        ("19:23-28", None, "ἦν* γὰρ αὐτῶν πονηρὰ τὰ ἔργα."),
    ],
    "3:20:1": [
        ("20:1-8", None, "πᾶς γὰρ ὁ φαῦλα πράσσων+ μισεῖ* τὸ φῶς"),
        ("20:9-14", None, "καὶ οὐκ ἔρχεται* πρὸς τὸ φῶς,"),
        ("20:15-20", 2, ">ἵνα μὴ ἐλεγχθῇ^ τὰ ἔργα αὐτοῦ·"),
    ],
    "3:21:1": [
        ("21:1-9", None, "ὁ δὲ ποιῶν+ τὴν ἀλήθειαν ἔρχεται* πρὸς τὸ φῶς,"),
        ("21:10-14", 1, ">ἵνα φανερωθῇ^ αὐτοῦ τὰ ἔργα"),
        ("21:15-19", 2, ">ὅτι ἐν Θεῷ ἐστιν^ εἰργασμένα.+"),
    ],
    "4:7:1": [("7:1-7", None, "ἔρχεται* γυνὴ ἐκ τῆς Σαμαρίας ἀντλῆσαι= ὕδωρ.")],
    "4:7:8": [("7:8-11", None, "λέγει* αὐτῇ ὁ Ἰησοῦς")],
    "4:7:12": [("7:12-14", None, "Δός* μοι πεῖν.=")],
    # The narrator explains, or the woman goes on: no part of the words that report the speech.
    "4:9:1": [("9:1-7", None, "λέγει* οὖν αὐτῷ ἡ γυνὴ ἡ Σαμαρεῖτις")],
    "4:9:19": [("9:19-23", None, "οὐ γὰρ συνχρῶνται* Ἰουδαῖοι Σαμαρείταις.")],
    "4:27:17": [
        ("27:17-18", None, "Τί ζητεῖς*"),
        ("27:19-23", None, "ἢ τί λαλεῖς* μετ’ αὐτῆς;"),
    ],
    # The address goes with the main clause.
    "4:21:5": [
        ("21:5-7", None, "Πίστευέ* μοι, γύναι,"),
        ("21:8-10", 1, ">ὅτι ἔρχεται^ ὥρα"),
        ("21:11-22", 2, ">ὅτε οὔτε ἐν τῷ ὄρει τούτῳ οὔτε ἐν Ἱεροσολύμοις προσκυνήσετε^ τῷ Πατρί."),
    ],
    # οὖν stays in the clause where it stands, although it joins the whole sentence to the last one.
    "4:40:1": [
        ("40:1-7", 2, ">ὡς οὖν ἦλθον^ πρὸς αὐτὸν οἱ Σαμαρεῖται,"),
        ("40:8-12", None, "ἠρώτων* αὐτὸν μεῖναι= παρ’ αὐτοῖς·"),
    ],
    # "Having seen all that he did" belongs to the Galileans before it, not to "they too came".
    "4:45:1": [
        ("45:1-6", 2, ">ὅτε οὖν ἦλθεν^ εἰς τὴν Γαλιλαίαν,"),
        (
            "45:7-19",
            None,
            "ἐδέξαντο* αὐτὸν οἱ Γαλιλαῖοι, πάντα ἑωρακότες+ ὅσα ἐποίησεν~ ἐν Ἱεροσολύμοις "
            "ἐν τῇ ἑορτῇ·",
        ),
        ("45:20-26", None, "καὶ αὐτοὶ γὰρ ἦλθον* εἰς τὴν ἑορτήν."),
    ],
    "4:53:15": [("53:15-18", None, "Ὁ υἱός σου ζῇ·*")],
    # The copula is left out.
    "4:24:1": [
        ("24:1-3", None, "Πνεῦμα ὁ Θεός,"),
        ("24:4-12", None, "καὶ τοὺς προσκυνοῦντας+ ἐν πνεύματι καὶ ἀληθείᾳ δεῖ* προσκυνεῖν.="),
    ],
    # ὃς δέ is "but he", not a relative clause.
    "5:11:1": [("11:1-4", None, "ὃς δὲ ἀπεκρίθη* αὐτοῖς")],
    "5:11:5": [("11:5-11", None, "Ὁ ποιήσας+ με ὑγιῆ, ἐκεῖνός μοι εἶπεν*")],
    "5:11:12": [
        ("11:12-15", None, "Ἆρον* τὸν κράβαττόν σου"),
        ("11:16-17", None, "καὶ περιπάτει.*"),
    ],
    # "Not only ..., but": both under the one ὅτι.
    "5:18:1": [
        ("18:1-9", None, "διὰ τοῦτο οὖν μᾶλλον ἐζήτουν* αὐτὸν οἱ Ἰουδαῖοι ἀποκτεῖναι,="),
        ("18:10-15", 1, ">ὅτι οὐ μόνον ἔλυεν^ τὸ σάββατον,"),
        (
            "18:16-27",
            1,
            "ἀλλὰ καὶ Πατέρα ἴδιον ἔλεγεν^ τὸν Θεόν, ἴσον ἑαυτὸν ποιῶν+ τῷ Θεῷ.",
        ),
    ],
    # "The will of him who sent me" is what he does, as "my will" is: both belong to ἵνα.
    "6:37:1": [
        ("37:1-9", None, "Πᾶν ὃ δίδωσίν~ μοι ὁ Πατὴρ πρὸς ἐμὲ ἥξει,*"),
        ("37:10-18", None, "καὶ τὸν ἐρχόμενον+ πρός με οὐ μὴ ἐκβάλω* ἔξω,"),
        ("38:1-6", 2, ">ὅτι καταβέβηκα^ ἀπὸ τοῦ οὐρανοῦ οὐχ"),
        ("38:7-18", 3, ">ἵνα ποιῶ^ τὸ θέλημα τὸ ἐμὸν ἀλλὰ τὸ θέλημα τοῦ πέμψαντός+ με."),
    ],
    # A sentence broken off: only the dependent clause is there, so nothing carries it.
    "6:62:1": [
        (
            "62:1-12",
            None,
            ">ἐὰν οὖν θεωρῆτε^ τὸν Υἱὸν τοῦ ἀνθρώπου ἀναβαίνοντα+ ὅπου ἦν~ τὸ πρότερον;",
        ),
    ],
    # "Whom you call" says who the Father is; what they call him opens with ὅτι.
    "8:54:12": [
        ("54:12-21", None, "ἔστιν* ὁ Πατήρ μου ὁ δοξάζων+ με, ὃν ὑμεῖς λέγετε~"),
        ("54:22-25", 1, ">ὅτι Θεὸς ἡμῶν ἐστιν,^"),
    ],
    # A dependent clause without a finite verb.
    "8:58:8": [
        ("58:8-10", 2, ">πρὶν Ἀβραὰμ γενέσθαι="),
        ("58:11-12", None, "ἐγὼ εἰμί.*"),
    ],
    "9:2:1": [("2:1-7", None, "καὶ ἠρώτησαν* αὐτὸν οἱ μαθηταὶ αὐτοῦ λέγοντες+")],
    "9:2:8": [
        ("2:8-15", None, "Ῥαββεί, τίς ἥμαρτεν,* οὗτος ἢ οἱ γονεῖς αὐτοῦ,"),
        ("2:16-18", 1, ">ἵνα τυφλὸς γεννηθῇ;^"),
    ],
    "9:19:5": [
        ("19:5-12", None, "Οὗτός ἐστιν* ὁ υἱὸς ὑμῶν, ὃν ὑμεῖς λέγετε~"),
        ("19:13-15", 1, ">ὅτι τυφλὸς ἐγεννήθη;^"),
        ("19:16-19", None, "πῶς οὖν βλέπει* ἄρτι;"),
    ],
    "9:36:5": [
        ("36:5-8", None, "Καὶ τίς ἐστιν,* Κύριε,"),
        ("36:9-12", 1, ">ἵνα πιστεύσω^ εἰς αὐτόν;"),
    ],
    # Words before a link belong to the clause whose verb they go with: one enters through him.
    "10:9:5": [
        ("9:5-9", 2, "δι’ ἐμοῦ >ἐάν τις εἰσέλθῃ,^"),
        ("9:10-10", None, "σωθήσεται,*"),
        ("9:11-12", None, "καὶ εἰσελεύσεται*"),
        ("9:13-14", None, "καὶ ἐξελεύσεται*"),
        ("9:15-17", None, "καὶ νομὴν εὑρήσει.*"),
    ],
    # "Except": εἰ has no verb of its own, so only ἵνα opens a clause.
    "10:10:1": [
        ("10:1-6", None, "ὁ κλέπτης οὐκ ἔρχεται* εἰ μὴ"),
        ("10:7-8", 1, ">ἵνα κλέψῃ^"),
        ("10:9-10", 1, "καὶ θύσῃ^"),
        ("10:11-12", 1, "καὶ ἀπολέσῃ·^"),
    ],
    "11:27:3": [
        ("27:3-4", None, "Ναί, Κύριε·"),
        ("27:5-6", None, "ἐγὼ πεπίστευκα*"),
        (
            "27:7-20",
            2,
            ">ὅτι σὺ εἶ^ ὁ Χριστὸς ὁ Υἱὸς τοῦ Θεοῦ ὁ εἰς τὸν κόσμον ἐρχόμενος.+",
        ),
    ],
    "11:54:1": [
        ("54:1-9", None, "Ὁ οὖν Ἰησοῦς οὐκέτι παρρησίᾳ περιεπάτει* ἐν τοῖς Ἰουδαίοις,"),
        (
            "54:10-22",
            None,
            "ἀλλὰ ἀπῆλθεν* ἐκεῖθεν εἰς τὴν χώραν ἐγγὺς τῆς ἐρήμου, εἰς Ἐφραὶμ λεγομένην+ πόλιν,",
        ),
        ("54:23-27", None, "κἀκεῖ ἔμεινεν* μετὰ τῶν μαθητῶν."),
    ],
    "11:32:1": [
        (
            "32:1-3,32:9-17",
            None,
            "ἡ οὖν Μαριὰμ ἰδοῦσα+ αὐτὸν ἔπεσεν* αὐτοῦ πρὸς τοὺς πόδας, λέγουσα+ αὐτῷ",
        ),
        ("32:4-8", 1, ">ὡς ἦλθεν^ ὅπου ἦν~ Ἰησοῦς,"),
    ],
    "11:32:18": [
        ("32:18-18,32:22-27", None, "Κύριε, οὐκ ἄν μου ἀπέθανεν* ὁ ἀδελφός."),
        ("32:19-21", 1, ">εἰ ἦς^ ὧδε,"),
    ],
    # He was a thief and he took what was put in: both are the reason.
    "12:6:1": [
        ("6:1-4", None, "εἶπεν* δὲ τοῦτο οὐχ"),
        ("6:5-10", 1, ">ὅτι περὶ τῶν πτωχῶν ἔμελεν^ αὐτῷ,"),
        ("6:11-14", 1, "ἀλλ’ >ὅτι κλέπτης ἦν^"),
        ("6:15-21", 1, "καὶ τὸ γλωσσόκομον ἔχων+ τὰ βαλλόμενα+ ἐβάσταζεν.^"),
    ],
    # "Where I am" stays inside, before its main verb too.
    "12:26:1": [
        ("26:1-4", 2, ">ἐὰν ἐμοί τις διακονῇ,^"),
        ("26:5-6", None, "ἐμοὶ ἀκολουθείτω,*"),
        ("26:7-17", None, "καὶ ὅπου εἰμὶ~ ἐγὼ, ἐκεῖ καὶ ὁ διάκονος ὁ ἐμὸς ἔσται·*"),
    ],
    # It is he who will draw all.
    "12:32:1": [
        ("32:1-1,32:7-10", None, "κἀγὼ πάντας ἑλκύσω* πρὸς ἐμαυτόν."),
        ("32:2-6", 1, ">ἐὰν ὑψωθῶ^ ἐκ τῆς γῆς,"),
    ],
    # One sentence over three verses.
    "13:2:1": [
        (
            "2:1-10,3:1-1,4:1-4",
            None,
            "καὶ δείπνου γινομένου,+ τοῦ διαβόλου ἤδη βεβληκότος+ εἰς τὴν καρδίαν "
            "εἰδὼς+ ἐγείρεται* ἐκ τοῦ δείπνου",
        ),
        ("2:11-16", 1, ">ἵνα παραδοῖ^ αὐτὸν Ἰούδας Σίμωνος Ἰσκαριώτης,"),
        ("3:2-10", 1, ">ὅτι πάντα ἔδωκεν^ αὐτῷ ὁ Πατὴρ εἰς τὰς χεῖρας,"),
        ("3:11-15", 1, "καὶ >ὅτι ἀπὸ Θεοῦ ἐξῆλθεν^"),
        ("3:16-20", 1, "καὶ πρὸς τὸν Θεὸν ὑπάγει,^"),
        ("4:5-8", None, "καὶ τίθησιν* τὰ ἱμάτια,"),
        ("4:9-13", None, "καὶ λαβὼν+ λέντιον διέζωσεν* ἑαυτόν·"),
    ],
    # The narrator explains what was said, and does not go on with "Jesus says to him".
    "13:10:1": [("10:1-3", None, "λέγει* αὐτῷ Ἰησοῦς")],
    "13:11:1": [
        ("11:1-5", None, "ᾔδει* γὰρ τὸν παραδιδόντα+ αὐτόν·"),
        ("11:6-8", None, "διὰ τοῦτο εἶπεν*"),
        ("11:9-13", 2, ">ὅτι Οὐχὶ πάντες καθαροί ἐστε.^"),
    ],
    "14:9:21": [("9:21-23", None, "πῶς σὺ λέγεις*")],
    "14:9:24": [("9:24-27", None, "Δεῖξον* ἡμῖν τὸν Πατέρα;")],
    # "So neither can you" leaves its verb out, and what stands before the next link stays together.
    "15:4:7": [
        ("4:7-15", 3, ">καθὼς τὸ κλῆμα οὐ δύναται^ καρπὸν φέρειν= ἀφ’ ἑαυτοῦ"),
        ("4:16-21", 1, ">ἐὰν μὴ μένῃ^ ἐν τῇ ἀμπέλῳ,"),
        ("4:22-24", None, "οὕτως οὐδὲ ὑμεῖς"),
        ("4:25-29", 3, ">ἐὰν μὴ ἐν ἐμοὶ μένητε.^"),
    ],
    # "Like the branch" has no verb of its own: what follows is said of the man thrown out.
    "15:6:1": [
        ("6:1-6", 2, ">ἐὰν μή τις μένῃ^ ἐν ἐμοί,"),
        ("6:7-11", None, "ἐβλήθη* ἔξω ὡς τὸ κλῆμα"),
        ("6:12-13", None, "καὶ ἐξηράνθη,*"),
        ("6:14-16", None, "καὶ συνάγουσιν* αὐτὰ"),
        ("6:17-21", None, "καὶ εἰς τὸ πῦρ βάλλουσιν,*"),
        ("6:22-23", None, "καὶ καίεται.*"),
    ],
    "16:21:1": [
        ("21:1-2,21:5-6", None, "ἡ γυνὴ λύπην ἔχει,*"),
        ("21:3-4", 1, ">ὅταν τίκτῃ^"),
        ("21:7-11", 1, ">ὅτι ἦλθεν^ ἡ ὥρα αὐτῆς·"),
    ],
    # The next two hang on what was told before, in another sentence.
    "18:8:1": [("8:1-2", None, "ἀπεκρίθη* Ἰησοῦς")],
    "18:9:1": [
        ("9:1-6", None, ">ἵνα πληρωθῇ^ ὁ λόγος ὃν εἶπεν,~"),
        ("9:7-15", 1, ">ὅτι Οὓς δέδωκάς~ μοι, οὐκ ἀπώλεσα^ ἐξ αὐτῶν οὐδένα."),
    ],
    "18:32:1": [
        (
            "32:1-13",
            None,
            ">ἵνα ὁ λόγος τοῦ Ἰησοῦ πληρωθῇ^ ὃν εἶπεν~ σημαίνων+ ποίῳ θανάτῳ ἤμελλεν~ "
            "ἀποθνήσκειν.=",
        ),
    ],
    "19:23:1": [
        ("23:1-3,23:8-11", None, "Οἱ οὖν στρατιῶται, ἔλαβον* τὰ ἱμάτια αὐτοῦ"),
        ("23:4-7", 1, ">ὅτε ἐσταύρωσαν^ τὸν Ἰησοῦν,"),
        (
            "23:12-21",
            None,
            "καὶ ἐποίησαν* τέσσερα μέρη, ἑκάστῳ στρατιώτῃ μέρος, καὶ τὸν χιτῶνα.",
        ),
    ],
    # In how many languages it was written is told besides, and is no reason why many read it.
    "19:20:1": [
        ("20:1-8", None, "τοῦτον οὖν τὸν τίτλον πολλοὶ ἀνέγνωσαν* τῶν Ἰουδαίων,"),
        ("20:9-19", 1, ">ὅτι ἐγγὺς ἦν^ ὁ τόπος τῆς πόλεως ὅπου ἐσταυρώθη~ ὁ Ἰησοῦς·"),
        ("20:20-25", None, "καὶ ἦν* γεγραμμένον+ Ἑβραϊστί, Ῥωμαϊστί, Ἑλληνιστί."),
    ],
    # As in 18:9, it hangs on what was told and not on "they said".
    "19:24:1": [("24:1-4", None, "εἶπαν* οὖν πρὸς ἀλλήλους")],
    "19:24:14": [("24:14-17", None, ">ἵνα ἡ γραφὴ πληρωθῇ^")],
    # Scripture is quoted after "that it might be fulfilled" as speech is after "he said".
    "19:36:8": [("36:8-11", None, "Ὀστοῦν οὐ συντριβήσεται* αὐτοῦ.")],
    "19:38:1": [
        (
            "38:1-20",
            None,
            "Μετὰ δὲ ταῦτα ἠρώτησεν* τὸν Πειλᾶτον Ἰωσὴφ ἀπὸ Ἁριμαθαίας, ὢν+ μαθητὴς τοῦ Ἰησοῦ "
            "κεκρυμμένος+ δὲ διὰ τὸν φόβον τῶν Ἰουδαίων,",
        ),
        ("38:21-26", 1, ">ἵνα ἄρῃ^ τὸ σῶμα τοῦ Ἰησοῦ·"),
    ],
    "20:16:10": [("16:10-13", None, "Ῥαββουνεί (ὃ λέγεται~ Διδάσκαλε).")],
    "20:21:7": [
        ("21:7-8", None, "Εἰρήνη ὑμῖν·"),
        ("21:9-13", 3, ">καθὼς ἀπέσταλκέν^ με ὁ Πατήρ,"),
        ("21:14-16", None, "κἀγὼ πέμπω* ὑμᾶς."),
    ],
    # The copula is left out.
    "20:28:6": [("28:6-12", None, "Ὁ Κύριός μου καὶ ὁ Θεός μου.")],
    # μέν and δέ hold the two verses together.
    "20:30:1": [
        (
            "30:1-20",
            None,
            "Πολλὰ μὲν οὖν καὶ ἄλλα σημεῖα ἐποίησεν* ὁ Ἰησοῦς ἐνώπιον τῶν μαθητῶν, "
            "ἃ οὐκ ἔστιν~ γεγραμμένα+ ἐν τῷ βιβλίῳ τούτῳ·",
        ),
        ("31:1-3", None, "ταῦτα δὲ γέγραπται*"),
        ("31:4-5", 2, ">ἵνα πιστεύητε^"),
        ("31:6-14", 3, ">ὅτι Ἰησοῦς ἐστιν^ ὁ Χριστὸς ὁ Υἱὸς τοῦ Θεοῦ,"),
        ("31:15-23", 2, "καὶ >ἵνα πιστεύοντες+ ζωὴν ἔχητε^ ἐν τῷ ὀνόματι αὐτοῦ."),
    ],
    # The question stands in the middle of the sentence that reports it.
    "21:12:7": [
        (
            "12:7-12,12:16-16",
            None,
            "οὐδεὶς ἐτόλμα* τῶν μαθητῶν ἐξετάσαι= αὐτόν εἰδότες+",
        ),
        ("12:17-20", 1, ">ὅτι ὁ Κύριός ἐστιν.^"),
    ],
    "21:12:13": [("12:13-15", None, "Σὺ τίς εἶ;*")],
    "21:22:5": [
        ("22:5-8", 3, ">Ἐὰν αὐτὸν θέλω^ μένειν="),
        ("22:9-10", 1, ">ἕως ἔρχομαι,^"),
        ("22:11-13", None, "τί πρὸς σέ;"),
        ("22:14-16", None, "σύ μοι ἀκολούθει.*"),
    ],
    # The same words once more, after "he did not say ..., but": "what is it to you" is his.
    "21:23:15": [
        ("23:15-20,23:24-24", None, "οὐκ εἶπεν* δὲ αὐτῷ ὁ Ἰησοῦς ἀλλ’"),
        ("23:21-23", 1, ">ὅτι οὐκ ἀποθνήσκει,^"),
    ],
    "21:23:25": [
        ("23:25-28", 3, ">Ἐὰν αὐτὸν θέλω^ μένειν="),
        ("23:29-30", 1, ">ἕως ἔρχομαι,^"),
        ("23:31-33", None, "τί πρὸς σέ;"),
    ],
    "21:25:1": [
        ("25:1-9", None, "Ἔστιν* δὲ καὶ ἄλλα πολλὰ ἃ ἐποίησεν~ ὁ Ἰησοῦς,"),
        ("25:10-14", 3, "ἅτινα >ἐὰν γράφηται^ καθ’ ἕν,"),
        ("25:15-23", None, "οὐδ’ αὐτὸν οἶμαι* τὸν κόσμον χωρήσειν= τὰ γραφόμενα+ βιβλία."),
    ],
}


def places(span):
    """The words of "16:1-3,17:1-1" as (verse, number)."""
    found = []
    for part in span.split(","):
        verse, first, last = map(int, re.split("[:-]", part))
        found += [(verse, n) for n in range(first, last + 1)]
    return found


def marked(clause):
    """The words of a clause as (place, text, mark), where a mark is one character or ""."""
    span, _, text = clause
    words = []
    for place, word in zip(places(span), text.split(" "), strict=True):
        if word.startswith(">"):
            words.append((place, word[1:].rstrip("*^~+="), ">"))
        else:
            plain = word.rstrip("*^~+=")
            words.append((place, plain, word[len(plain) :]))
    return words


def rows(sentence):
    """The rows of a sentence in syntax.tsv: place to (clause, parent, role), all text."""
    found = {}
    for number, clause in enumerate(sentence, 1):
        parent = "" if clause[1] is None else str(clause[1])
        for place, _, mark in marked(clause):
            role = "link" if mark == ">" else ROLES.get(mark, "")
            found[place] = (str(number), parent, role)
    return dict(sorted(found.items()))


def output(name, sentence, label):
    """The sentence as the JSON of its chapter has it.

    The label is what each dependent clause with a linking word gets from the hand-written file.
    """
    clauses, main, verbs, depths, links = [], [], [], [], []
    for clause in sentence:
        # The clause it hangs on may come later in the text, so the chain is walked.
        depth, parent = 0, clause[1]
        while parent is not None:
            depth, parent = depth + 1, sentence[parent - 1][1]
        depths.append(depth)
        own = [list(place) for place, _, mark in marked(clause) if mark == ">"]
        # A clause joined by "and" stands under the linking word of the one before it.
        shared = [link for link, other in zip(links, sentence) if other[1] == clause[1] and link]
        links.append(own[0] if own else shared[-1] if shared else None)
        clauses.append({"words": [list(p) for p in places(clause[0])], "depth": depth})
        if own:
            clauses[-1] |= {"link": own[0], **label, "checked": False}
        for place, _, mark in marked(clause):
            if mark == "*":
                main.append(list(place))
            elif mark == "^":
                verbs.append({"word": list(place), "why": "link", "link": links[-1]})
            elif mark == "~":
                verbs.append({"word": list(place), "why": "relative"})
            elif mark in FORMS:
                verbs.append({"word": list(place), "why": FORMS[mark]})
    return {
        "id": name,
        "main": sorted(main),
        "clauses": clauses,
        "verbs": sorted(verbs, key=lambda verb: verb["word"]),
    }
