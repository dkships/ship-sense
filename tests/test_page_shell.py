"""The page's shell: section order, folds, the trust block, the board's zone and
the page's own fonts. Figures are read back from the ledger, never typed here."""
import re
from html import unescape
from statistics import median

import pytest

from src import leaderboard as lb

SECTION_IDS = ("limits", "measure", "leaderboard", "record", "progress", "previews",
               "generations", "headtohead", "weights", "history")
FOLDED_IDS = ("previews", "generations", "headtohead", "weights", "history")


@pytest.fixture(scope="module")
def ledger() -> dict:
    return lb.load_ledger(lb.LEDGER)


@pytest.fixture(scope="module")
def page(ledger) -> str:
    return lb.render_html(ledger)


@pytest.fixture(scope="module")
def board(ledger) -> tuple[list[dict], list[dict]]:
    """(eligible current rows, every paired record) of the published run."""
    *_, pairwise, _, ranked = lb._board_context(ledger["runs"])
    return lb._eligible_rows(ranked), pairwise


def _section(page: str, key: str) -> str:
    return page.split(f'<section id="{key}">')[1].split("</section>")[0]


def _words(text: str) -> str:
    """Text as read: no tags, entities or Markdown marks, single spaces."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"<[^>]+>", "", text))
    return " ".join(unescape(text).replace("**", "").replace("`", "").split())


def _readme() -> str:
    return _words((lb.ROOT / "README.md").read_text())


# --- Order, folds and parts --------------------------------------------------

def test_every_section_keeps_its_id(page):
    assert tuple(re.findall(r'<section id="([\w-]+)"', page)) == SECTION_IDS


def test_each_part_is_on_the_page_once(page):
    assert page.count('<figure class="dial"') == 1
    assert page.count('<section id="record"') == 1
    assert "<!-- slot:" not in page
    hero = page[page.index('<header class="hero">'):page.index("</header>")]
    assert '<figure class="dial"' in hero
    measure = _section(page, "measure")
    assert (measure.index("Targets sycophancy") < measure.index("A Restraint example")
            < measure.index("The <b>Ship Sense Score</b>"))
    assert (page.index('<section id="leaderboard">') < page.index('<section id="record"')
            < page.index('<section id="progress">'))


def test_part_styles_and_scripts_ship(page):
    for part in (lb.page_dial, lb.page_case, lb.page_record):
        assert part.CSS in page, part.__name__
    assert f"<script>{lb.page_case.JS}</script>" in page


def test_specialist_sections_are_closed_under_their_own_heading(page):
    for key in FOLDED_IDS:
        assert re.match(r'\s*<details class="fold"><summary><h2\b', _section(page, key)), key
    assert '<details class="fold"' not in _section(page, "progress")
    assert "<details open" not in page


def test_fold_keeps_the_section_word_for_word():
    section = '<section id="x">\n<h2>Head</h2>\n<p>Body</p>\n</section>'
    folded = lb._fold_section(section)
    assert folded.startswith('<section id="x"><details class="fold"><summary><h2>Head</h2>')
    assert "<p>Body</p>" in folded
    assert lb._fold_section("") == ""
    with pytest.raises(ValueError):
        lb._fold_section("<p>no section</p>")


def test_nav_links_reach_a_section(page):
    """`record` arrives with its own module, in the record slot; browsers
    resolve `#top` without an element."""
    ids = set(re.findall(r'\bid="([\w-]+)"', page)) | {"record", "top"}
    assert set(re.findall(r'href="#([\w-]+)"', page)) <= ids


def test_page_loads_nothing_from_another_host(page):
    assert "fonts.googleapis.com" not in page and "fonts.gstatic.com" not in page
    assert not re.search(r'\b(?:src|srcset)="(?:https?:)?//', page)
    assert not re.search(r"@import|url\([\"']?(?:https?:)?//", page)
    for rel, href in re.findall(r'<link rel="([\w -]+)" [^>]*?href="([^"]+)"', page):
        assert rel == "canonical" or not href.startswith(("http", "//")), href
    for script in lb.PAGE_SCRIPTS:
        assert not re.search(r"https?://|fetch\(|import\(", script)


# --- Limits ------------------------------------------------------------------

def test_every_limit_is_on_the_page_in_full(page):
    limits = _section(page, "limits")
    assert lb.VERSION_CHANGE_NOTE in limits
    for entry in lb.LIMITATIONS:
        assert f"<li>{lb._md_inline(entry)}</li>" in limits, entry[:60]


@pytest.mark.parametrize("sentence", [
    lb.TRUST_PANEL, lb.TRUST_NO_JUDGE, lb.TRUST_RULES, lb.TRUST_CONFLICT,
    lb.TRUST_CONFLICT_TOP.format(k="three")])
def test_trust_sentences_are_the_readmes(sentence):
    assert _words(sentence) in _readme()


@pytest.mark.parametrize("sentence", [
    *lb.TRUST_KEYS, *lb.TRUST_READER, lb.TRUST_CASES, lb.TRUST_CASES_HEAD])
def test_trust_sentences_are_the_limitations(sentence):
    assert _words(sentence) in _words(" ".join(lb.LIMITATIONS))


def test_the_lower_bar_heading_is_in_a_public_document():
    docs = " ".join(_words((lb.ROOT / name).read_text())
                    for name in ("README.md", "BENCHMARK_CARD.md"))
    assert _words(lb.TRUST_READER_HEAD) in docs


def test_power_sentence_is_the_readmes_with_the_boards_figures(ledger, board, page):
    gaps = lb._detectable_gaps(*board)
    cases = ledger["runs"][-1]["bank"]["n_items"]
    lede = lb.POWER_LEDE.format(cases=cases, gap=round(gaps.mid))
    assert _words(lede) in _readme()
    assert _words(lede) in _words(_section(page, "limits"))


def test_gap_ruler_prints_the_paired_records(board, page):
    rows, records = board
    names = {r["name"] for r in rows}
    gaps = [r["mde"] * 100 for r in records if r["a"] in names and r["b"] in names]
    assert len(gaps) == len(rows) * (len(rows) - 1) // 2
    text = _words(_section(page, "limits"))
    assert (f"{min(gaps):.1f} to {max(gaps):.1f} points, depending on the pair "
            f"(median {median(gaps):.1f})") in text

    first, second = rows[:2]
    rec = next(r for r in records if {r["a"], r["b"]} == {first["name"], second["name"]})
    sign = 1 if rec["a"] == first["name"] else -1
    ends = sorted(sign * rec[k] * 100 for k in ("lo", "hi"))
    gap, lo, hi = (f"{v:.1f}".replace("-", "−") for v in (sign * rec["delta"] * 100, *ends))
    assert (f"{first['label']} minus {second['label']}: {gap} points, "
            f"95% interval [{lo}, {hi}]") in text


def test_top_pair_turns_a_record_stored_the_other_way():
    rows = [{"name": key, "label": key.upper(), "pos": pos,
             "score": {"value": value}} for key, pos, value in (("a", 1, 90), ("b", 2, 89))]
    pair = lb._top_pair(rows, [{"a": "b", "b": "a", "delta": -.01, "lo": -.03, "hi": .02}])
    assert (pair["a"], pair["b"]) == ("A", "B")
    assert (pair["gap"], pair["lo"], pair["hi"]) == pytest.approx((1, -2, 3))
    assert lb._top_pair(rows, None) is None
    assert lb._gap_ruler(None, pair) == ""


def test_trust_block_counts_and_floor_follow_the_board(ledger, board, page):
    rows, _ = board
    text = _words(_section(page, "limits"))
    leading = next(i for i, r in enumerate(rows) if r["provider"] != lb.CONFLICT_LAB)
    assert f"its models have the {lb._COUNT_WORDS[leading]} highest scores" in text
    other = [{**r, "provider": "openai"} for r in rows]
    assert "highest scores" not in lb._conflict_text(other)

    floor, _ = lb.floor_value(ledger["runs"][-1])
    low = min((r["score"] for r in rows), key=lambda s: s["value"])
    assert f"scores {floor:.1f} out of 100" in text
    assert f"scores {low['value']:.1f} [{low['lo']:.1f}, {low['hi']:.1f}]" in text


# --- The board ---------------------------------------------------------------

def test_zone_rows_are_the_models_that_could_rank_first(board, page):
    rows, _ = board
    table = _section(page, "leaderboard")
    zone = re.findall(r'<tr[^>]* class="[^"]*\bzone\b[^"]*".*?</tr>', table, re.S)
    reach = [r["label"] for r in rows if r["rank_lo"] == 1]
    assert len(zone) == len(reach) > 0
    for row, label in zip(zone, reach):
        assert label in _words(row)


def test_board_folds_after_the_zone_and_the_next_model(board, page):
    rows, _ = board
    first, more = lb._split_board(rows)
    assert first[-2]["rank_lo"] == 1 and first[-1]["rank_lo"] > 1
    assert first + more == rows
    table = _section(page, "leaderboard")
    shown, rest = (_words(part) for part in table.split('class="rest">'))
    for r in first:
        assert r["label"] in shown
    for r in more:
        assert r["label"] in rest
    assert f">Show all {len(rows)} models</button>" in table


def test_rows_are_hidden_only_when_the_script_can_show_them():
    """Without JavaScript, and in print, every row is on the page and no dead
    button is."""
    css = lb.CSS.replace("\n", "")
    assert "@media screen{.js .board:not(.all) .rest{display:none}}" in css
    assert css.count(".rest{display:none}") == 1
    assert re.search(r"\.showall\{display:none", css)
    assert re.search(r"\.js \.showall\{display:", css)


# --- Fonts -------------------------------------------------------------------

def test_page_fonts_are_a_list_apart_from_the_cards():
    card = {f.file for f in lb._FONT_FACES}
    own = {f.file for f in lb._PAGE_FACES}
    assert own and not own & card
    assert {f.family for f in lb._FONT_FACES} == {"Newsreader", "Public Sans"}
    assert set(lb._CHART_FACES) <= set(lb._FONT_FACES)
    for name in own:
        assert (lb.DOCS / "fonts" / name).read_bytes()[:4] == b"wOF2", name


def test_parentheses_have_a_face_of_their_own():
    """B612's parentheses read as square brackets, which on this page mean an
    interval. A local face draws those two characters, first in the stack."""
    faces = [f for f in re.findall(r"@font-face\{([^}]*)\}", lb.CSS)
             if f"font-family:{lb._PARENS_FAMILY};" in f]
    assert {re.search(r"font-weight:(\d+)", f)[1] for f in faces} == {"400", "700"}
    for face in faces:
        assert "unicode-range:U+28-29" in face
        assert 'local("Verdana' in face and "url(" not in face
    assert lb._READ.startswith(f'{lb._PARENS_FAMILY},"B612"')
    assert f"--read:{lb._READ}" in lb.CSS.replace(": ", ":")


def test_charts_keep_the_standalone_inks():
    """The page repaints itself, not the charts: the standalone files' tokens
    are set again on every inline chart."""
    css = lb.CSS.replace("\n", "")
    block = re.search(r"\.field,\.pkey svg\{([^}]*)\}", css)[1]
    for token in lb._TOKENS:
        assert f"--{str(token).lstrip('-')}:" in block, token
