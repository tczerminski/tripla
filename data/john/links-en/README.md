# Corrected English links

`corrections.tsv` replaces the published links between the Greek and the Berean Standard Bible in the verses it lists. The published file stays as it was, in `../sources/bsb-links.json`.

Columns: `chapter`, `verse`, `links`. In `links`, `/` separates the segments and each is `words=numbers`, with the Greek words' places in the verse in Nestle 1904. Nothing after `=` means no counterpart. A row gives the whole verse, in the words of the BSB exactly.

The corrections were made by Claude, an AI model, and checked by other instances of it. No teacher has confirmed them.

## Conventions

Decided: one construction gets one treatment in the whole Gospel. Each convention was searched for in all 878 verses.

1. ὁ δέ, οἱ δέ, ὃς δέ as a pronoun: the article is linked to the subject the English names ("Jesus" 5:17, 6:20; "The man" 9:15). When the English has only "he", "she" or "they", it is joined with the verb (4:32, 9:38, 21:6).
2. "When", "while", "as", "after", "although" that render a participle are linked to the participle, genitive absolute included (2:3, 6:14, 8:30, 12:37). With a finite verb and no Greek conjunction they have no link (2:13, 9:35, 17:1). οὖν, καί and δέ are never "when", "still" or "just"; the one exception is the intensifying καί of 8:25 ("Just"). A connective stays linked where it carries the sense itself (δέ "while" 16:20, γάρ "because" 3:19, οὖν "because of this" 9:16).
3. Negation goes to the English word that carries it: οὐ … οὐδέν to "nothing", οὐ … εἰ μή to "only". A positive "can" is linked to δύναται alone (3:27, 5:19, 15:5).
4. ὅς, ὅστις or τις with ἐάν or ἄν is one unit: "whatever", "anyone who" (9:22, 11:57, 15:7).
5. μή and μήτι in a question are linked to the word that opens it: "Do", "Have", "Are", "Will", "Can", "Does" (6:67, 7:47, 8:53).
6. An article rendered as a possessive is linked to that possessive when Nestle has no pronoun (4:51, 6:52, 11:12).
7. A bare genitive behind "from", "against" or "of" is linked through its article (14:24, 18:29). "Of Nazareth" is the adjective Ναζωραῖος (18:5, 18:7, 19:19).
8. Explicit subject pronouns (αὐτός, ὑμεῖς, ἐκεῖνος) are linked with the English subject (2:12, 18:31, 19:6). A pronoun that only repeats the subject or object and has no English word stays unlinked (15:5, 17:2, 17:24).
9. An English particle or auxiliary split from its verb is linked to that verb ("aside" 2:9, "in" 18:16, "away" 19:16, "has" 4:23). "Where … from" is πόθεν for both words (2:9, 7:27, 8:14, 19:9). The auxiliary of a progressive verb goes with that verb, so ἐστιν in τί ἐστιν τοῦτο ὃ λέγει stays unlinked (16:17, 16:18).
10. "This was to" and "he came to" before a purpose clause are ἵνα (1:8, 18:32). A second λέγων joins the verb of speaking (4:31, 12:21).
11. The person spoken to stays unlinked when the English does not name them: αὐτῷ in "he replied" (3:3), and in the same way an accusative, πρός with a pronoun, or a name (1:21, 6:34, 21:21). Both treatments can be defended; this one was chosen because the published links already leave more of these dative pronouns unlinked than they join, so it needs fewer corrections. A pronoun the English does render is linked ("told her" 11:23). It also stays where the English turns the whole clause into a noun phrase ("at His word" 4:50, "My message" 18:21).
12. A demonstrative that the English weakens to "the" is linked to "the", together with the Greek article where one stands beside it (3:2, 9:31, 21:7, 21:23).

