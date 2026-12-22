"""A file replaces only the work that the reader was asked about, and only when the reader is
there to be asked: storages that recover, files read slowly, other tabs, and the dialog itself."""

import json
import re

import pytest
from playwright.sync_api import expect

from test_files import (
    FAILED,
    HERE,
    OTHER,
    SHARE,
    assert_put_back,
    assert_replaced,
    cannot_store,
    close,
    content,
    contents,
    fail_at,
    file_of,
    key,
    records,
    refused,
    unreadable,
)
from test_saved import BLOCKED, faulty

QUESTION = "Save your current work first?"


# Only what the question showed


# The first reads of the record of chapter 6 fail, as many as window.left says at the start.
RECOVERS = """window.left = LEFT;
const realGet = Storage.prototype.getItem;
Storage.prototype.getItem = function (key) {
  if (key === 'tripla-john-6' && window.left > 0) {
    window.left--;
    throw new DOMException('denied', 'SecurityError');
  }
  return realGet.call(this, key);
};"""


@pytest.mark.parametrize("way", ["Open without saving", "Save and open"])
@pytest.mark.parametrize("others", [False, True], ids=["only that chapter", "others too"])
def test_a_storage_that_recovers_at_any_moment_loses_nothing_in_silence(reader, others, way):
    here = {key(6): HERE[key(6)]} | ({key(1): HERE[key(1)]} if others else {})
    whole = "2 chapters, 4 verses" if others else "1 chapter, 2 verses"
    ends = set()
    for left in range(1, 11):
        r = reader(script=RECOVERS.replace("LEFT", str(left))).seed(here).open("#1")
        before = r.storage()
        r.my_work().choose_file(OTHER)
        title = r.dialog.get_by_role("heading")
        asked = copy = ""
        # Asked again when the work turns out to be another, so twice at the most.
        for _ in range(3):
            expect(title).to_have_text(re.compile("^(Save your|Opened|The file could not)"))
            if not title.text_content().startswith("Save your"):
                break
            asked = r.dialog.text_content()
            if way == "Save and open":
                _, copy = r.save_file(way)
                r.in_dialog("It is there, open the other file").click()
            else:
                r.in_dialog(way).click()
        ends.add(title.text_content().split()[0])
        if title.text_content().startswith("Opened"):
            # The reader knew of the chapter, or has it in a file.
            if way == "Save and open":
                assert copy and 6 in contents(json.loads(copy)["chapters"]), left
            else:
                assert whole in asked, left
        else:
            cannot_store(r)
            assert r.storage() == before, left
        r.context.close()
    # Both ends were reached: a storage soon well again, and one that stayed out of reach.
    assert ends == {"Opened", "The"}


def test_with_nothing_but_an_unreadable_chapter_a_file_is_refused_at_once(reader):
    r = reader(script=unreadable(6)).seed({key(6): HERE[key(6)]}).open("#1")
    before = r.storage()
    r.my_work().choose_file(OTHER)
    cannot_store(r)
    assert r.storage() == before
    # When it can be read, it is asked about like any other work.
    close(r)
    r.page.evaluate("window.unreadable = []")
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION, "1 chapter, 2 verses")


def test_a_chapter_that_can_be_read_again_is_asked_about(reader):
    r = reader(script=unreadable(6)).seed(HERE).open("#1")
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION, "2 chapters, 3 verses")
    before = r.storage()
    r.page.evaluate("window.unreadable = []")
    r.in_dialog("Open without saving").click()
    r.expect_dialog(QUESTION, "3 chapters, 5 verses")
    assert r.writes() == []
    assert r.storage() == before
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened")
    assert_replaced(r, OTHER)


def test_a_chapter_missing_from_the_copy_is_asked_about_when_it_can_be_read(reader):
    r = reader(script=unreadable(6)).seed(HERE).open("#1")
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION)
    r.save_file("Save and open")
    before = r.storage()
    r.page.evaluate("window.unreadable = []")
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog(QUESTION, "3 chapters, 5 verses")
    assert r.storage() == before


@pytest.mark.parametrize("change", ["a new verse", "another text"])
def test_work_changed_under_the_question_is_asked_about_again(reader, change):
    r = reader().seed(HERE).open("#6")
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION, "3 chapters, 5 verses")
    other = r.tab().open("#10")
    now = "3 chapters, 5 verses"
    if change == "a new verse":
        other.field(5).fill("później")
        now = "3 chapters, 6 verses"
    else:
        other.field(2).fill("zmieniony")
    before = r.storage()
    r.in_dialog("Open without saving").click()
    r.frames()
    r.expect_dialog(QUESTION, now)
    assert r.writes() == []
    assert r.storage() == before
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened")
    assert_replaced(r, OTHER)


@pytest.mark.parametrize("way", ["Open without saving", "Save and open"])
def test_a_change_of_links_alone_is_no_change_of_the_work(reader, way):
    # A tab that still runs an older page can link words while the question is open.
    r = reader().seed(HERE).open("#6")
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION, "3 chapters, 5 verses")
    if way == "Save and open":
        r.save_file(way)
        r.expect_dialog("Is the file saved?")
    for n in (10, 6, 1):
        linked = HERE[key(n)] | {"links": [["2", "", "1,3"]]}
        r.tab().open("#2").page.evaluate(
            "([key, text]) => localStorage.setItem(key, text)", [key(n), json.dumps(linked)]
        )
    r.page.wait_for_function("localStorage.getItem('tripla-john-1').includes('1,3')")
    r.in_dialog("It is there, open the other file" if way == "Save and open" else way).click()
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)


# Bytes that are no text


def test_a_file_in_another_encoding_is_refused(reader):
    text = json.dumps(file_of({6: ["Początku było Słowo, żółć"]}), ensure_ascii=False)
    utf8 = text.encode()
    bad = {
        "Windows-1250": text.encode("cp1250"),
        "ISO 8859-2": text.encode("iso8859-2"),
        "UTF-16": text.encode("utf-16"),
        "half a letter": utf8.replace("ż".encode(), "ż".encode()[:1]),
        "a stray byte": utf8.replace(b"by", b"b\xffy"),
    }
    r = reader().seed(HERE).open("#6")
    before = r.storage()
    for what, file in bad.items():
        r.my_work().choose_file(file)
        expect(r.dialog.get_by_role("heading")).not_to_have_text("My work")
        assert "cannot be opened" in r.dialog.text_content(), what
        refused(r)
        close(r)
    assert r.writes() == []
    assert r.storage() == before


def test_a_byte_order_mark_does_no_harm(reader):
    # Some editors put it in front of a text that they save.
    text = json.dumps(file_of({6: ["Początku było Słowo"]}), ensure_ascii=False)
    r = reader().open("#6")
    r.my_work().choose_file(b"\xef\xbb\xbf" + text.encode())
    r.expect_dialog("Opened", "1 chapter, 1 verse")
    assert r.fields()[0] == "Początku było Słowo"


# Another tab during an opening that was given up


def test_no_text_of_a_file_that_was_not_opened_stays_in_another_tab(reader):
    r = reader(script=faulty()).seed(HERE).open("#1")
    # One tab at a chapter that had no record, one at a chapter that had.
    tabs = {2: r.tab().open("#2"), 6: r.tab().open("#6")}
    for tab in tabs.values():
        tab.page.evaluate(
            "addEventListener('storage', event => { window.heard = [event.key, event.newValue] })"
        )
    for nth in range(1, 100):
        r.my_work().choose_file(OTHER)
        r.expect_dialog(QUESTION)
        fail_at(r, "setItem", nth)
        r.in_dialog("Open without saving").click()
        expect(r.dialog.get_by_role("heading")).to_have_text(
            re.compile("^(The file could not be opened|Opened)")
        )
        if r.page.evaluate("calls.setItem") < nth:
            break
        close(r)
        # The events come in order, so after this one the tabs have heard of everything.
        r.page.evaluate("n => { window.failing = []; localStorage.setItem('end', n) }", str(nth))
        for tab in tabs.values():
            tab.page.wait_for_function(
                "n => window.heard?.[0] === 'end' && window.heard[1] === n", arg=str(nth)
            )
        assert set(tabs[2].fields()) == {""}, nth
        assert tabs[6].fields()[:4] == ["Potem odszedł", "", "trzeci", ""], nth
        assert tabs[6].shown_verses() == [2], nth
        assert contents(records(r)) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}, nth
    assert 5 < nth < 99
    expect(tabs[2].field(1)).to_have_value("Trzeciego dnia")
    expect(tabs[6].field(1)).to_have_value("Po tym")


def test_a_click_in_another_tab_does_not_store_a_file_that_was_not_opened(reader):
    # The write that fails is the last one, so everything before it was there to be read.
    last = """const realSet = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, text) {
      if (key === 'tripla-john-21') throw new DOMException('full', 'QuotaExceededError');
      return realSet.call(this, key, text);
    };"""
    r = reader(script=last).seed(HERE).open("#6")
    before = r.storage()
    other = r.tab().open("#2")
    other.page.evaluate("addEventListener('storage', event => { window.heard = event.key })")
    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION)
    r.in_dialog("Open without saving").click()
    cannot_store(r)
    assert_put_back(r, before)
    r.page.evaluate("localStorage.setItem('end', '')")
    other.page.wait_for_function("window.heard === 'end'")
    other.button("Show verse 3").click()
    assert contents(records(r)) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}
    assert set(other.fields()) == {""}


# A file that is read slowly

# Reading a file waits until the test lets it go; window.reading holds one entry for each file.
SLOW = """window.reading = [];
for (const name of ['text', 'arrayBuffer']) {
  const real = Blob.prototype[name];
  Blob.prototype[name] = async function () {
    if (this instanceof File) await new Promise(go => window.reading.push(go));
    return real.call(this);
  };
}"""
FIRST = file_of({3: ["z pierwszego"]})


def read(r, n):
    """The n-th chosen file has been read, and the page has had its time to answer."""
    r.page.evaluate("n => { window.reading[n - 1]() }", n)
    r.frames()


def choose_slowly(r, *files):
    for n, file in enumerate(files, 1):
        r.choose_file(file)
        r.page.wait_for_function("n => window.reading.length === n", arg=n)


@pytest.mark.parametrize("order", [(1, 2), (2, 1)], ids=["in turn", "the first one late"])
def test_only_the_file_chosen_last_is_asked_about_and_opened(reader, order):
    r = reader(script=SLOW).seed(HERE).open("#6")
    choose_slowly(r.my_work(), FIRST, OTHER)
    for n in order:
        read(r, n)
        if n == 1 and order[0] == 1:
            r.expect_dialog("My work")
    r.expect_dialog(QUESTION, "3 chapters, 4 verses")
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)


@pytest.mark.parametrize("again", [False, True], ids=["left", "left and come back"])
@pytest.mark.parametrize("here", [HERE, {}], ids=["with work", "without work"])
@pytest.mark.parametrize("file", [FIRST, "{"], ids=["sound", "damaged"])
def test_a_file_does_nothing_after_the_dialog_was_closed(reader, here, file, again):
    r = reader(script=SLOW).seed(here).open("#6")
    before = r.storage()
    choose_slowly(r.my_work(), file)
    close(r)
    if again:
        # It is another visit, and that file was not chosen in it.
        r.my_work()
    read(r, 1)
    if again:
        r.expect_dialog("My work")
        close(r)
    expect(r.dialog).to_have_count(0)
    assert r.writes() == []
    assert r.storage() == before


# What is said, and when


@pytest.mark.parametrize("reason", ["no storage", "no reading"])
def test_when_nothing_could_be_read_that_is_what_is_said(reader, reason):
    told = (
        "Nothing that this browser may have kept earlier could be read. "
        "The file holds only what was written since this page was opened."
    )
    r = reader(script=BLOCKED[reason]).open("#6")
    r.field(1).fill("Potem")
    r.my_work().expect_dialog("My work", "1 chapter, 1 verse", told)
    # Chapter 6 is in the file, so a list of all chapters would be untrue.
    expect(r.dialog).not_to_contain_text("not in the file")
    name, text = r.save_file()
    r.expect_dialog("My work", name, told)
    expect(r.dialog).not_to_contain_text("not in the file")
    assert contents(json.loads(text)["chapters"]) == {6: ["Potem"]}


@pytest.mark.parametrize("meanwhile", ["left", "left and come back", "at the question"])
def test_a_share_that_fails_late_does_not_disturb_the_reader(reader, meanwhile):
    outcome = """await new Promise((_, no) => {
      window.failShare = () => no(new DOMException('no', 'NotAllowedError'));
    });"""
    r = reader(script=SHARE.replace("ACCEPTS", "true").replace("OUTCOME", outcome))
    r.seed(HERE).open("#6").my_work()
    r.in_dialog("Share").click()
    r.page.wait_for_function("!!window.failShare")
    if meanwhile == "at the question":
        r.choose_file(OTHER)
        r.expect_dialog(QUESTION)
    else:
        close(r)
        if meanwhile == "left and come back":
            r.my_work()
    said = r.dialog.text_content() if r.dialog.count() else None
    r.page.evaluate("failShare()")
    r.frames()
    expect(r.page.get_by_text(FAILED)).to_have_count(0)
    assert (r.dialog.text_content() if r.dialog.count() else None) == said


@pytest.mark.parametrize("what", ["name", "description", "focus"])
def test_every_step_is_named_and_described_and_has_the_focus_where_it_helps(reader, what):
    r = reader().seed(HERE).open("#6")

    def step(name, text, focus):
        r.expect_dialog(name)
        if what == "name":
            expect(r.dialog).to_have_accessible_name(re.compile(f"^{re.escape(name)}"))
        elif what == "description":
            expect(r.dialog).to_have_accessible_description(re.compile(re.escape(text)))
        else:
            expect(r.in_dialog(focus)).to_be_focused()

    r.my_work()
    step("My work", "3 chapters, 5 verses", "Save to file")
    name, _ = r.save_file()
    step("My work", f"Saving {name}.", "Save to file")
    r.choose_file("{")
    step("This file cannot be opened", "Nothing was changed.", "Choose another file")
    r.choose_file(OTHER, "Choose another file")
    step(QUESTION, "Opening the file replaces your whole translation", "Save and open")
    r.save_file("Save and open")
    # An Enter held down since the last step must not answer for the reader.
    step("Is the file saved?", "is in your downloads", "Cancel")
    r.in_dialog("It is there, open the other file").click()
    step("Opened", "3 chapters, 4 verses", "Done")


def test_what_came_of_saving_and_sharing_is_a_status(reader):
    outcome = "throw new DOMException('no', 'NotAllowedError');"
    r = reader(script=SHARE.replace("ACCEPTS", "true").replace("OUTCOME", outcome))
    r.seed(HERE).open("#6").my_work()
    status = r.dialog.get_by_role("status")
    name, _ = r.save_file()
    expect(status).to_have_text(f"Saving {name}. Look for it in your downloads.")
    r.in_dialog("Share").click()
    expect(status).to_have_text(FAILED)


def test_the_second_click_of_a_double_click_answers_nothing(reader):
    # It lands on what the first one has just brought up, before anybody could read it.
    r = reader().seed(HERE).open("#6")
    before = r.storage()

    def second_click(button):
        said = r.dialog.text_content()
        r.in_dialog(button).dispatch_event("click", {"detail": 2, "bubbles": True})
        r.frames()
        assert r.dialog.text_content() == said, button
        assert r.writes() == [], button

    r.my_work().choose_file(OTHER)
    r.expect_dialog(QUESTION)
    for button in ("Save and open", "Open without saving"):
        second_click(button)
    r.save_file("Save and open")
    r.expect_dialog("Is the file saved?")
    second_click("It is there, open the other file")
    assert r.storage() == before
