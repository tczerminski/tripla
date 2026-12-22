# 0003. Content is judged by language models whose hit rate is measured

Status: accepted
Date: 2026-12-22

## Context

Tests can prove that the UBG text is unchanged or that a link points to an existing word. They cannot prove that the link is right, that a hint tells the truth, or that it leaves the translating to the learner. The content is written by a language model, and a teacher will see it only later.

## Options

1. **Tests alone.** They miss exactly the mistakes that would harm a learner.
2. **One review by a model.** Cheap, but "no errors found" says nothing about how many were missed.
3. **Judges whose hit rate is measured** with planted errors.

## Decision

Option 3. Before a judge reads a text, another agent plants known errors in a copy. The judge is not told. The share of planted errors it finds shows how far its verdict on the rest can be trusted. If it misses more than 2 of about 20, the instructions are improved and the test is repeated with new errors.

The judge has not written the text and does not see the writer's reasons. It scores links and meanings as right, debatable or wrong (meanings also as misleading), and each hint for truth, fit to the verse, usefulness and restraint. The first chapter gets two independent judges. Claims about manuscripts are checked separately, at published sources.

Each later chapter gets one judge and about 6 planted errors. When all chapters are in, two more judges read the hints of the whole Gospel together: one for consistency (cross-references, contradictions, repetition), one for neutrality (ADR 0005). A judge of one chapter cannot see that the same question was asked four chapters earlier.

Verdicts never enter the test suite: a model's answer can change between runs, and a test that fails at random is soon ignored.

## Consequences

- First results: 60 of 60 planted errors found in the English links, and 20 of 20 by each of the two judges of chapter 1.
- Chapters 2-21: 118 of 118 planted errors found. Besides them the judges found 2 wrong Polish links and no false hint; about ten hints were inexact and were reworded.
- The reading for consistency removed 17 hints that repeated an earlier one.
- Planted errors are clearer than some real ones, so a full score is not proof that nothing is left.
- A judge does not replace a teacher. `checked` stays false until a teacher has read the item.
