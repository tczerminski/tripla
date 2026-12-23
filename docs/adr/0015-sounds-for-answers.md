# 0015. A quiet sound for a right and for a wrong answer, off by default

Status: accepted
Date: 2026-12-23

## Context

In the exercises the eyes are on the Greek, while "✓ Correct" and "✗ Incorrect" stand somewhere else on the screen. In "Match the pairs" a right pair has no words at all, only its thread. A short sound tells the result without looking away.

A sound is also what disturbs most: in a library, late at night, or with a screen reader that is speaking. And in many programs it is a reward, which this page does not give (ADR 0011).

## Options

Whether to sound at all: never; always; or when the reader asks for it.

Where the sounds come from:

1. **Audio files inside the page.** Any sound is possible, but each adds to the page, needs a licence, and is hard to correct.
2. **Audio files beside the page.** The page would no longer be one file that works from disk.
3. **Tones made by the browser** (Web Audio). A few numbers in the page, nothing to load. Only simple sounds.

Which sounds: three sets were made and compared by ear, a plucked string, taps on wood and a soft chime. A short melody, or something more at the end of a round, was weighed too.

What to set: one switch; or also the loudness and the set.

## Decision

**Off by default, with one switch under the exercises.** It says "Sound: off" or "Sound: on". The words carry the state, so there is no pressed state beside them, which a screen reader would read as well. Loudness is a matter for the device.

**Turning it on plays the sound of a right answer**, so that the reader hears at once what was chosen and how loud it is.

**The browser makes the sounds.** Each is a few sine tones that start together and fade at different speeds.

**The set is the taps on wood.** Two light taps, the second one higher, say "right"; one low, dull tap says "wrong". They are over in less than half a second, so they do not run into the next question, and differ in number as well as in pitch. The wrong one is lower and quieter, because it should inform and not scold.

**No melody, and nothing at the end of a round.** A melody is heard hundreds of times in an evening, and a fanfare is a reward like points and badges.

**One sound for each answer that the page judges, and none for anything else.** The sound says nothing that is not also seen on the page: a reader without it misses nothing.

**The choice is kept under `tripla-sound`, as `on`, and is absent when off.** Like the language it belongs to this browser and not to the work, so it is not in the file of "My work", and opening a file does not change it.

**Every failure is silent.** Without Web Audio, or when the browser refuses to play, the exercise goes on and the switch keeps what the reader chose. A message about a missing sound would disturb more than the silence.

## Consequences

- Nothing is made until the first sound is due, so a reader without sounds pays only for the lines in the page, about 2 kB.
- If a browser cannot play, the switch still says "on", and nothing tells the reader why it is silent.
- If a browser holds the sounds back for a while, only the last one asked for is played when it lets go, and none if the sound was turned off by then. The answers before it stay silent.
- Two open tabs can differ: each keeps its own choice until it is loaded again.
- A new exercise has to call `ring()` where it judges an answer. `strike()` does it for a wrong one.
- The sounds were chosen by ear, not by a measurement of learning.
