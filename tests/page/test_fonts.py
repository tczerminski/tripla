"""The fonts arrive after the page is drawn and move the text. The other tests have no network, so
they never see it; here the fonts come when the test says so."""

import base64

import pytest
from playwright.sync_api import expect

from pages import PAGE
from reader import PLACE, Reader
from test_place import expect_place, stop_at, top_of

# A font made for this test, so without a licence: α, ι and ο as gaps nine tenths of the size wide,
# and nothing else. A line then holds fewer words, and the text grows by more than a verse. Made
# with fontTools.fontBuilder.FontBuilder(1000), ascent 800, descent -200, flavor "woff".
WIDE = base64.b64decode(
    "d09GRgABAAAAAAIIAAoAAAAAAjwAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAABPUy8yAAABXAAAACUAAABgRSdGh2Nt"
    "YXAAAAGMAAAANAAAAEQDywfZZ2x5ZgAAAcgAAAABAAAAAQAAAABoZWFkAAAA9AAAADYAAAA2XxZA4GhoZWEAAAEs"
    "AAAAGgAAACQDIgK/aG10eAAAAYQAAAAIAAAACAOEAABsb2NhAAABwAAAAAYAAAAGAAAAAG1heHAAAAFIAAAAEwAA"
    "ACAAAwACbmFtZQAAAcwAAAAtAAAAPACcX8hwb3N0AAAB/AAAAAwAAAAgAAMAAAABAAAAAQAARva5jF8PPPUAAwPo"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAwACAAAAAAAAeJxjYGRgYFb4bwEkWxgggJEBFTABADYGAeYAAHic"
    "Y2BkYGBgYoABBAsKAACXAAYAeJxjYGZuYZzAwMrAwkAYNCBz7IGAgYF5I/N+nOoVGBgA0soENwAAAAAAAAADhAAA"
    "eJxjYGBgYmBgYAZiESDJCKZZGAyANAcQAuWYNzLvZN7//z+C9Sfgj8cfJ7BaMAAAFtsMpwAAAAAAAAAAAAAAAHic"
    "Y2BgYGEwY2BkAAFGMA1hM4F5zAyMLJxAmgkIIWwQiyU8iCGcIQgAFkoBxAAAAHicY2BmwAsAAH0ABA=="
)
STYLES = "".join(
    f"@font-face {{ font-family: '{family}'; font-display: swap;"
    f" src: url(https://fonts.gstatic.com/wide.woff?{family[0]}); }}"
    for family in ("Cardo", "Alegreya Sans")
)
# Chromium moves the window along with the text, most of the time by the right amount. A browser
# that does not is shown here by its absence.
NOT_ALONG = "* { overflow-anchor: none; }"
WIDTHS = [375, 1440]
KEPT = "6:44"


class LateFonts:
    """Opens the page and holds back its fonts until arrive()."""

    def __init__(self, r, along=True):
        self.r, self.page = r, r.page
        styles = STYLES if along else STYLES + NOT_ALONG
        self.held, self.here = [], False
        r.context.route(
            lambda url: url.startswith("https://fonts.googleapis.com/"),
            lambda route: route.fulfill(content_type="text/css", body=styles),
        )
        r.context.route(lambda url: url.startswith("https://fonts.gstatic.com/"), self._asked)

    def _asked(self, route):
        if self.here:
            self.send(route)
        else:
            self.held.append(route)

    def send(self, route):
        headers = {"access-control-allow-origin": "*"}
        route.fulfill(content_type="font/woff", headers=headers, body=WIDE)

    def open(self, address=""):
        self.held, self.here = [], False
        self.page.goto("about:blank")
        # The page is loaded only when its fonts are.
        with self.page.expect_request(lambda request: "wide.woff" in request.url):
            self.page.goto(PAGE.as_uri() + address, wait_until="domcontentloaded")
        self.r.frames()
        return self

    def arrive(self):
        """Lets the fonts come, and waits until the page has done all that it does then."""
        before = self.place_of_verse_44()
        self.here = True
        for route in self.held:
            self.send(route)
        # Asked for later than by the page, so told later.
        self.page.evaluate("document.fonts.ready.then(() => {})")
        self.r.frames()
        self.settle()
        # Else this font would move too little to show anything.
        assert self.place_of_verse_44() - before > self.r.box(self.r.cell("gr", 43))["height"]

    def settle(self):
        """The page writes the place a moment after a scroll. Timers of one page go off in the
        order of their time, so after this one nothing is left to be written."""
        self.page.evaluate("new Promise(done => setTimeout(done, 1000))")

    def place_of_verse_44(self):
        return self.r.cell("gr", 44).evaluate("e => e.getBoundingClientRect().top + scrollY")

    def verse_at_the_top(self):
        """The first verse that is not all above the line where an address puts one."""
        line = self.place_of_verse_44() - top_of(self.r, 44)
        bottoms = self.page.locator(".k.gr:not(.h)").evaluate_all(
            "all => all.map(e => e.getBoundingClientRect().bottom)"
        )
        return next(n for n, bottom in enumerate(bottoms, 1) if bottom > line + 2)


@pytest.fixture
def late(reader):
    def new(kept=None, along=True, **options):
        r = reader(**options)
        return LateFonts(r.seed({PLACE: kept} if kept else {}), along)

    return new


# Nobody touches the page


@pytest.mark.parametrize("along", [True, False])
@pytest.mark.parametrize("width", WIDTHS)
def test_the_fonts_do_not_move_the_place_of_a_page_nobody_touched(late, width, along):
    fonts = late(KEPT, along, width=width)
    # A verse with every visit would soon be a chapter.
    for _ in range(3):
        fonts.open()
        assert fonts.verse_at_the_top() == 44
        fonts.arrive()
        assert fonts.verse_at_the_top() == 44
        assert fonts.r.note(PLACE) == KEPT


@pytest.mark.parametrize("along", [True, False])
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("kept", [None, "3:16"])
def test_the_verse_of_an_address_stays_at_the_top_when_the_fonts_arrive(late, width, kept, along):
    fonts = late(kept, along, width=width).open("#6:44")
    assert fonts.verse_at_the_top() == 44
    fonts.arrive()
    assert fonts.verse_at_the_top() == 44
    # Opening alone keeps nothing, and the fonts are no reader.
    assert fonts.r.note(PLACE) == kept


@pytest.mark.parametrize("width", WIDTHS)
def test_fonts_that_arrive_one_by_one_are_no_reader(late, width):
    # Between the two the browser has time to scroll along with the text and to report it, and
    # only after the last one does the page go back to its verse.
    fonts = late("3:16", width=width).open("#6:44")
    greek, other = sorted(fonts.held, key=lambda route: route.request.url, reverse=True)
    before = fonts.place_of_verse_44()
    fonts.send(greek)
    fonts.page.wait_for_function("[...document.fonts].some(font => font.status === 'loaded')")
    fonts.r.frames()
    assert fonts.place_of_verse_44() > before
    fonts.send(other)
    fonts.page.evaluate("document.fonts.ready.then(() => {})")
    fonts.settle()
    assert fonts.r.notes(PLACE) == []
    assert fonts.r.note(PLACE) == "3:16"
    assert fonts.verse_at_the_top() == 44


# The reader was faster than the fonts


def by_wheel(page):
    page.mouse.move(200, 500)
    # Not further than the top: a wheel that still turns would hide a page that jumps back.
    page.mouse.wheel(0, -page.evaluate("scrollY"))


def by_key(page):
    page.keyboard.press("Home")


def by_touch(page):
    session = page.context.new_cdp_session(page)
    # Down the screen with a finger, again and again: the text follows it.
    for _ in range(4):
        session.send(
            "Input.synthesizeScrollGesture",
            {"x": 150, "y": 200, "yDistance": 9000, "speed": 90000, "gestureSourceType": "touch"},
        )


def by_scrollbar(page):
    size = page.viewport_size
    x, y = size["width"] - 5, page.evaluate("scrollY / document.body.scrollHeight * innerHeight")
    page.mouse.move(x, y + 8)
    page.mouse.down()
    page.mouse.move(x, 1, steps=5)
    page.mouse.up()


def by_other_means(page):
    # Find in page, a screen reader, or a scrollbar of the system: the page hears of the scroll
    # and of nothing else.
    page.evaluate("scrollTo(0, 0)")


@pytest.fixture(scope="module")
def browser_with_scrollbars(browser):
    """Without its window, Chromium hides them."""
    shown = browser.browser_type.launch(ignore_default_args=["--hide-scrollbars"])
    yield shown
    shown.close()


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("scroll", [by_wheel, by_key, by_touch, by_scrollbar, by_other_means])
def test_a_reader_who_has_scrolled_is_not_taken_back_when_the_fonts_arrive(
    browser_with_scrollbars, width, scroll
):
    r = Reader(browser_with_scrollbars, width=width, touch=scroll is by_touch).seed({PLACE: KEPT})
    try:
        fonts = LateFonts(r).open()
        assert fonts.verse_at_the_top() == 44
        scroll(r.page)
        r.page.wait_for_function("scrollY === 0")
        fonts.arrive()
        assert r.scrolled() == 0
        assert r.note(PLACE) == "6:1"
        expect(r.page).to_have_title("Tripla: John 6")
        assert r.errors == []
    finally:
        r.context.close()


@pytest.mark.parametrize("width", WIDTHS)
def test_the_verse_that_is_being_read_stays_when_the_fonts_arrive(late, width):
    fonts = late(KEPT, width=width).open()
    # Far down, where all the verses above have grown.
    stop_at(fonts.r, 60)
    expect_place(fonts.r, "6:60")
    fonts.arrive()
    assert fonts.verse_at_the_top() == 60
    assert fonts.r.note(PLACE) == "6:60"


def test_a_scroll_right_after_going_to_a_place_is_the_reader_s(late):
    fonts = late(KEPT).open("#6")
    # Back at once to where the page was opened: seen from there, nothing has been scrolled.
    fonts.page.evaluate("""() => new Promise(done => {
      addEventListener('hashchange', () => { scrollTo(0, 0); done() }, {once: true});
      location.hash = '#6:20';
    })""")
    fonts.arrive()
    assert fonts.r.scrolled() == 0


# Loaded again, back and forward


@pytest.mark.parametrize("when", ["before the fonts", "after the fonts"])
def test_a_page_loaded_again_stays_where_it_was_read(late, when):
    # Its address still names the verse it was opened at, long after the reader has gone on.
    fonts = late().open("#6:44")
    if when == "after the fonts":
        fonts.arrive()
    stop_at(fonts.r, 20)
    expect_place(fonts.r, "6:20")
    fonts.held, fonts.here = [], False
    with fonts.page.expect_request(lambda request: "wide.woff" in request.url):
        fonts.page.reload(wait_until="domcontentloaded")
    fonts.arrive()
    # The browser goes back to a height, and the text is higher or lower by now.
    assert abs(fonts.verse_at_the_top() - 20) <= 4
    chapter, verse = map(int, fonts.r.note(PLACE).split(":"))
    assert chapter == 6 and abs(verse - 20) <= 4


def test_back_and_forward_lead_to_their_chapters_around_the_fonts(late):
    fonts = late("11:11").open("#6:44")
    r = fonts.r
    r.go("#8:16")
    r.expect_chapter(8)
    # The page is not loaded without its fonts, so that is not waited for.
    r.page.go_back(wait_until="commit")
    r.expect_chapter(6)
    expect_place(r, KEPT)
    r.page.go_forward(wait_until="commit")
    r.expect_chapter(8)
    expect_place(r, "8:16")
    fonts.arrive()
    r.expect_chapter(8)
    assert r.note(PLACE).startswith("8:")
    r.page.go_back()
    r.expect_chapter(6)
    r.frames()
    assert fonts.verse_at_the_top() == 44
    r.page.go_forward()
    r.expect_chapter(8)
    r.frames()
    fonts.settle()
    assert r.note(PLACE) == "8:16"
