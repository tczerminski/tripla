"""Choosing where the file is saved, in browsers that have a "Save as" window for it. The page
then knows whether the file is there, and may replace the work only when it is."""

import json

import pytest
from playwright.sync_api import expect

from test_files import (
    HERE,
    OTHER,
    assert_replaced,
    cannot_store,
    close,
    content,
    contents,
    key,
    records,
    unreadable,
)
from test_saved import BLOCKED, expect_notice

# Stands in for the window and for the file behind it. window.plan says how it goes: the name
# the reader chooses; the stage that fails and the name of its error; the stage at which all
# waits until the test calls letGo(). The stages are "window", "create", "write" and "close".
# window.asked holds what the page asked for, window.files what was written and closed.
SAVE_WINDOW = """window.plan = PLAN;
window.asked = [];
window.files = [];
window.reached = null;
{
  const stage = async name => {
    if (plan.wait === name) {
      await new Promise(go => { window.letGo = go; window.reached = name });
      window.reached = null;
    }
    if (plan.fails === name) throw new DOMException('no', plan.error);
  };
  window.showSaveFilePicker = async options => {
    // The browser opens the window only in answer to a click.
    asked.push({...options, clicked: navigator.userActivation.isActive});
    const name = plan.name;
    await stage('window');
    return {
      kind: 'file',
      name,
      createWritable: async () => {
        await stage('create');
        const parts = [];
        const stream = new WritableStream({
          write: async part => { await stage('write'); parts.push(part.data ?? part) },
          close: async () => {
            await stage('close');
            files.push([name, await new Blob(parts).text()]);
          },
        });
        stream.write = async part => {
          const writer = stream.getWriter();
          try { await writer.write(part) } finally { writer.releaseLock() }
        };
        return stream;
      },
    };
  };
}"""
CHOSEN = "moja praca <img src=x onerror=boom()> &amp;.txt"
FAILURES = [
    ("window", "SecurityError"),
    ("window", "NotAllowedError"),
    ("create", "NotAllowedError"),
    ("write", "QuotaExceededError"),
    # Here it does not mean that the reader has closed the window: the browser gave up.
    ("write", "AbortError"),
    ("close", "AbortError"),
    ("close", "InvalidStateError"),
]
STAGES = ["window", "create", "write", "close"]
WORK = {n: content(HERE[key(n)]) for n in (1, 6, 10)}
QUESTION = "Save your current work first?"


def window(**plan):
    return SAVE_WINDOW.replace("PLAN", json.dumps({"name": CHOSEN} | plan))


def change_plan(r, **plan):
    r.page.evaluate("plan => { Object.assign(window.plan, plan) }", plan)


@pytest.fixture
def saver(reader):
    """Opens John 6 with work in three chapters, in a browser with this window."""

    def new(script="", **plan):
        r = reader(script=window(**plan) + script).seed(HERE)
        r.downloads = []
        r.page.on("download", lambda download: r.downloads.append(download))
        return r.open("#6")

    return new


def files(r):
    """The files that were written and closed, as (name, text)."""
    return [tuple(file) for file in r.page.evaluate("files")]


def held_at(r, stage):
    r.page.wait_for_function("stage => window.reached === stage", arg=stage)
    r.frames()


def let_go(r):
    r.page.evaluate("letGo()")


def about_to_open(r, file=OTHER):
    r.my_work().choose_file(file)
    r.expect_dialog(QUESTION, "3 chapters, 5 verses")


def assert_untouched(r, before):
    assert r.writes() == []
    assert r.storage() == before
    assert r.fields()[:4] == ["Potem odszedł", "", "trzeci", ""]
    assert r.shown_verses() == [2]


def assert_file_holds(text, work):
    assert contents(json.loads(text)["chapters"]) == work


# "Save to file"


def test_the_reader_chooses_the_place_and_is_told_that_the_file_is_saved(saver):
    r = saver()
    r.page.clock.set_fixed_time("2026-12-22T16:00:00Z")
    before = r.storage()
    r.my_work()
    buttons = r.dialog.get_by_role("button").all_text_contents()
    r.in_dialog("Save to file").click()
    r.expect_dialog("My work", f"Saved: {CHOSEN}.")
    expect(r.dialog.locator("img")).to_have_count(0)
    # The same dialog as before, with no button more.
    assert r.dialog.get_by_role("button").all_text_contents() == buttons
    [asked] = r.page.evaluate("asked")
    assert asked["clicked"]
    assert asked["suggestedName"] == "tripla-john-2026-12-22.txt"
    assert ".txt" in asked["types"][0]["accept"]["text/plain"]
    [(_, text)] = files(r)
    assert_file_holds(text, WORK)
    assert_untouched(r, before)
    assert r.downloads == []
    # What a download would have held, to the letter.
    change_plan(r, fails="window", error="SecurityError")
    assert r.save_file() == ("tripla-john-2026-12-22.txt", text)


@pytest.mark.parametrize("stage", STAGES)
def test_saved_is_not_said_before_the_file_is_closed(saver, stage):
    r = saver(wait=stage)
    r.my_work().in_dialog("Save to file").click()
    held_at(r, stage)
    expect(r.dialog).not_to_contain_text("Saved:")
    let_go(r)
    r.expect_dialog("My work", f"Saved: {CHOSEN}.")
    assert len(files(r)) == 1


@pytest.mark.parametrize("stage", STAGES)
def test_my_work_stays_closed_when_the_reader_left_while_it_was_being_saved(saver, stage):
    r = saver(wait=stage)
    before = r.storage()
    r.my_work().in_dialog("Save to file").click()
    held_at(r, stage)
    close(r)
    let_go(r)
    # The file is still written, but the dialog does not come back over the text.
    r.page.wait_for_function("files.length === 1")
    r.frames()
    expect(r.dialog).to_have_count(0)
    assert_untouched(r, before)


def test_a_window_closed_without_saving_is_no_error(saver):
    r = saver(fails="window", error="AbortError")
    before = r.storage()
    said = r.my_work().dialog.text_content()
    r.in_dialog("Save to file").click()
    r.page.wait_for_function("asked.length === 1")
    r.frames()
    assert r.dialog.text_content() == said
    assert_untouched(r, before)
    assert (r.downloads, files(r)) == ([], [])
    # And it can be opened again.
    change_plan(r, fails=None)
    r.in_dialog("Save to file").click()
    r.expect_dialog("My work", f"Saved: {CHOSEN}.")


@pytest.mark.parametrize(("stage", "error"), FAILURES)
def test_a_file_that_could_not_be_written_is_downloaded(saver, stage, error):
    r = saver(fails=stage, error=error)
    before = r.storage()
    r.my_work()
    name, text = r.save_file()
    r.expect_dialog("My work", f"Saving {name}. Look for it in your downloads.")
    expect(r.dialog).not_to_contain_text("Saved:")
    assert len(r.page.evaluate("asked")) == 1
    assert_file_holds(text, WORK)
    assert_untouched(r, before)


def test_a_saved_file_is_no_reason_to_stop_warning(saver):
    # Neither about a chapter that could not be read nor about work that is not stored.
    r = saver(unreadable(10))
    r.page.evaluate(f"() => {{ {BLOCKED['full']} }}")
    r.field(5).fill("nowy")
    expect_notice(r, 6)
    r.my_work().in_dialog("Save to file").click()
    missing = "John 10 could not be read and is not in the file."
    r.expect_dialog("My work", f"Saved: {CHOSEN}.", missing)
    expect_notice(r, 6)
    [(_, text)] = files(r)
    assert json.loads(text)["chapters"]["6"]["mine"][4] == "nowy"


# "Save and open"


@pytest.mark.parametrize("stage", STAGES)
def test_the_other_file_is_opened_as_soon_as_this_one_is_closed_and_not_before(saver, stage):
    r = saver(wait=stage)
    before = r.storage()
    about_to_open(r)
    r.in_dialog("Save and open").click()
    held_at(r, stage)
    assert files(r) == []
    assert_untouched(r, before)
    let_go(r)
    # The page knows that the file is there, so it does not ask.
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    [(_, text)] = files(r)
    assert_file_holds(text, WORK)
    assert_replaced(r, OTHER)
    assert r.downloads == []


def test_a_window_closed_without_saving_leads_back_to_the_question(saver):
    r = saver(fails="window", error="AbortError")
    before = r.storage()
    about_to_open(r)
    r.in_dialog("Save and open").click()
    r.page.wait_for_function("asked.length === 1")
    r.frames()
    r.expect_dialog(QUESTION, "3 chapters, 5 verses", "3 chapters, 4 verses")
    assert_untouched(r, before)
    assert (r.downloads, files(r)) == ([], [])
    change_plan(r, fails=None)
    r.in_dialog("Save and open").click()
    r.expect_dialog("Opened")
    assert_file_holds(files(r)[0][1], WORK)
    assert_replaced(r, OTHER)


@pytest.mark.parametrize(("stage", "error"), FAILURES)
def test_after_a_failure_the_reader_is_asked_whether_the_download_is_there(saver, stage, error):
    r = saver(fails=stage, error=error)
    before = r.storage()
    about_to_open(r)
    name, text = r.save_file("Save and open")
    r.expect_dialog("Is the file saved?", name)
    assert len(r.page.evaluate("asked")) == 1
    r.frames()
    assert_untouched(r, before)
    assert files(r) == []
    assert_file_holds(text, WORK)
    r.in_dialog("Cancel").click()
    expect(r.dialog).to_have_count(0)
    assert_untouched(r, before)
    about_to_open(r)
    r.save_file("Save and open")
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog("Opened")
    assert_replaced(r, OTHER)


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("chapter", [6, 10])
def test_work_changed_while_the_file_was_being_saved_is_not_replaced(saver, stage, chapter):
    r = saver(wait=stage)
    about_to_open(r)
    r.in_dialog("Save and open").click()
    held_at(r, stage)
    r.tab().open(f"#{chapter}").field(5).fill("później")
    before = r.storage()
    let_go(r)
    r.expect_dialog(QUESTION, "3 chapters, 6 verses", "3 chapters, 4 verses")
    assert r.writes() == []
    assert r.storage() == before
    # Saved once more, now with the change.
    changed = {n: work for n, work in contents(records(r)).items() if n in WORK}
    assert changed[chapter][0][4] == "później"
    change_plan(r, wait=None)
    r.in_dialog("Save and open").click()
    r.expect_dialog("Opened")
    assert_file_holds(files(r)[-1][1], changed)
    assert_replaced(r, OTHER)


@pytest.mark.parametrize("stage", ["window", "close"])
def test_work_changed_before_a_failure_is_in_the_download_or_is_asked_about(saver, stage):
    r = saver(wait=stage, fails=stage, error="NotAllowedError")
    about_to_open(r)
    r.in_dialog("Save and open").click()
    held_at(r, stage)
    r.tab().open("#10").field(5).fill("później")
    before = r.storage()
    with r.page.expect_download() as saved:
        let_go(r)
    r.expect_dialog("Is the file saved?")
    assert r.storage() == before
    with open(saved.value.path(), encoding="utf-8") as file:
        whole = "później" in file.read()
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog("Opened" if whole else QUESTION)
    if not whole:
        assert r.storage() == before


@pytest.mark.parametrize("stage", STAGES)
def test_leaving_while_the_file_is_being_saved_replaces_nothing(saver, stage):
    r = saver(wait=stage)
    before = r.storage()
    about_to_open(r)
    r.in_dialog("Save and open").click()
    held_at(r, stage)
    close(r)
    let_go(r)
    r.page.wait_for_function("files.length === 1")
    r.frames()
    expect(r.page.get_by_text("Your translation is now what the file holds")).to_have_count(0)
    assert_untouched(r, before)


@pytest.mark.parametrize(
    ("button", "end"), [("Save to file", "My work"), ("Save and open", "Opened")]
)
@pytest.mark.parametrize("stage", ["window", "close"])
def test_a_second_click_saves_and_opens_nothing_twice(saver, button, end, stage):
    r = saver(wait=stage)
    if button == "Save and open":
        about_to_open(r)
    else:
        r.my_work()
    clicked = r.in_dialog(button)
    clicked.evaluate("button => { button.click(); button.click() }")
    held_at(r, stage)
    # The button may be gone or out of use by now.
    if clicked.count() and clicked.is_enabled():
        clicked.click()
    r.frames()
    assert len(r.page.evaluate("asked")) == 1
    change_plan(r, wait=None)
    let_go(r)
    r.expect_dialog(end, "Saved:" if end == "My work" else "3 chapters, 4 verses")
    r.frames()
    assert len(r.page.evaluate("asked")) == len(files(r)) == 1
    assert r.downloads == []
    keys = [write[1] for write in r.writes()]
    assert len(keys) == len(set(keys))
    r.expect_dialog(end)


def test_a_saved_copy_does_not_make_a_file_fit(saver):
    r = saver()
    r.page.evaluate(f"() => {{ {BLOCKED['full']} }}")
    before = r.storage()
    about_to_open(r)
    r.in_dialog("Save and open").click()
    cannot_store(r)
    assert_file_holds(files(r)[0][1], WORK)
    assert_untouched(r, before)


@pytest.mark.parametrize("stage", STAGES)
def test_a_chapter_missing_from_the_saved_file_is_not_replaced(saver, stage):
    r = saver(unreadable(10), wait=stage)
    before = r.storage()
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION, "2 chapters, 4 verses")
    r.in_dialog("Save and open").click()
    held_at(r, stage)
    # The storage recovers just in time for the opening.
    r.page.evaluate("window.unreadable = []")
    let_go(r)
    r.expect_dialog(QUESTION, "3 chapters, 5 verses")
    assert_untouched(r, before)
    change_plan(r, wait=None)
    r.in_dialog("Save and open").click()
    r.expect_dialog("Opened")
    assert_file_holds(files(r)[-1][1], WORK)


def test_a_chapter_that_stays_out_of_reach_is_not_replaced_after_saving(saver):
    r = saver(unreadable(10))
    before = r.storage()
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION, "2 chapters, 4 verses")
    r.in_dialog("Save and open").click()
    cannot_store(r)
    assert_untouched(r, before)


# The next reads of the record of chapter 10 fail, as many as window.failing says.
FAILING_READS = """
window.failing = 0;
{
  const realGet = Storage.prototype.getItem;
  Storage.prototype.getItem = function (key) {
    if (key === 'tripla-john-10' && window.failing > 0) {
      window.failing--;
      throw new DOMException('denied', 'SecurityError');
    }
    return realGet.call(this, key);
  };
}"""


@pytest.mark.parametrize("way", ["without saving", "after the download", "after the save window"])
def test_a_chapter_out_of_reach_at_the_answer_is_not_replaced_by_what_was_known_of_it(saver, way):
    # The page has read chapter 10 before, so it holds a text of it. That text is old by now:
    # another tab has saved a newer one, and the one read that would show it fails.
    r = saver(FAILING_READS)
    about_to_open(r)
    if way == "after the download":
        change_plan(r, fails="window", error="SecurityError")
        r.save_file("Save and open")
        r.expect_dialog("Is the file saved?")
    elif way == "after the save window":
        change_plan(r, wait="close")
        r.in_dialog("Save and open").click()
        held_at(r, "close")
    r.tab().open("#10").field(5).fill("później")
    # The tabs may be separate processes: the new text has to be here before the reads fail.
    r.page.wait_for_function("localStorage.getItem('tripla-john-10').includes('później')")
    before = r.storage()
    r.page.evaluate("window.failing = 1")
    if way == "without saving":
        r.in_dialog("Open without saving").click()
    elif way == "after the download":
        r.in_dialog("It is there, open the other file").click()
    else:
        let_go(r)
    cannot_store(r)
    assert r.page.evaluate("window.failing") == 0
    close(r)
    assert_untouched(r, before)
    assert contents(records(r))[10][0] == ["", "dziesiąty", "", "", "później"]
