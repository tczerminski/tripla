import pytest
from playwright.sync_api import Error, sync_playwright

from pages import gospel
from reader import Reader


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
