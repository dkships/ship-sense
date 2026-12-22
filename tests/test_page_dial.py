"""The hero dial: rank ranges beside score intervals, drawn from the rows alone.

Guards which rows sit in the yellow band, that every value is real text with
its interval, the generated notes, the scales and the page's colour tokens.
"""
import re
from html import unescape

import pytest

from src import leaderboard as lb
from src import page_dial as pd

COLOR = "#123456"
TOKENS = {"ground", "panel", "ink", "ink2", "zone", "zone-t", "on-zone", "grey", "head", "read"}
OWN_VARS = {"c", "n", "m", "x", "line", "pad"}
PAIRED = "Rank ranges come from paired tests on the same cases"


def _row(label, value, lo, hi, ranks=(None, None), eligible=True):
    return {"label": label, "provider": "acme", "rank_lo": ranks[0], "rank_hi": ranks[1],
            "score": {"value": value, "lo": lo, "hi": hi}, "ranked_eligible": eligible}


def _lineup(n, in_band):
    """n models a point apart, the first `in_band` of them reaching first."""
    return [_row(f"Model {i}", 97.0 - i, 95.0 - i, 98.0 - i,
                 (1 if i < in_band else 2, max(n, 1)))
            for i in range(n)]


def _render(rows):
    return pd.render(rows, lambda provider: COLOR, str.capitalize)


def _text(html):
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)))


def _band_labels(html):
    bands = re.findall(r'<div class="dial-band">(.*?)</ol>', html, re.S)
    return re.findall(r"<b>(Model \d+|[^<]*[A-Za-z][^<]*)</b>", "".join(bands))


@pytest.fixture(scope="module")
def board():
    return lb._current_ranked(lb.load_ledger(lb.LEDGER)["runs"][-1])


# --- the real board -------------------------------------------------------

def test_board_draws_every_model(board):
    html = pd.render(board, lb._provider_color, lb._provider_name)
    assert html.count('<li class="dial-row') == len(board)
    assert html.startswith('<figure class="dial"') and html.endswith("</figure>")


def test_board_text_has_every_value(board):
    text = _text(pd.render(board, lb._provider_color, lb._provider_name))
    for r in board:
        value, lo, hi = (f'{r["score"][k]:.1f}' for k in ("value", "lo", "hi"))
        place = (f'position {r["rank_lo"]} only' if r["rank_lo"] == r["rank_hi"]
                 else f'positions {r["rank_lo"]} to {r["rank_hi"]}')
        assert (f'{r["label"]}, {lb._provider_name(r["provider"])}: score {value}, '
                f"95% interval {lo} to {hi}, could hold {place}") in text
        assert f"{value} [{lo}, {hi}]" in text


def test_board_band_is_rank_one_rows(board):
    html = pd.render(board, lb._provider_color, lb._provider_name)
    assert _band_labels(html) == [r["label"] for r in board if r["rank_lo"] == 1]


def test_output_is_deterministic(board):
    first = pd.render(board, lb._provider_color, lb._provider_name)
    assert first == pd.render(board, lb._provider_color, lb._provider_name)


# --- the band and its note ------------------------------------------------

def test_sole_first_range_has_no_note():
    rows = _lineup(6, 1)
    rows[0]["rank_hi"] = 1
    html = _render(rows)
    assert _band_labels(html) == ["Model 0"]
    assert "named first" not in html
    assert "could hold position 1 only" in _text(html)


@pytest.mark.parametrize("count, words", [
    (2, "Both ranges reach first"), (5, "All five ranges reach first"),
    (12, "All twelve ranges reach first"), (13, "All 13 ranges reach first")])
def test_band_note_counts_the_band(count, words):
    html = _render(_lineup(24, count))
    assert len(_band_labels(html)) == count
    assert _text(html).count(f"{words}, so no model is named first.") == 1


def test_split_band_keeps_score_order():
    rows = _lineup(4, 3)
    rows[1]["rank_lo"] = 2
    html = _render(rows)
    assert _band_labels(html) == ["Model 0", "Model 2"]
    assert re.findall(r"<b>(Model \d)</b>", html) == [f"Model {i}" for i in range(4)]
    assert html.count("named first") == 1


def test_note_moves_below_long_bars():
    rows = _lineup(20, 5)
    assert "dial-beside" not in _render(rows)
    for r in rows[:5]:
        r["rank_hi"] = 8
    assert "dial-beside" in _render(rows)


# --- the overlap sentence -------------------------------------------------

def test_overlap_names_best_model_outside():
    rows = [_row("Top", 97, 95, 98, (1, 2)), _row("Near", 95, 93, 97, (1, 3)),
            _row("Outside", 94, 91, 95.5, (2, 4)), _row("Next", 93, 90, 95.2, (3, 4))]
    text = _text(_render(rows))
    assert ("That is why Outside, whose score interval overlaps the top score’s, "
            "has a range that starts at 2.") in text
    assert text.count("That is why") == 1


def test_overlap_skips_to_one_that_overlaps():
    rows = [_row("Top", 97, 95, 98, (1, 1)), _row("Narrow", 94, 93, 94.9, (2, 3)),
            _row("Wide", 93, 90, 95.4, (3, 3))]
    text = _text(_render(rows))
    assert "That is why Wide," in text and "starts at 3." in text


def test_no_overlap_sentence_without_one():
    rows = [_row("Top", 97, 95, 98, (1, 1)), _row("Low", 90, 88, 92, (2, 2))]
    text = _text(_render(rows))
    assert PAIRED in text and "That is why" not in text


def test_no_overlap_sentence_inside_band():
    assert "That is why" not in _text(_render(_lineup(3, 3)))


# --- missing rank ranges --------------------------------------------------

def test_no_ranges_draws_scores_only():
    rows = [_row("Alpha", 97, 95, 98), _row("Beta", 90, 88, 92)]
    html = _render(rows)
    text = _text(html)
    assert "Rank ranges are not available for this run." in text
    assert "97.0 [95.0, 98.0]" in text and "90.0 [88.0, 92.0]" in text
    assert html.count("dial-track dial-score") == 2
    assert not re.search(r"dial-rank\b|dial-band|dial-one", html)
    assert PAIRED not in text and pd.RANK_HEAD not in text


def test_absent_rank_keys_mean_no_range():
    row = _row("Alpha", 97, 95, 98)
    del row["rank_lo"], row["rank_hi"]
    assert pd.NO_RANKS_NOTE in _render([row])


def test_provisional_row_takes_no_position():
    rows = [*_lineup(3, 2), _row("Partial", 80, 78, 82, eligible=False)]
    html = _render(rows)
    assert pd.PROVISIONAL_TEXT in html and "--n:3;" in html
    assert html.count("dial-dot") == 7     # 4 scores, 3 places


# --- the fold on stacked layouts ------------------------------------------

def _folded(html):
    found = re.search(r'<details class="dial-more">(.*?)</details>', html, re.S)
    return re.findall(r'<li class="dial-row.*?<b>(.*?)</b>', found[1], re.S) if found else []


def test_board_folds_after_the_named_model(board):
    html = pd.render(board, lb._provider_color, lb._provider_name)
    folded = _folded(html)
    named = pd._overlap_model(board)["label"]
    assert named not in folded and not set(_band_labels(html)) & set(folded)
    assert folded == [r["label"] for r in board][-len(folded):]
    assert f"Show the other {len(folded)} models" in html
    assert html.count('<li class="dial-row') == len(board)


@pytest.mark.parametrize("n, folded", [(9, 0), (10, 4), (24, 18)])
def test_fold_needs_enough_rows(n, folded):
    rows = _lineup(n, 5)
    for r in rows[5:]:
        r["score"]["hi"] = r["score"]["value"] = 80.0     # clear of the top score
        r["score"]["lo"] = 79.0
    html = _render(rows)
    assert len(_folded(html)) == folded
    assert ("<details" in html) == (folded > 0)
    assert html.count('<li class="dial-row') == n


def test_fold_waits_for_the_named_model():
    rows = [_row(f"Model {i}", 97 - i, 96.5 - i, 97.5 - i, (1 if i == 0 else 2, 12))
            for i in range(12)]
    rows[0]["score"]["lo"] = 96.6
    rows[3]["score"]["hi"] = 97.0
    html = _render(rows)
    assert "That is why Model 3," in _text(html)
    assert _folded(html) == [f"Model {i}" for i in range(4, 12)]


def test_fold_without_rank_ranges():
    rows = [_row(f"Model {i}", 97 - i, 95 - i, 98 - i) for i in range(12)]
    assert len(_folded(_render(rows))) == 12 - pd.SHOWN_WITHOUT_BAND


def test_wide_layout_keeps_control_as_fallback():
    """The control may only be hidden where the closed content can be shown."""
    guard = pd.CSS.index("@supports selector(::details-content)")
    assert pd.CSS.index(".dial-more summary{display:none}") > guard


# --- scales ---------------------------------------------------------------

@pytest.mark.parametrize("lowest, start", [(69.4, 65), (70.0, 65), (70.1, 70), (3.0, 0), (0.0, 0)])
def test_score_scale_starts_below_data(lowest, start):
    rows = [_row("Alpha", lowest + 1, lowest, lowest + 2)]
    assert pd._scale_start(rows) == start
    assert (f"The score scale starts at {start}, not 0." in _text(_render(rows))) == (start > 0)


@pytest.mark.parametrize("start, ticks", [
    (65, [65, 70, 80, 90, 100]), (90, [90, 95, 100]), (0, [0, 20, 40, 60, 80, 100])])
def test_score_ticks(start, ticks):
    assert pd._score_ticks(start) == ticks


@pytest.mark.parametrize("n, ticks", [
    (1, [1]), (2, [1, 2]), (24, [1, 5, 10, 15, 20, 24]), (26, [1, 5, 10, 15, 20, 26]),
    (30, [1, 5, 10, 15, 20, 25, 30])])
def test_rank_ticks(n, ticks):
    assert pd._rank_ticks(n) == ticks


def test_one_model_renders():
    html = _render(_lineup(1, 1))
    assert "Rank range and score interval for the one current model" in html
    assert html.count('<li class="dial-row') == 1


def test_no_rows_draws_nothing():
    assert _render([]) == ""


# --- markup and tokens ----------------------------------------------------

def test_names_are_escaped():
    html = _render([_row("A <b> & Co", 97, 95, 98, (1, 1)), _row("C", 96, 95, 97, (2, 2))])
    assert "A &lt;b&gt; &amp; Co" in html and "A <b>" not in html


def test_css_uses_only_page_tokens():
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl|hwb|lab|lch|oklab|oklch)a?\(", pd.CSS)
    assert set(re.findall(r"var\(--([\w-]+)", pd.CSS)) <= TOKENS | OWN_VARS
    named = re.findall(r"(?:background|color|border(?:-\w+)?):\s*([a-zA-Z]+)\b(?![\w(-])", pd.CSS)
    assert set(named) <= {"CanvasText"}


def test_markup_colours_are_lab_only():
    assert set(re.findall(r"#[0-9a-fA-F]{6}", _render(_lineup(5, 3)))) == {COLOR}


def test_needs_no_script_or_request():
    page = _render(_lineup(5, 3)) + pd.CSS
    assert not re.search(r"<script|https?:|url\(|@import", page)
