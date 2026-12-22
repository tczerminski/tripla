# 0004. Wrong source tags are corrected in the build, by lemma or by place

Status: accepted
Date: 2026-12-22

## Context

The parsing and the lemmas come from the Nestle 1904 file. A few are wrong or mislead a learner. In 6:23 πλοιάρια is tagged accusative although it is the subject of ἦλθεν; the lemma of Iscariot is given as the indeclinable Ἰσκαριώθ, although John declines the name. The reader shows the form and the meaning under each word, so a wrong tag is taught as fact.

## Options

1. **Leave the tags and explain them in hints.** A hint then has to argue with the form line, and a verse without a hint teaches the mistake.
2. **Edit the source file.** What was changed is then hidden, and a later version cannot be compared with it.
3. **Correct in the build**, in a table that names each change.

## Decision

Option 3. `CORRECTED` changes a lemma wherever it stands. `CORRECTED_AT` changes one word in one verse, because the same lemma is right elsewhere: ποτε is the enclitic in 7:26, but πότε in 6:25 is the question "when?".

A place names the Greek word it expects. If the source has another word there, the build stops and names the verse. Without this, a source whose words had shifted would put the tag on a neighbour.

Only clear cases are corrected. Where the form allows two readings (1:12 τέκνα, 12:3 πολυτίμου), the tag stays and a hint says so.

## Consequences

- `sources/` stays as published.
- A new version of the source may fix a word itself; its row then changes nothing and can be removed.
- The corrections were made by a language model. No teacher has confirmed them.
