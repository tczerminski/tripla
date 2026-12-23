"""The page as its reader sees it, in a real browser.

The tests know only what can be seen, clicked, typed or stored. The few class names and ids
below stand for places on the screen that have no name of their own.
"""

import copy
import json
import re
from pathlib import Path

from playwright.sync_api import expect

from pages import PAGE

EMPTY = "file:///empty.html"
RED = "rgb(156, 42, 27)"
LIT = """red => {
  const cells = [...document.querySelectorAll('.k:not(.h):not(.end)')];
  return [...document.querySelectorAll('.w')]
    .filter(w => getComputedStyle(w).backgroundColor === red)
    .map(w => {
      const cell = w.closest('.k');
      const column = ['gr', 'pl', 'en', 'my'].find(c => cell.classList.contains(c));
      return [column, Math.floor(cells.indexOf(cell) / 3) + 1, w.textContent];
    });
}"""
# Everything on the page that reaches past an edge of the window. The thread between the
# columns is a drawing over the page and has the size of it.
OUTSIDE = """() => [...document.body.querySelectorAll('*:not(script):not(style):not(option)')]
  .filter(e => !e.closest('svg'))
  .filter(e => [...e.getClientRects()].some(r => r.width && r.height
    && (r.right > document.documentElement.clientWidth + 1 || r.left < -1)))
  .map(e => e.outerHTML.slice(0, 120))"""
# Two frames: whatever the page changes in answer to an event has been laid out and painted.
FRAMES = "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
# Counts what is written, because writing the same text again leaves no other trace.
SPY = """for (const name of ['setItem', 'removeItem', 'clear']) {
  const real = Storage.prototype[name];
  window.writes = [];
  Storage.prototype[name] = function (...args) {
    window.writes.push([name, ...args]);
    return real.apply(this, args);
  };
}"""
# Chromium can ask the reader where to save, also on a page opened from disk; no test could answer
# its window. So it is taken away, and saving is a download, as in Safari, Firefox and on phones.
# A test of that window puts its own in this place.
NO_SAVE_WINDOW = "delete window.showSaveFilePicker;"
# Two notes that the page keeps beside the work: the day of the last copy in a file, and where the
# reader stopped. They change with every saving and every scroll, and losing one loses no work.
SAVED, PLACE = "tripla-saved", "tripla-place"


def plain(text):
    """A word without the punctuation around it, as it is lit and shown in the bar."""
    return text.strip("“‘(.,;:·)’”—")


class Reader:
    def __init__(self, browser, width=1440, height=900, touch=False, script=None, zone=None):
        self.context = browser.new_context(
            viewport={"width": width, "height": height},
            has_touch=touch,
            reduced_motion="reduce",
            timezone_id=zone,
        )
        self.context.set_default_timeout(5000)
        self.context.add_init_script(SPY)
        self.context.add_init_script(NO_SAVE_WINDOW)
        self.requests = []
        self.context.on("request", lambda request: self.requests.append(request.url))
        self.context.route(lambda url: not url.startswith("file:"), lambda route: route.abort())
        self.context.route(
            EMPTY, lambda route: route.fulfill(content_type="text/html", body="<p>empty</p>")
        )
        self.errors = []
        self._start_page(script)

    def _start_page(self, script=None):
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        if script:
            self.page.add_init_script(script)

    def tab(self):
        """A second tab of the same browser: one storage, and nothing of the script given to
        the first. It is not opened yet."""
        other = copy.copy(self)
        other._start_page()
        return other

    def open(self, address="", page=PAGE):
        """Loads the page anew, also when only the part after # differs."""
        self.page.goto("about:blank")
        self.page.goto(page.as_uri() + address, wait_until="load")
        return self

    def go(self, address):
        """Changes the address of the open page and waits until the page has heard of it."""
        self.page.evaluate(
            """address => new Promise(done => {
              const old = location.href;
              addEventListener('hashchange', done, {once: true});
              location.hash = address;
              if (location.href === old) done();
            })""",
            address,
        )

    # Where the reader is

    @property
    def chapter_select(self):
        return self.page.get_by_role("combobox", name="Chapter")

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def expect_chapter(self, number, verses=None):
        expect(self.page).to_have_title(f"Tripla: John {number}")
        expect(self.chapter_select.locator("option:checked")).to_have_text(str(number))
        if verses:
            expect(self.page.locator(".k.gr:not(.h)")).to_have_count(verses)

    def scrolled(self):
        return self.page.evaluate("Math.round(scrollY)")

    def frames(self):
        self.page.evaluate(FRAMES)

    # A verse: its three cells, its words, its hints

    def cell(self, column, verse):
        return self.page.locator(f".k.{column}:not(.h)").nth(verse - 1)

    def texts(self, column):
        """The text of every verse in a column, with the number of the verse in front."""
        return self.page.locator(f".k.{column}:not(.h) .t").all_text_contents()

    def greek(self, verse, n):
        return self.cell("gr", verse).locator(".w").nth(n - 1)

    def field(self, verse):
        return self.page.get_by_label(f"My translation, verse {verse}", exact=True)

    def fields(self):
        """The text of every field of the own translation."""
        return self.page.locator(".k.my textarea").evaluate_all("all => all.map(t => t.value)")

    def hints_button(self, verse):
        name = re.compile(r"^(Show|Hide) (hint|\d+ hints)$")
        return self.cell("my", verse).get_by_role("button", name=name)

    def hint(self, verse, n=1):
        return self.cell("my", verse).locator(".hint").nth(n - 1)

    def shown_verses(self):
        """The verses whose published translation is open."""
        names = self.page.locator(".eye").evaluate_all("all => all.map(e => e.ariaLabel)")
        return [int(name.split()[-1]) for name in names if name.startswith("Hide")]

    # What is lit and what the bar says

    def lit(self, column=None):
        """The lit words as (verse, word) of one column, or as (column, verse, word)."""
        lit = [tuple(word) for word in self.page.evaluate(LIT, RED)]
        return lit if column is None else [word[1:] for word in lit if word[0] == column]

    def lit_by_frame(self, column, frames=12):
        """The lit words of a column in each of the next frames."""
        by_frame = self.page.evaluate(
            f"""async ([red, frames]) => {{
              const lit = {LIT};
              const seen = [];
              for (let i = 0; i < frames; i++) {{
                await new Promise(requestAnimationFrame);
                seen.push(lit(red));
              }}
              return seen;
            }}""",
            [RED, frames],
        )
        return [[tuple(word[1:]) for word in lit if word[0] == column] for lit in by_frame]

    @property
    def bar(self):
        return self.page.locator("#info")

    def bar_words(self):
        """The Greek words the bar describes, without the punctuation around them."""
        return [plain(word) for word in self.bar.locator("strong").all_text_contents()]

    def in_focus(self):
        """The name of the focused element, or None when nothing has the focus."""
        return self.page.evaluate("""() => {
          const e = document.activeElement;
          return e && e !== document.body ? e.ariaLabel || e.textContent.trim() || e.tagName : null;
        }""")

    def rest(self):
        """Takes the mouse off the text, to where it points at no word."""
        self.page.mouse.move(2, 2)
        self.frames()

    def choose(self, verse, n):
        """Chooses a Greek word that is not chosen yet."""
        self.greek(verse, n).click()
        self.rest()

    def box(self, locator):
        box = locator.bounding_box()
        assert box, "it is not on the screen"
        return box

    def put_just_above_the_bar(self, locator):
        """Scrolls until the element ends where the bar begins."""
        gap = self.box(locator)
        gap = gap["y"] + gap["height"] - self.box(self.bar)["y"]
        self.page.evaluate("by => scrollBy(0, by)", gap + 1)
        self.frames()
        box = self.box(locator)
        assert -3 <= box["y"] + box["height"] - self.box(self.bar)["y"] <= 0
        return box

    # The dialog about the reader's work, and files

    @property
    def dialog(self):
        return self.page.get_by_role("dialog")

    def in_dialog(self, name):
        return self.dialog.get_by_role("button", name=name, exact=True)

    def expect_dialog(self, title, *texts):
        """The dialog that is open has this title and says all of these."""
        expect(self.dialog.get_by_role("heading")).to_have_text(re.compile(f"^{re.escape(title)}"))
        for text in texts:
            expect(self.dialog).to_contain_text(text)

    def my_work(self):
        self.button("My work").click()
        self.expect_dialog("My work")
        return self

    def choose_file(self, file, button="Open from file"):
        """Chooses a file in the window that this button of the dialog opens. The file is given
        as its text, as its bytes, or as what its JSON holds."""
        if not isinstance(file, bytes):
            file = (file if isinstance(file, str) else json.dumps(file)).encode()
        with self.page.expect_file_chooser() as chosen:
            self.in_dialog(button).click()
        # A browser says nothing when the file chosen is the one that is still there.
        assert chosen.value.element.evaluate("input => input.files.length") == 0
        chosen.value.set_files({"name": "work.txt", "mimeType": "text/plain", "buffer": file})

    def save_file(self, button="Save to file"):
        """Clicks this button of the dialog and waits for a download; returns the name of the
        saved file and its text."""
        with self.page.expect_download() as saved:
            self.in_dialog(button).click()
        text = Path(saved.value.path()).read_bytes().decode("utf-8")
        return saved.value.suggested_filename, text

    # Storage

    def storage(self):
        """Everything stored but the two notes."""
        all_of_it = self.page.evaluate("Object.fromEntries(Object.entries(localStorage))")
        return {k: text for k, text in all_of_it.items() if k not in (SAVED, PLACE)}

    def note(self, key):
        """One of the two notes, or None."""
        return self.page.evaluate(
            "key => Object.fromEntries(Object.entries(localStorage))[key]", key
        )

    def record(self, chapter):
        return json.loads(self.storage()[f"tripla-john-{chapter}"])

    def seed(self, records):
        """Fills an empty storage before the page is opened, from an empty page beside it:
        a browser keeps one storage for all pages opened from disk."""
        self.page.goto(EMPTY)
        self.page.evaluate(
            "all => { localStorage.clear(); for (const k in all) localStorage.setItem(k, all[k]) }",
            {k: v if isinstance(v, str) else json.dumps(v) for k, v in records.items()},
        )
        return self

    def writes(self):
        """What the page has written since it was loaded, but for the two notes."""
        return [w for w in self.page.evaluate("window.writes") if w[1:2] not in ([SAVED], [PLACE])]

    def notes(self, key):
        """What the page has written into one of the two notes since it was loaded."""
        return [w[2] for w in self.page.evaluate("window.writes") if w[:2] == ["setItem", key]]
