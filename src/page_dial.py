"""The page's first chart, "the dial": every current model on one row, its score
and 95% interval on one scale, and the places it could hold beside them.

    name  lab            65  70    80    90   100    Score  95% interval  Could rank
    Model A Lab                           ==O=        97.1  [95.5, 98.5]     1-5
    ------------ the yellow band: rows whose rank range reaches 1 -------------
    Model C Lab                         ==O==         93.7  [91.4, 95.8]     2-14

Pure drawing: src.leaderboard passes the ranked rows and the lab colour and
name lookups in, so this module reads no file and imports nothing from there.
Every figure, tick and note is computed from the rows. Layout is CSS container
queries on percent positions, so it restacks for a phone without JavaScript.
Rows past the first SHOWN sit in a native <details>. `render_svg` draws the same
rows, all of them, for the README.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from html import escape
from itertools import groupby

SCORE_MAX = 100
SCORE_GRID = 5                  # points between hairlines; the scale starts on one
SCORE_TICK_STEPS = ((20, 5), (50, 10), (SCORE_MAX, 20))    # (widest span, step)

# Rows shown before the disclosure, unless so few are left that a control would
# cost more than it saves.
SHOWN = 12
MIN_FOLDED = 4

NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven",
                "eight", "nine", "ten", "eleven", "twelve")

SCORE_HEAD = "Score"
INTERVAL_HEAD = "95% interval"
RANK_HEAD = "Could rank"
PAIRED_NOTE = ("Rank ranges come from paired tests on the same cases, not from whether "
               "two score intervals overlap.")
NO_RANKS_NOTE = "Rank ranges are not available for this run."
NO_RANGE_TEXT = "No range"
PROVISIONAL_TEXT = "Not ranked"
FOLD_OPEN_TEXT = "Show fewer models"

CSS = """
.dial{container-type:inline-size;margin:0;color:var(--ink);font:400 1rem/1.4 var(--read);
 font-variant-numeric:tabular-nums}
.dial ol,.dial p{margin:0;padding:0;max-width:none}
.dial ol{list-style:none}
.dial b,.dial i,.dial s{font-style:normal;text-decoration:none}
.dial-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.dial-panel{--line:color-mix(in srgb,var(--ink) 10%,transparent);position:relative}
.dial-grid{display:grid;grid-template-columns:16.5rem minmax(0,1fr) 3.25rem 6.25rem 4.75rem;column-gap:1.25rem;
 padding:0 1rem}

/* the scale and the column heads */
.dial-cols{align-items:end;padding-bottom:.5rem;font-size:.8125rem;color:var(--ink2)}
.dial-cols span{text-align:right;white-space:nowrap}
.dial-ticks{position:relative;height:1.25rem;grid-column:2}
.dial-ticks span{position:absolute;bottom:0;transform:translateX(-50%)}

/* one row per model */
.dial-row{height:2.75rem;align-items:center}
.dial-name{white-space:nowrap}
.dial-name b{font-weight:600;font-size:1.0625rem;margin-right:.35rem}
.dial-name i,.dial-val i,.dial-rank{color:var(--ink2);font-size:.875rem}
.dial-val{display:contents}
.dial-val b{font-weight:600;font-size:1.0625rem;text-align:right}
.dial-val i,.dial-rank{text-align:right;white-space:nowrap}
.dial-track{position:relative;height:100%;border-right:1px solid var(--line);
 background:repeating-linear-gradient(90deg,var(--line) 0 1px,transparent 1px calc(100%/var(--m)))}
.dial-track s{position:absolute;top:50%;transform:translateY(-50%)}
.dial-bar{height:.625rem;background:color-mix(in srgb,var(--c) 30%,var(--panel));border-radius:.3125rem}
.dial-track .dial-dot{width:.9375rem;height:.9375rem;transform:translate(-50%,-50%);border-radius:50%;
 background:var(--c);box-shadow:0 0 0 2px var(--panel)}

/* the band: rows whose rank range reaches 1 */
.dial-band{--wash:color-mix(in srgb,var(--zone-t) 55%,var(--panel));background:var(--wash);border-radius:.5rem;
 box-shadow:inset 4px 0 var(--zone)}
.dial-band .dial-row{height:3rem}
.dial-band .dial-bar{background:color-mix(in srgb,var(--c) 38%,var(--wash))}
.dial-band .dial-dot{box-shadow:0 0 0 2px var(--wash)}
.dial-band .dial-rank{color:var(--ink);font-weight:600}
.dial-note{padding:.25rem 1rem;font-size:.9375rem;color:var(--ink);text-wrap:balance}
.dial .dial-note{padding:.375rem 1rem .875rem}
.dial-band+.dial-rest,.dial-rest+.dial-band{margin-top:.375rem}

.dial-foot{max-width:var(--col);margin:1.5rem 0 0;font-size:.875rem;line-height:1.6;color:var(--ink2)}

.dial-more summary{width:fit-content;margin:1.25rem auto 0;padding:.75rem 1.375rem;border:1px solid var(--grey);
 border-radius:2rem;font-size:.9375rem;line-height:1.2;cursor:pointer;list-style:none}
.dial-more summary::-webkit-details-marker{display:none}
.dial-more summary:hover{border-color:var(--ink)}
.dial-more summary:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.dial-more[open] .dial-closed,.dial-more:not([open]) .dial-open{display:none}
/* Opened, the control follows the rows it added. */
.dial-more[open]{display:flex;flex-direction:column}
.dial-more[open] summary{order:1}

@media screen and (min-width:1000px){.dial-foot{max-width:none;columns:2;column-gap:3.5rem}}

/* a run without rank ranges has no last column */
.dial-plain .dial-grid{grid-template-columns:16.5rem minmax(0,1fr) 3.25rem 6.25rem}

@container (max-width:960px){
 .dial-grid{grid-template-columns:12.5rem minmax(0,1fr) 3rem 6rem 4.5rem;column-gap:.875rem;padding:0 .75rem}
 .dial-plain .dial-grid{grid-template-columns:12.5rem minmax(0,1fr) 3rem 6rem}
 .dial .dial-note{padding-left:.75rem;padding-right:.75rem}
 .dial-name{line-height:1.25}
 .dial-name i{display:block;font-size:.8125rem}
}
/* phone and upright tablet: name and score on one line, the scale under it, then the places and the interval */
@container (max-width:780px){
 .dial-grid,.dial-plain .dial-grid{grid-template-columns:minmax(0,1fr) auto;gap:.375rem .75rem}
 .dial-cols{padding-bottom:.375rem}
 .dial-cols>span{display:none}
 .dial-ticks{grid-column:1/-1}
 .dial-row,.dial-band .dial-row{height:auto;padding-top:.75rem;padding-bottom:.625rem;align-items:baseline}
 .dial-name{white-space:normal}
 .dial-name i{display:inline;font-size:.875rem}
 .dial-val b{grid-row:1;grid-column:2}
 .dial-track{grid-row:2;grid-column:1/-1;height:1.125rem}
 .dial-rank{grid-row:3;grid-column:1;text-align:left;margin-top:-.125rem}
 .dial-val i{grid-row:3;grid-column:2;margin-top:-.125rem}
 .dial-rank::before{content:"Could rank "}
}

/* forced colours drop backgrounds, and the marks are backgrounds */
@media (forced-colors:active){
 .dial-bar,.dial-band .dial-bar{forced-color-adjust:none;background:CanvasText}
 .dial-track .dial-dot{forced-color-adjust:none;box-shadow:0 0 0 2px Canvas}
}
@media print{
 .dial *{print-color-adjust:exact}
 .dial-more::details-content{content-visibility:visible}
 .dial-more summary{display:none}
}
"""


def _pct(share: float) -> str:
    return f"{share * 100:.3f}%"


def _score_text(value: float) -> str:
    return f"{value:.1f}"


def _is_ranked(row: dict) -> bool:
    return bool(row.get("ranked_eligible", True))


def _has_range(row: dict) -> bool:
    return (_is_ranked(row) and row.get("rank_lo") is not None
            and row.get("rank_hi") is not None)


def _in_band(row: dict) -> bool:
    return _has_range(row) and row["rank_lo"] == 1


# --- scales ---------------------------------------------------------------

def _scale_start(rows: list[dict]) -> int:
    """The last gridline strictly below every interval (0 at the lowest)."""
    lowest = min(r["score"]["lo"] for r in rows)
    return max(0, SCORE_GRID * (math.ceil(lowest / SCORE_GRID) - 1))


def _score_ticks(start: int) -> list[int]:
    """The start, each multiple of a round step, and 100: 65, 70, 80, 90, 100."""
    span = SCORE_MAX - start
    step = next(s for widest, s in SCORE_TICK_STEPS if span <= widest)
    first = step * (start // step + 1)
    return [start, *range(first, SCORE_MAX, step), SCORE_MAX]


def _score_share(value: float, start: int) -> float:
    return (value - start) / (SCORE_MAX - start)


# --- marks ----------------------------------------------------------------

def _marks(left: float, right: float, dot: float) -> str:
    return (f'<s class="dial-bar" style="left:{_pct(left)};right:{_pct(1 - right)}"></s>'
            f'<s class="dial-dot" style="left:{_pct(dot)}"></s>')


def _rank_cell(row: dict) -> str:
    """The rank range as a figure: "1\u20135"."""
    if not _is_ranked(row):
        return PROVISIONAL_TEXT
    if not _has_range(row):
        return NO_RANGE_TEXT
    if row["rank_lo"] == row["rank_hi"]:
        return str(row["rank_lo"])
    return f'{row["rank_lo"]}\u2013{row["rank_hi"]}'


def _score_track(row: dict, start: int) -> str:
    score = row["score"]
    lo, hi, value = (_score_share(score[k], start) for k in ("lo", "hi", "value"))
    return f'<span class="dial-track dial-score" aria-hidden="true">{_marks(lo, hi, value)}</span>'


def _rank_words(row: dict) -> str:
    """The rank range as the screen-reader sentence says it."""
    if not _is_ranked(row):
        return "provisional, not ranked"
    if not _has_range(row):
        return "no rank range"
    if row["rank_lo"] == row["rank_hi"]:
        return f'could hold position {row["rank_lo"]} only'
    return f'could hold positions {row["rank_lo"]} to {row["rank_hi"]}'


def _row_sentence(row: dict, lab: str) -> str:
    value, lo, hi = (_score_text(row["score"][k]) for k in ("value", "lo", "hi"))
    return (f'{row["label"]}, {lab}: score {value}, 95% interval {lo} to {hi}, '
            f'{_rank_words(row)}')


def _row_html(row: dict, has_ranks: bool, start: int, color: str, lab: str) -> str:
    value, lo, hi = (_score_text(row["score"][k]) for k in ("value", "lo", "hi"))
    rank = f'<span class="dial-rank" aria-hidden="true">{_rank_cell(row)}</span>' if has_ranks else ""
    return (f'<li class="dial-row dial-grid" style="--c:{escape(color)}">'
            f'<span class="dial-sr">{escape(_row_sentence(row, lab))}</span>'
            f'<span class="dial-name" aria-hidden="true"><b>{escape(row["label"])}</b> '
            f'<i>{escape(lab)}</i></span>'
            f'{_score_track(row, start)}'
            f'<span class="dial-val" aria-hidden="true"><b>{value}</b> '
            f'<i>[{lo}, {hi}]</i></span>{rank}</li>')


# --- generated notes ------------------------------------------------------

def _band_note(band: list[dict]) -> str:
    """Why no model is named first; empty when one range alone reaches it."""
    count = len(band)
    if count < 2:
        return ""
    if count == 2:
        return "Both ranges reach first, so no model is named first."
    words = NUMBER_WORDS[count] if count < len(NUMBER_WORDS) else str(count)
    return f"All {words} ranges reach first, so no model is named first."


def _overlap_model(rows: list[dict]) -> dict | None:
    """The case that makes the paired-test point concrete: the best score
    outside the band whose interval still overlaps the top score's."""
    ranked = [r for r in rows if _has_range(r)]
    if not ranked:
        return None

    top = max(ranked, key=lambda r: r["score"]["value"])
    outside = [r for r in ranked if r is not top and not _in_band(r)
               and r["score"]["hi"] >= top["score"]["lo"]
               and r["score"]["lo"] <= top["score"]["hi"]]
    return max(outside, key=lambda r: r["score"]["value"], default=None)


def _overlap_note(rows: list[dict]) -> str:
    model = _overlap_model(rows)
    if model is None:
        return ""
    return (f'That is why {model["label"]}, whose score interval overlaps the top '
            f'score’s, has a range that starts at {model["rank_lo"]}.')


def _scale_note(start: int) -> str:
    return f"The score scale starts at {start}, not 0." if start else ""


# --- assembly -------------------------------------------------------------

def _tick(text: int, share: float) -> str:
    return f'<span style="left:{_pct(share)}">{text}</span>'


def _head_html(start: int, has_ranks: bool) -> str:
    ticks = "".join(_tick(t, _score_share(t, start)) for t in _score_ticks(start))
    rank = f"<span>{RANK_HEAD}</span>" if has_ranks else ""
    return (f'<div class="dial-cols dial-grid" aria-hidden="true">'
            f'<div class="dial-ticks">{ticks}</div>'
            f'<span>{SCORE_HEAD}</span><span class="dial-iv">{INTERVAL_HEAD}</span>{rank}</div>')


def _note_html(band: list[dict]) -> str:
    note = _band_note(band)
    return f'<p class="dial-note">{note}</p>' if note else ""


def _shown_count(rows: list[dict]) -> int:
    """How many rows show before the disclosure: at least SHOWN, always through
    the band and the next model, and as far as the model the foot note names."""
    shown = SHOWN
    band = [i for i, r in enumerate(rows) if _in_band(r)]
    if band:
        shown = max(shown, band[-1] + 2)

    named = _overlap_model(rows)
    if named is not None:
        shown = max(shown, next(i for i, r in enumerate(rows) if r is named) + 1)
    return shown if len(rows) - shown >= MIN_FOLDED else len(rows)


def _list_html(drawn: list[str], first: int) -> str:
    """One ordered list whose numbering starts at the 0-based row `first`."""
    items = "\n".join(drawn)
    return f'<ol start="{first + 1}">\n{items}\n</ol>'


def _fold_html(drawn: list[str], shown: int) -> str:
    folded = drawn[shown:]
    if not folded:
        return ""
    return (f'<details class="dial-more"><summary>'
            f'<span class="dial-closed">Show the other {len(folded)} models</span>'
            f'<span class="dial-open">{FOLD_OPEN_TEXT}</span></summary>'
            f'{_list_html(folded, shown)}</details>')


def _body_html(rows: list[dict], drawn: list[str], note: str) -> str:
    """The rows in score order, cut into runs inside and outside the band, then
    the fold. The note goes with the first run in the band."""
    shown = _shown_count(rows)
    out = []
    for inside, run in groupby(range(shown), key=lambda i: _in_band(rows[i])):
        places = list(run)
        listing = _list_html(drawn[places[0]:places[-1] + 1], places[0])
        if not inside:
            out.append(f'<div class="dial-rest">{listing}</div>')
            continue
        out.append(f'<div class="dial-band">{listing}{note}</div>')
        note = ""

    out.append(_fold_html(drawn, shown))
    return "\n".join(part for part in out if part)


def _foot_html(rows: list[dict], has_ranks: bool, start: int) -> str:
    scale = _scale_note(start)
    if not has_ranks:
        return f'<p>{NO_RANKS_NOTE} {scale}</p>'.replace(" </p>", "</p>")

    words = " ".join(t for t in (PAIRED_NOTE, escape(_overlap_note(rows)), scale) if t)
    return f"<p>{words}</p>"


def _figure_label(count: int, has_ranks: bool) -> str:
    what = "Rank range and score interval" if has_ranks else "Score interval"
    models = "the one current model" if count == 1 else f"each of the {count} current models"
    return f"{what} for {models}"


def render(rows: list[dict], lab_color: Callable[[str], str],
           lab_name: Callable[[str], str]) -> str:
    """The whole figure, or nothing when there is no model to draw."""
    if not rows:
        return ""

    n = sum(_is_ranked(r) for r in rows)
    start = _scale_start(rows)
    has_ranks = any(_has_range(r) for r in rows)
    band = [r for r in rows if _in_band(r)]

    drawn = [_row_html(row, has_ranks, start, lab_color(row["provider"]),
                       lab_name(row["provider"])) for row in rows]

    kind = "dial-ranked" if has_ranks else "dial-plain"
    gridlines = (SCORE_MAX - start) // SCORE_GRID
    return (f'<figure class="dial" aria-label="{_figure_label(len(rows), has_ranks)}">\n'
            f'<div class="dial-panel {kind}" style="--m:{gridlines}">\n'
            f'{_head_html(start, has_ranks)}\n'
            f'{_body_html(rows, drawn, _note_html(band))}\n'
            f'<figcaption class="dial-foot">{_foot_html(rows, has_ranks, start)}</figcaption>\n'
            f'</div>\n</figure>')


# --- the README's copy ------------------------------------------------------

SVG_W = 960
SVG_ROW, SVG_TOP, SVG_FOOT = 34, 112, 62       # a row, the first row's top, the source line
SVG_TRACK = (310, 710)                         # the score scale, left and right
SVG_SCORE_X, SVG_RANGE_X, SVG_RANK_X = 776, 862, 936
SVG_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def render_svg(rows: list[dict], title: str, source: str, inks: dict,
               lab_ink: Callable[[str], str], lab_name: Callable[[str], str]) -> str:
    """docs/ranking.svg: every current model on one score scale, with literal
    colours and system type, because GitHub shows it as an image."""
    if not rows:
        return ""
    start = _scale_start(rows)
    left, right = SVG_TRACK
    bottom = SVG_TOP + SVG_ROW * len(rows)
    height = bottom + SVG_FOOT

    def at(value: float) -> float:
        return left + _score_share(value, start) * (right - left)

    def text(x: float, y: float, words: str, size: int, ink: str = "ink2", extra: str = "") -> str:
        return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{inks[ink]}" {extra}>{words}</text>'

    end = 'text-anchor="end"'
    out = text(24, 42, escape(title), 24, "ink", 'font-weight="700"')
    out += text(24, 68, "Ship Sense Score with its 95% interval, and the places each model could hold.", 15)
    for x, words in ((SVG_SCORE_X, SCORE_HEAD), (SVG_RANGE_X, "95% interval"), (SVG_RANK_X, RANK_HEAD)):
        out += text(x, SVG_TOP - 10, words, 13, extra=end)
    for tick in _score_ticks(start):
        out += text(at(tick), SVG_TOP - 10, str(tick), 13, extra='text-anchor="middle"')
    for i, row in enumerate(rows):
        if _in_band(row):
            out += (f'<rect x="12" y="{SVG_TOP + i * SVG_ROW}" width="{SVG_W - 24}" height="{SVG_ROW}" '
                    f'fill="{inks["zone-t"]}" fill-opacity=".55"/>'
                    f'<rect x="12" y="{SVG_TOP + i * SVG_ROW}" width="4" height="{SVG_ROW}" fill="{inks["zone"]}"/>')
    for tick in range(start, SCORE_MAX + 1, SCORE_GRID):
        out += (f'<path d="M{at(tick):.1f} {SVG_TOP}V{bottom}" stroke="{inks["ink"]}" stroke-opacity=".1"/>')
    for i, row in enumerate(rows):
        y = SVG_TOP + (i + 0.5) * SVG_ROW
        value, lo, hi = (row["score"][k] for k in ("value", "lo", "hi"))
        ink = lab_ink(row["provider"])
        name = (f'{escape(row["label"])}<tspan dx="8" font-size="13" font-weight="400" fill="{inks["ink2"]}">'
                f'{escape(lab_name(row["provider"]))}</tspan>')
        out += text(24, y + 5, name, 16, "ink", 'font-weight="600"')
        out += (f'<rect x="{at(lo):.1f}" y="{y - 4}" width="{at(hi) - at(lo):.1f}" height="8" rx="4" '
                f'fill="{ink}" fill-opacity=".35"/>'
                f'<circle cx="{at(value):.1f}" cy="{y}" r="6.5" fill="{ink}"/>')
        out += text(SVG_SCORE_X, y + 5, _score_text(value), 16, "ink", f'{end} font-weight="600"')
        out += text(SVG_RANGE_X, y + 5, f"{_score_text(lo)}\u2013{_score_text(hi)}", 12, extra=end)
        out += text(SVG_RANK_X, y + 5, _rank_cell(row), 14, "ink" if _in_band(row) else "ink2", end)
    out += text(24, bottom + 28, escape(source), 13)
    out += text(24, bottom + 47, f"Yellow: could rank first. {_scale_note(start)}".strip(), 13)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SVG_W} {height}" width="{SVG_W}" height="{height}" '
            f'font-family="{SVG_FONT}" font-variant-numeric="tabular-nums">'
            f'<rect width="{SVG_W}" height="{height}" fill="{inks["panel"]}"/>{out}</svg>\n')
