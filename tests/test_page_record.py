"""The record strip: every heading, figure and quotation is in the document the
entry links to, and the entries are in date order."""
import re
from html import unescape

import pytest

from src import page_case
from src import page_record as pr

ROOT = page_case.ROOT
ENTRY_COUNT = 4


def _source(name):
    return (ROOT / name).read_text(encoding="utf-8")


def _text(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


@pytest.mark.parametrize("entry", pr.ENTRIES, ids=lambda e: f"{e.day}-{e.version}")
def test_entry_is_in_its_source(entry):
    source = _source(entry.source)
    assert entry.quotes
    for quote in entry.quotes:
        assert quote in source

    assert entry.heading in source
    for figure in filter(None, (entry.was, entry.now)):
        # The figure's first letter may be capitalised for display, and the
        # record sometimes writes "79 of the 90".
        shown = figure[:1].lower() + figure[1:]
        assert shown in " ".join(entry.quotes).replace(" of the ", " of ")


@pytest.mark.parametrize("entry", pr.ENTRIES, ids=lambda e: f"{e.day}-{e.version}")
def test_quoted_body_text_is_verbatim(entry):
    for quoted in re.findall(r'"([^"]+)"', entry.body):
        assert quoted in _source(entry.source)


@pytest.mark.parametrize("entry", pr.ENTRIES, ids=lambda e: f"{e.day}-{e.version}")
def test_date_and_version_are_in_the_record(entry):
    day = f"{entry.day:%B} {entry.day.day}"
    assert day in _source(entry.source)
    assert f"\n## {entry.version} \u2014" in _source(pr.RELEASES)


def test_four_entries_newest_first():
    days = [entry.day for entry in pr.ENTRIES]
    assert len(days) == ENTRY_COUNT
    assert days == sorted(days, reverse=True)
    assert re.findall(r'datetime="([^"]+)"', pr.render()) == [day.isoformat() for day in days]


def test_links_resolve_to_repo_files_and_headings():
    links = re.findall(r'href="([^"]+)"', pr.render())
    assert len(links) == ENTRY_COUNT + 2
    for link in links:
        assert link.startswith(pr.REPO_URL)
        name, _, anchor = link.removeprefix(pr.REPO_URL).partition("#")
        headings = re.findall(r"^#+ (.+)$", _source(name), re.M)
        if anchor:
            assert anchor in [pr.heading_slug(heading) for heading in headings]


def test_slug_matches_a_link_the_docs_already_use():
    slug = pr.heading_slug("Gemini 4 Argon moved three days late (December 18, 2026)")
    assert f"CORRECTIONS.md#{slug}" in _source(pr.RELEASES)


def test_replaced_figures_are_struck_and_named():
    """A struck figure stays in the text, with 'was' and 'now' for a reader who
    cannot see the strike."""
    html = pr.render()
    replaced = [entry for entry in pr.ENTRIES if entry.was]
    assert html.count("<del>") == len(replaced)
    for entry in replaced:
        assert f"was {entry.was} now {entry.now}" in _text(html)


def test_copy_rules():
    text = _text(pr.render())
    assert "ranks first" not in text
    assert "\u2014" not in text
    assert "example_" not in text


def test_section_id_and_determinism():
    html = pr.render()
    assert html.startswith('<section id="record">')
    assert html.endswith("</section>")
    assert pr.render() == html
