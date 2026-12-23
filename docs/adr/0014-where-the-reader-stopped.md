# 0014. The page opens where the reader stopped

Status: accepted
Date: 2026-12-23

## Context

Without a place in the address the page opened at John 1:1. A passage is worked on for days, so every visit began with finding the chapter and the verse again. The address names a place (ADR 0006), but only a bookmark keeps it, and it does not follow the reader down the page.

## Options

1. **Change the address while the reader scrolls.** Nothing to store, but only that tab knows the place, and a link that is opened from outside still leads to the start.
2. **Keep the scroll position.** Exact, but true only for one width, one font and the same open hints.
3. **Keep the verse at the top of the text.** It means the same on every screen.

## Decision

**The chapter and the verse at the top are kept under `tripla-place`, as `6:44`.** The verse at the top is the one that stands at the line where an address puts a verse, so opening there gives the same verse again. If it were measured anywhere else, the place would creep by a verse with every visit.

**A place in the address wins.** An address that names no place of the Gospel is taken as none. Without a sound kept place the page opens at John 1, with its lit word, as before.

**The page only scrolls there.** Nothing is lit, focused or opened, and the address and the history stay as they are. At the first verse it does not scroll at all, so that the header is in sight.

**It is written 200 ms after the last scroll, and when the chapter changes**, not at every scroll event.

**Opening alone keeps nothing.** A page that is opened and closed again must not move the place, and neither must the fonts: when they arrive after the page is drawn, the text moves under the window, and the verse at the top can be the one before. So the page goes back to its verse once they are there, unless the reader has scrolled by then.

What tells the reader's scroll is the position alone: any other than that of the opening is the reader's. Waiting for a wheel, a key or a touch would miss find in page, a screen reader and some scrollbars. For this the browser must not move the window along with the text (`overflow-anchor`) until the fonts are there, because that would look like a scroll of the reader. Once the reader has moved, it may again, and keeps their verse in place.

A page that is loaded again is left where the browser puts it.

**The kept place is read once, when the page opens.** Going back to an address without a place leads there, and not to the place kept last, which would be the one just left.

## Consequences

- The tab that was scrolled last tells the place for all.
- The place is a note and not work: it is not in the file, and nothing is said if it cannot be stored.
- The last verses of a chapter cannot come to the top, so an earlier one is kept for them.
- A place that is reached by an address or a bookmark and then not left is not kept.
- If the fonts come late, the kept place can move by a verse or two when the page is loaded again, or when an address is followed before they are there. The browser goes back to a height, not to a verse, and its correction for the moved text is not exact.
- A page closed within 200 ms after a scroll keeps the place before it.
