"""The page's shell: section order, folds, the trust block, the board's zone and
the page's own fonts. Figures are read back from the ledger, never typed here."""
import re
from html import unescape
from statistics import median

import pytest

from src import leaderboard as lb

SECTION_IDS = ("measure", "progress", "leaderboard", "limits", "record", "previews",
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
    return _words(lb.BOARD_DOC.read_text())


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
    assert (measure.index("The <b>Ship Sense Score</b>") < measure.index("Targets sycophancy")
            < measure.index("A Restraint example"))
    assert hero.index(lb.HERO_KICKER) < hero.index("could rank") < hero.index('<figure class="dial"')
    assert hero.index('<figure class="dial"') < hero.index(lb.HERO_DISCLOSURE)
    assert page.count('<div class="grow" id="growth">') == 1


def test_part_styles_and_scripts_ship(page):
    for part in (lb.page_dial, lb.page_case, lb.page_record, lb.page_growth):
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
                    for name in ("LEADERBOARD.md", "BENCHMARK_CARD.md"))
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
    # A difference prints its direction: "+0.3", "−0.7", and a bare "0.0".
    gap, lo, hi = (f"{v:+.1f}".replace("-", "−") if round(v, 1) else "0.0"
                   for v in (sign * rec["delta"] * 100, *ends))
    assert gap[0] in "+−0" and "-" not in gap + lo + hi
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

def test_the_page_the_card_and_the_charts_each_name_their_faces():
    """Reading text is the serif; charts, tables and labels share one sans."""
    own = {f.file for f in lb._PAGE_FACES}
    card = {f.file for f in lb._CARD_FACES}
    assert own & card and card <= own | {f.file for f in lb._CHART_FACES}
    assert lb._READ == lb._SANS and lb._PROSE.startswith('"Source Serif 4"')
    assert {f.family for f in lb._CHART_FACES} == {"Public Sans"}
    assert not own & {f.file for f in lb._CHART_FACES}
    for name in own:
        assert (lb.DOCS / "fonts" / name).read_bytes()[:4] == b"wOF2", name


def test_reading_text_is_never_small():
    """The page set its text at 13 to 15px until December 22, 2026."""
    css = lb.CSS.replace("\n", "")
    assert "@media(min-width:761px){html{font-size:112.5%}}" in css
    for part in (r"\.deck", r"\.lead-in", r"\.made", r"\.two dd"):
        size = re.search(part + r"\{[^}]*font:400 ([\d.]+)rem/", css)
        assert float(size[1]) >= 1.0625, part
    assert "--col:42rem" in css


def test_wide_pages_set_each_heading_beside_its_text():
    """Text sat in a centred strip between full-width charts, with 162px above
    every section, so a desktop was mostly white until December 28, 2026."""
    from src import page_growth
    wide = "screen and (min-width:1000px)"
    page, grow = _media_blocks(lb.CSS, " " + wide), _media_blocks(page_growth.CSS, " " + wide)
    assert "main>section{display:grid;grid-template-columns:var(--split)" in page
    assert ".grow figure{display:grid;grid-template-columns:var(--split)" in grow
    assert float(re.search(r"\nsection\{padding:([\d.]+)rem", lb.CSS)[1]) <= 6
    assert "margin-left:auto;margin-right:auto" not in page_growth.CSS


def test_the_readme_ranking_chart_draws_every_current_model(board, ledger):
    svg = lb.render_ranking_svg(ledger)
    assert svg == (lb.DOCS / "ranking.svg").read_text()
    text = unescape(re.sub(r"<[^>]+>", " ", svg))
    rows, _ = board
    for r in rows:
        value, lo, hi = (f'{r["score"][k]:.1f}' for k in ("value", "lo", "hi"))
        assert r["label"] in text and f"{lo}\u2013{hi}" in text and value in text
    assert svg.count("<circle") == len(rows)


def test_charts_keep_the_standalone_inks():
    """The page repaints itself, not the charts: the standalone files' tokens
    are set again on every inline chart."""
    css = lb.CSS.replace("\n", "")
    block = re.search(r"\.field,\.pkey svg\{([^}]*)\}", css)[1]
    for token in lb._TOKENS:
        assert f"--{str(token).lstrip('-')}:" in block, token


# --- Phone widths ------------------------------------------------------------

def _media_block(css: str, query: str) -> str:
    """The rules inside the last `@media<query>{...}` block of the stylesheet."""
    body = css.replace("\n", "").rsplit(f"@media{query}{{", 1)[1]
    depth, end = 1, 0
    for end, char in enumerate(body):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if not depth:
            break
    return body[:end]


NARROWEST = "(max-width:374px)"
PHONE = "(max-width:389px)"


def test_narrowest_phones_keep_the_generations_name_column():
    """At 320px the generations table printed a model's name one letter to a
    line: the narrow rule for every stacked table gave back the rank-range room
    that table does not use. Its own rule has to come after it."""
    block = _media_block(lb.CSS, NARROWEST)
    every = re.search(r"\.stack\{[^}]*--range:[\d.]+rem[^}]*\}", block)
    own = re.search(r"\.gstack\{[^}]*--range:0rem[^}]*\}", block)
    assert every and own and every.end() <= own.start()


def test_narrowest_phones_fit_three_skill_figures_on_a_line():
    """A third of a 320px row is narrower than "Conviction 0.96", which ran
    2 to 3px past the edge and made the table scroll sideways."""
    block = _media_block(lb.CSS, NARROWEST)
    assert ".stack .dim{flex:1 1 auto;width:auto}" in block
    assert ".stack{--indent:0rem}" in block


def test_narrowest_phones_keep_a_release_date_clear_of_the_score():
    """In the progress table a date is one unbroken word: at 320px it ran 14px
    into the score column."""
    block = _media_block(lb.CSS, NARROWEST)
    assert "#progress .sheet{padding-left:8px;padding-right:8px}" in block
    assert "#progress .model .provider{font-size:.6875rem}" in block


def test_a_preview_row_stacks_on_a_phone():
    """Beside a 12.75rem figures column the name had 48px at 320 and the two
    ran into each other."""
    block = _media_block(lb.CSS, PHONE)
    assert "#previews .ptable tr{grid-template-columns:minmax(0,1fr)}" in block
    assert ".stack .rel,.stack .cost{width:calc(100% - var(--indent))" in block


# --- The dark page -----------------------------------------------------------

TEXT_FLOOR, MARK_FLOOR = 4.5, 3.0
DARK_TEXT = ("ink", "ink2", "text", "muted")
DARK_SURFACES = ("ground", "panel", "zone-t", "band")


def _luminance(ink: str) -> float:
    channels = [int(ink[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(one: str, other: str) -> float:
    high, low = sorted((_luminance(one), _luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _dark_block() -> str:
    return _media_block(lb.CSS, f" {lb._DARK_MEDIA}")


def test_the_dark_page_sets_every_colour_the_light_page_sets():
    assert set(lb._DARK_PAGE_TOKENS) == set(lb._PAGE_TOKENS)
    assert set(lb._DARK_TOKENS) == set(lb._TOKENS)
    assert set(lb._PROVIDER_INK_DARK) <= set(lb._PROVIDER_INK)
    block = _dark_block()
    root = re.search(r":root\{([^}]*)\}", block)[1]
    assert "color-scheme:dark" in root
    for name, ink in lb._DARK_PAGE_TOKENS.items():
        assert f"--{name}:{ink};" in root, name
    for lab, ink in lb._PROVIDER_INK_DARK.items():
        assert f"--{lab}:{ink};" in root, lab
    charts = re.search(r"\.field,\.pkey svg\{([^}]*)\}", block)[1]
    for name, ink in lb._DARK_TOKENS.items():
        assert f"--{name}:{ink};" in charts, name


def test_the_dark_page_is_for_screens_and_the_light_one_is_unchanged():
    """Print keeps the light page, and so does a reader whose system asks for
    nothing."""
    css = lb.CSS.replace("\n", "")
    assert css.count("prefers-color-scheme") == 1 and lb._DARK_MEDIA.startswith("screen")
    light = re.search(r":root\{([^}]*)\}", css)[1]
    assert "color-scheme:light" in light
    for name, ink in lb._PAGE_TOKENS.items():
        assert f"--{name}:{ink};" in light, name
    for lab, ink in lb._PROVIDER_INK.items():
        assert f"--{lab}:{ink};" in light, lab


def test_dark_text_and_marks_clear_their_contrast_floors():
    dark = lb._DARK_PAGE_TOKENS
    for text in DARK_TEXT:
        for surface in DARK_SURFACES:
            assert _contrast(dark[text], dark[surface]) >= TEXT_FLOOR, (text, surface)
    assert _contrast(dark["on-zone"], dark["zone"]) >= TEXT_FLOOR
    for lab, ink in {**lb._PROVIDER_INK, **lb._PROVIDER_INK_DARK}.items():
        for surface in ("panel", "zone-t"):
            assert _contrast(ink, dark[surface]) >= MARK_FLOOR, (lab, surface)
    for cell in (lb._WIN_INK_DARK, lb._LOSS_INK_DARK):
        assert _contrast(cell, dark["panel"]) >= MARK_FLOOR, cell
    # Grey draws bars and rules, never words.
    for surface in ("ground", "panel", "zone-t"):
        assert _contrast(dark["grey"], dark[surface]) >= MARK_FLOOR, surface


def test_text_on_the_full_yellow_keeps_the_light_pages_ink():
    """Yellow stays yellow after dark, so what is printed on it cannot follow
    the page's ink to a pale value."""
    assert lb._DARK_PAGE_TOKENS["zone"] == lb._PAGE_TOKENS["zone"]
    assert lb._DARK_PAGE_TOKENS["on-zone"] == lb._PAGE_TOKENS["ink"]
    styles = "".join(lb.PAGE_STYLES).replace("\n", "")
    for rule in re.findall(r"[^{}]+\{[^{}]*background:var\(--zone\)[^{}]*\}", styles):
        if "color:" in rule.split("{")[1].replace("border-color:", ""):
            assert "color:var(--on-zone)" in rule, rule


def test_every_lab_mark_on_the_page_reads_its_colour_from_a_variable(page):
    """A literal ink in the markup could not change after dark."""
    body = page.split("</style>", 1)[1]
    assert not re.search(r'(?:fill|stroke|background)[:=]"?#[0-9a-fA-F]{3,8}', body)
    assert 'style="background:var(--anthropic)"' in body


def test_the_head_declares_both_schemes(page):
    head = page.split("</head>")[0]
    assert '<meta name="color-scheme" content="light dark">' in head
    for scheme, tokens in (("light", lb._PAGE_TOKENS), ("dark", lb._DARK_PAGE_TOKENS)):
        assert (f'<meta name="theme-color" content="{tokens["ground"]}" '
                f'media="(prefers-color-scheme:{scheme})">') in head


def test_standalone_files_carry_no_page_variable():
    """The share card and the README charts are read without the page's
    stylesheet, in one scheme."""
    for name in ("card.svg", "field.svg", "growth.svg", "ranking.svg", "generations.svg", "progression.svg", "weights.svg"):
        assert "var(--" not in (lb.DOCS / name).read_text(), name



# --- The December 22 polish list ---------------------------------------------

def _media_blocks(css: str, query: str) -> str:
    """Every `@media<query>{...}` block of the stylesheet, joined."""
    flat, found = css.replace("\n", ""), []
    for part in flat.split(f"@media{query}{{")[1:]:
        depth, end = 1, 0
        for end, char in enumerate(part):
            depth += {"{": 1, "}": -1}.get(char, 0)
            if not depth:
                break
        found.append(part[:end])
    return "".join(found)


def test_the_version_line_shows_once_at_every_width(page):
    """The masthead and the byline both printed "v4.12, run ..., updated ...".
    The byline's copy is for the widths where the masthead drops its own."""
    hero = page[page.index('<header class="hero">'):page.index("</header>")]
    byline = re.search(r'<p class="by">By .*?</p>', hero, re.S).group(0)
    run = re.search(r'<span class="byrun">(.*?)</span>\s*·', byline, re.S).group(1)
    masthead = re.search(r'<span class="runline">(.*?)</span>\n', page).group(1)
    assert _words(masthead).replace(",", "", 1) in _words(run).replace(" · ", " ")
    assert ".runline{display:none}" in _media_blocks(lb.CSS, "(max-width:900px)")
    assert ".byrun{display:none}" in _media_blocks(lb.CSS, " screen and (min-width:901px)")


def test_a_phone_shows_the_chart_before_the_disclosure():
    """On a phone both hero paragraphs sat above the chart, which started
    below the first screen. The chart now follows the deck."""
    html = lb.render_html(lb.load_ledger(lb.LEDGER))
    assert html.index('<p class="deck">') < html.index('<figure class="dial"') < html.index('<p class="made col">')


def test_a_landscape_tablet_gets_the_board_as_a_table():
    """The board restacked at 1180px and below, which is an 11-inch tablet held
    sideways. Its rows fit a table, as short as a desktop's, from 1140px."""
    assert 1128 <= lb.STACK_BELOW_PX < 1180
    # Opened in full, the board kept its rows short only from 1,220px.
    table = _media_blocks(lb.CSS, f"(min-width:{lb.STACK_BELOW_PX + 1}px)")
    assert ".board .score .ciq{white-space:nowrap}" in table
    assert f"@media(max-width:{lb.STACK_BELOW_PX}px){{\n.stack{{--rank" in lb.CSS
    assert "1180px" not in lb.CSS.replace("@media(min-width:1181px){table.matrix", "")


def test_a_tablet_draws_the_progress_panels_two_by_two():
    """Between a phone and a laptop the wide drawing shrank its labels to 8 to
    10px. Those widths get four equal panels, two to a row."""
    tablet = _media_blocks(lb.CSS, "(min-width:761px) and (max-width:900px)")
    assert ".phero{display:none}" in tablet
    assert ".prog.ptab{display:block}" in tablet
    assert ".pdims{grid-template-columns:repeat(2,minmax(0,1fr))}" in tablet
    assert ".prog.ptab{display:none}" in lb.CSS


def test_no_figure_on_the_page_uses_a_hyphen_for_a_minus(page):
    """The generation cards printed "-1.1 [-4.5, +2.1]" beside prose that used
    a true minus sign."""
    body = re.sub(r"<script>.*?</script>", "", page.split("</style>")[-1], flags=re.S)
    assert not re.findall(r">[^<>]*[\s\[(,:]-\d[^<>]*<", body)


def test_a_preview_note_prints_once(page):
    """Two notes that apply to every preview table were printed under two of them."""
    notes = [_words(n) for n in re.findall(r'<p class="note">(.*?)</p>',
                                           _section(page, "previews"), re.S)]
    assert notes and len(notes) == len(set(notes))
    assert sum("added after this round and answered" in n for n in notes) == 1


def test_the_last_chart_table_joins_the_scatter_at_every_width():
    """The last chart kept its bottom margin, which left an empty ruled box
    between two closed disclosures."""
    from src import page_growth
    css = page_growth.CSS.split("@media(max-width:760px)")[0]
    assert ".grow figure:last-child,.grow figure:last-child>.gdetail{margin-bottom:0}" in css
    assert ".grow figure:last-child>.gdetail{border-bottom:0}" in css
    html = lb.render_html(lb.load_ledger(lb.LEDGER))
    assert re.search(r"</figure>\s*</div>\s*<details class=\"gdetail allscores\">", html)


def test_a_phone_stacks_the_mistakes_table(page):
    """Five periods with intervals ran off a phone's edge, which cut figures
    short. Each period takes its own line there, so each cell names its period."""
    from src import page_growth
    phone = _media_blocks(page_growth.CSS, "(max-width:760px)")
    assert "#misses td::before{content:attr(data-label)" in phone
    table = re.search(r'<figure id="misses">.*?<table>(.*?)</table>', page, re.S).group(1)
    heads = re.findall(r'<th scope="col"[^>]*>(.*?)</th>', table)[1:]
    for row in re.findall(r"<tr>(.*?)</tr>", table.split("<tbody>")[1], re.S):
        assert re.findall(r'data-label="([^"]+)"', row) == heads


def test_small_links_are_a_thumb_high_on_touch():
    """The example and record links were 30px tall on a phone."""
    from src import page_case, page_record
    for css, link in ((page_case.CSS, ".case-src a"), (page_record.CSS, ".rec-when a")):
        assert link + "{padding:11px 0;margin:-7px 0}" in _media_blocks(css, "(pointer:coarse)")
