import pytest
from playwright.sync_api import Error, sync_playwright

from exercises import KEY, seeded
from pages import gospel
from reader import Reader
from review import TODAY, ZONE, Lesson, Review


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error as error:
            # Never a skip: the page would go untested without anyone noticing.
            pytest.fail(
                "The page tests need a Chromium that fits this version of Playwright. Add it "
                "with 'uv run --no-project --with playwright playwright install chromium', or "
                "name a version whose Chromium is already here, as '--with playwright==1.62.0' "
                f"for build 1234.\n{error}",
                pytrace=False,
            )
        yield browser
        browser.close()


@pytest.fixture
def reader(browser):
    """Opens readers with a storage of their own; none may meet an error of the page."""
    opened = []

    def new(**options):
        opened.append(Reader(browser, **options))
        return opened[-1]

    yield new
    errors = [error for one in opened for error in one.errors]
    for one in opened:
        one.context.close()
    assert errors == []


@pytest.fixture(scope="session")
def john():
    return gospel()


@pytest.fixture(scope="session")
def lesson(john):
    return Lesson(john)


@pytest.fixture
def review(reader, lesson):
    """Opens the page on a day, with these items and this count of the day in its record, and
    with other records beside it."""

    def new(
        items=None,
        today=None,
        address="#6",
        day=TODAY,
        hour=12,
        zone=ZONE,
        beside=None,
        **options,
    ):
        r = reader(**{"script": seeded(1), "zone": zone, **options})
        check = Review(r, lesson, zone).set_time(day, hour)
        records = dict(beside or {})
        if items is not None:
            records[KEY] = {"items": items, "today": today or [day.isoformat(), 0]}
        if records:
            r.seed(records)
        r.open(address)
        return check

    return new
