"""The page's hero chart, "the dial": every current model on one row, with the
positions it could hold beside the score it got.

    name  lab   |1|   5    10   15 ... N     65  70    80    90   100
    Model A Lab |●|■■■■                                      ■●■   97.1 [95.5, 98.5]
    Model B Lab |■|●■■■■■■■  band note                      ■●■    96.8 [95.4, 98.0]
    ------------ the yellow band: rows whose rank range reaches 1 -------------
    Model C Lab     ■■●■■■■■■                             ■●■      93.7 [91.4, 95.8]

Pure drawing: src.leaderboard passes the ranked rows and the lab colour and
name lookups in, so this module reads no file and imports nothing from there.
Every figure, tick and note is computed from the rows. Layout is CSS container
queries on percent positions, so it restacks for a phone without JavaScript.
The stacked layout folds the rows after the band and its next model into a
native <details>; the wide layout shows that <details>' content while closed.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from html import escape
from itertools import groupby

SCORE_MAX = 100
SCORE_GRID = 5                  # points between hairlines; the scale starts on one
RANK_TICK_LABELS = 6            # aim for about this many numbers on the rank scale
RANK_TICK_STEPS = (1, 2, 5, 10, 20, 50)
SCORE_TICK_STEPS = ((20, 5), (50, 10), (SCORE_MAX, 20))    # (widest span, step)

# The band note sits right of the band's longest bar when this share of the
# rank scale is free there; otherwise it gets its own line under the band.
NOTE_ROOM = 0.36

# The stacked layout keeps the rows past the shown ones behind a disclosure,
# unless so few are left that a control would cost more than it saves.
MIN_FOLDED = 4
SHOWN_WITHOUT_BAND = 6

NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven",
                "eight", "nine", "ten", "eleven", "twelve")

RANK_HEAD = "Every position each model could hold (95% rank range)"
SCORE_HEAD = "Ship Sense Score, 95% interval"
PAIRED_NOTE = ("Rank ranges come from paired tests on the same cases, not from whether "
               "two score intervals overlap.")
NO_RANKS_NOTE = "Rank ranges are not available for this run."
PLACE_NOTE = "On the rank scale, the dot is the model’s place by score."
NO_RANGE_TEXT = "No rank range"
PROVISIONAL_TEXT = "Provisional, not ranked"
FOLD_OPEN_TEXT = "Show fewer models"

CSS = """
.dial{container-type:inline-size;margin:0;color:var(--ink);font:400 12px/1.4 var(--read)}
.dial ol,.dial p{margin:0;padding:0;max-width:none}
.dial ol{list-style:none}
.dial b,.dial i,.dial s{font-style:normal;text-decoration:none}
.dial-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.dial-panel{--line:color-mix(in srgb,var(--ink) 11%,transparent);--pad:24px;position:relative;
 background:var(--panel);border:1px solid color-mix(in srgb,var(--ink2) 38%,transparent);
 border-radius:6px;padding:12px var(--pad) 0;overflow:hidden}
.dial-grid{display:grid;grid-template-columns:236px minmax(0,480fr) minmax(0,294fr) 142px;column-gap:40px}

/* column heads and tick numbers */
.dial-cols{align-items:end}
.dial-cols p{color:var(--ink);font-weight:700;font-size:13px;margin-bottom:4px;text-wrap:balance}
.dial-rank-head{grid-column:2}
.dial-score-head{grid-column:3/5}
.dial-ticks{position:relative;height:20px;color:var(--ink2);grid-row:2}
.dial-rank-ticks{grid-column:2}
.dial-score-ticks{grid-column:3}
.dial-ticks span{position:absolute;bottom:0;transform:translateX(-50%);line-height:20px}
.dial-ticks .dial-one{width:calc(100%/var(--n));text-align:center;background:var(--zone);
 color:var(--on-zone);font-weight:700;border-radius:3px 3px 0 0}

/* one row per model */
.dial-row{height:19px;align-items:center}
.dial-name{font-size:12px;white-space:nowrap}
.dial-name b{font:500 15px/1 var(--head);margin-right:6px}
.dial-name i,.dial-val i{color:var(--ink2)}
.dial-val{text-align:right;white-space:nowrap}
.dial-val b{font-weight:400}
.dial-track{position:relative;height:100%;border-right:1px solid var(--line)}
.dial-rank{background:repeating-linear-gradient(90deg,var(--line) 0 1px,transparent 1px calc(100%/var(--n)))}
.dial-score{background:repeating-linear-gradient(90deg,var(--line) 0 1px,transparent 1px calc(100%/var(--m)))}
.dial-track s{position:absolute;top:50%;transform:translateY(-50%)}
.dial-bar{height:6px;background:var(--grey);border-radius:1px}
.dial-track .dial-dot{width:9px;height:9px;transform:translate(-50%,-50%);border-radius:50%;
 background:var(--c);box-shadow:0 0 0 1.5px var(--panel)}
.dial-score .dial-dot{width:8px;height:8px}
.dial-track em{position:absolute;left:4px;top:50%;transform:translateY(-50%);font-style:normal;
 color:var(--ink2);background:var(--panel);padding:0 4px}

/* the band: rows whose rank range reaches 1 */
.dial-band{position:relative;margin:0 calc(-1*var(--pad));background:var(--zone-t)}
.dial-band .dial-row{height:36px;padding:0 var(--pad)}
.dial-band .dial-name b{font-size:19px;font-weight:600;margin-right:8px}
.dial-band .dial-val b{font-size:15px;font-weight:700}
.dial-band .dial-rank{background:linear-gradient(var(--zone),var(--zone)) 0 0/calc(100%/var(--n)) 100% no-repeat,
 repeating-linear-gradient(90deg,var(--line) 0 1px,transparent 1px calc(100%/var(--n)))}
.dial-band .dial-bar{height:14px;background:var(--ink)}
.dial-band .dial-dot{width:14px;height:14px;box-shadow:0 0 0 2px var(--panel)}
.dial-band .dial-score .dial-dot{width:10px;height:10px;box-shadow:0 0 0 1.5px var(--panel)}
.dial-band+.dial-rest{padding-top:7px}
.dial-rest+.dial-band{margin-top:7px}
.dial-note{font-size:13px;line-height:1.45;text-wrap:balance}
.dial .dial-note{padding:2px var(--pad) 12px}
.dial-note span{grid-column:2}
.dial .dial-beside{position:absolute;inset:0;align-items:center;padding:0 var(--pad);pointer-events:none}
.dial-beside span{margin-left:calc(var(--x) + 20px);max-width:180px}

.dial-foot{margin:8px calc(-1*var(--pad)) 0;padding:11px var(--pad) 13px;font-size:12.5px;line-height:1.55;
 border-top:1px solid color-mix(in srgb,var(--ink2) 38%,transparent)}
.dial-foot p+p{color:var(--ink2)}

/* the fold: a control on stacked layouts only */
.dial-more summary{margin:10px 0 6px;padding:12px 14px;border:1.5px solid var(--ink);border-radius:4px;
 font-size:14px;cursor:pointer}
.dial-more summary:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.dial-more[open] .dial-closed,.dial-more:not([open]) .dial-open{display:none}

/* Wide: show the closed details' content and drop its control. A browser
   without ::details-content skips this block and keeps a working control. */
@supports selector(::details-content){
 @container (min-width:860.02px){
  .dial-more::details-content{content-visibility:visible}
  .dial-more summary{display:none}
 }
}

/* a run without rank ranges: the score side takes the room */
.dial-plain .dial-grid{grid-template-columns:236px minmax(0,1fr) 142px}
.dial-plain .dial-score-head{grid-column:2/4}
.dial-plain .dial-score-ticks{grid-column:2}

@container (max-width:1140px){
 .dial-grid{grid-template-columns:212px minmax(0,3fr) minmax(0,2fr) 126px;column-gap:20px}
 .dial-band .dial-name b{font-size:17px}
 .dial-band .dial-val b{font-size:14px}
 .dial .dial-beside{position:static;display:block;padding:2px var(--pad) 12px}
 .dial-beside span{margin:0;max-width:none}
}

/* phone and small tablet: name and score on one line, the bar under it */
@container (max-width:860px){
 .dial-panel{--pad:14px;padding-top:14px}
 .dial-grid,.dial-plain .dial-grid{grid-template-columns:minmax(0,1fr) auto;column-gap:10px}
 .dial-cols>*,.dial-plain .dial-cols>*{grid-column:1/-1}
 .dial-score-head{grid-row:1;text-align:right}
 .dial-rank-head{grid-row:2}
 .dial-ticks{grid-row:3}
 .dial-ranked .dial-score,.dial-ranked .dial-score-ticks,.dial-ranked .dial-scale{display:none}
 .dial-row{height:auto;padding:7px 0 5px;row-gap:3px;align-items:baseline}
 .dial-band .dial-row{height:auto;padding:8px var(--pad) 6px}
 .dial-name{white-space:normal;font-size:12px;line-height:1.3}
 .dial-name i{display:inline-block}
 .dial-name b{font-size:16px;line-height:1.2}
 .dial-band .dial-name b{font-size:18px}
 .dial-val{grid-row:1;grid-column:2;font-size:13px}
 .dial-val i{font-size:12px}
 .dial-track{grid-row:2;grid-column:1/-1;height:14px}
 .dial-bar{height:7px}
 .dial-band .dial-track{height:20px}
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


def _rank_ticks(n: int) -> list[int]:
    """1, round positions between, and n: 1, 5, 10, 15, 20, 24. A round number
    too close to either end is dropped so two labels never touch."""
    if n == 1:
        return [1]
    step = next((s for s in RANK_TICK_STEPS if n <= s * RANK_TICK_LABELS),
                RANK_TICK_STEPS[-1])
    room = step / 2
    middle = [t for t in range(step, n, step) if t - 1 >= room and n - t >= room]
    return [1, *middle, n]


def _score_share(value: float, start: int) -> float:
    return (value - start) / (SCORE_MAX - start)


def _place_share(place: int, n: int) -> float:
    """Middle of a position's column on the rank scale."""
    return (place - 0.5) / n


# --- marks ----------------------------------------------------------------

def _marks(left: float, right: float, dot: float) -> str:
    return (f'<s class="dial-bar" style="left:{_pct(left)};right:{_pct(1 - right)}"></s>'
            f'<s class="dial-dot" style="left:{_pct(dot)}"></s>')


def _rank_track(row: dict, place: int, n: int) -> str:
    if not _has_range(row):
        text = NO_RANGE_TEXT if _is_ranked(row) else PROVISIONAL_TEXT
        return f'<span class="dial-track dial-rank" aria-hidden="true"><em>{text}</em></span>'

    marks = _marks((row["rank_lo"] - 1) / n, row["rank_hi"] / n, _place_share(place, n))
    return f'<span class="dial-track dial-rank" aria-hidden="true">{marks}</span>'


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


def _row_html(row: dict, rank_track: str, start: int, color: str, lab: str) -> str:
    value, lo, hi = (_score_text(row["score"][k]) for k in ("value", "lo", "hi"))
    return (f'<li class="dial-row dial-grid" style="--c:{escape(color)}">'
            f'<span class="dial-sr">{escape(_row_sentence(row, lab))}</span>'
            f'<span class="dial-name" aria-hidden="true"><b>{escape(row["label"])}</b> '
            f'<i>{escape(lab)}</i></span>'
            f'{rank_track}{_score_track(row, start)}'
            f'<span class="dial-val" aria-hidden="true"><b>{value}</b> '
            f'<i>[{lo}, {hi}]</i></span></li>')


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


def _rank_head(n: int, band: list[dict]) -> str:
    ticks = [_tick(t, _place_share(t, n)) for t in _rank_ticks(n)]
    if band:
        ticks[0] = ticks[0].replace("<span", '<span class="dial-one"', 1)
    return (f'<p class="dial-rank-head">{RANK_HEAD}</p>'
            f'<div class="dial-ticks dial-rank-ticks" aria-hidden="true">{"".join(ticks)}</div>')


def _score_head(start: int) -> str:
    ticks = "".join(_tick(t, _score_share(t, start)) for t in _score_ticks(start))
    return (f'<p class="dial-score-head">{SCORE_HEAD}</p>'
            f'<div class="dial-ticks dial-score-ticks" aria-hidden="true">{ticks}</div>')


def _note_html(band: list[dict], n: int) -> str:
    note = _band_note(band)
    if not note:
        return ""

    reach = max(r["rank_hi"] for r in band) / n
    if 1 - reach < NOTE_ROOM:
        return f'<p class="dial-note"><span>{note}</span></p>'
    return (f'<p class="dial-note dial-beside dial-grid">'
            f'<span style="--x:{_pct(reach)}">{note}</span></p>')


def _shown_count(rows: list[dict]) -> int:
    """How many rows the stacked layout shows before its fold: through the band
    and the next model, and as far as the model the foot note names."""
    band = [i for i, r in enumerate(rows) if _in_band(r)]
    if not band:
        shown = SHOWN_WITHOUT_BAND
    else:
        shown = band[-1] + 2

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

    first = " ".join(t for t in (PAIRED_NOTE, escape(_overlap_note(rows))) if t)
    scale = f' <span class="dial-scale">{scale}</span>' if scale else ""
    return f"<p>{first}</p><p>{PLACE_NOTE}{scale}</p>"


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

    drawn = []
    place = 0
    for row in rows:
        place += _is_ranked(row)
        track = _rank_track(row, place, n) if has_ranks else ""
        drawn.append(_row_html(row, track, start, lab_color(row["provider"]),
                               lab_name(row["provider"])))

    kind = "dial-ranked" if has_ranks else "dial-plain"
    gridlines = (SCORE_MAX - start) // SCORE_GRID
    rank_head = _rank_head(n, band) if has_ranks else ""
    return (f'<figure class="dial" aria-label="{_figure_label(len(rows), has_ranks)}">\n'
            f'<div class="dial-panel {kind}" style="--n:{max(n, 1)};--m:{gridlines}">\n'
            f'<div class="dial-cols dial-grid">{rank_head}{_score_head(start)}</div>\n'
            f'{_body_html(rows, drawn, _note_html(band, n))}\n'
            f'<figcaption class="dial-foot">{_foot_html(rows, has_ranks, start)}</figcaption>\n'
            f'</div>\n</figure>')
