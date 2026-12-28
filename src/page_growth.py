"""Three charts of what changes as new models come out, drawn from `growth.json`
(made by src.growth): how fast errors halve, which kinds of miss are going away,
and what a run at a given score costs.

Pure drawing, like src.page_dial: the caller passes the data and the lab name
lookup in. Marks sit on percent positions, so one drawing serves a phone and a
desktop without JavaScript, and every figure is also in a table.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from datetime import date
from html import escape

ERROR_TICKS = (48, 24, 12, 6, 3)      # each line is half the one above it
ERROR_RANGE = (1.9, 72.0)
COST_TICKS = (10, 1, 0.1)
COST_RANGE = (0.1, 20.0)
MISS_SCALE = 50                   # per cent of possible credit at the scale's end
LABEL_STEP = 0.85                 # name a new best at least 15% below the last one named
EDGE_DAYS = 24                    # room before the first and after the last date
LAST_TICK = 96.0                  # a date label past this would leave the plot

SCORES_HEAD = "Every model’s score and skills"       # the heading of the chart that follows
PACE_TITLE = "Newer models make fewer mistakes"
MISS_TITLE = "Which mistakes are going away"
COST_TITLE = "What a good score costs"

CSS = """
.grow h3{font:600 1.75rem/1.2 var(--head);letter-spacing:-.01em;color:var(--ink);text-wrap:balance}
.grow :is(h3,.gsub,.gfoot){max-width:var(--col)}
.grow h3{margin-top:0;margin-bottom:.75rem}
.grow figure{margin:0 0 4rem;font-family:var(--read)}
.grow .gsub{font:400 1.0625rem/1.65 var(--prose);color:var(--text);margin-top:0;margin-bottom:2.25rem;text-wrap:pretty}
.grow .gfoot{font-size:.875rem;line-height:1.6;color:var(--muted);margin-top:1.75rem;margin-bottom:1.25rem}
.gplot{position:relative;height:30rem;margin:0 .5rem 4rem 2.75rem;border-bottom:1px solid var(--grey)}
.gplot>*{position:absolute}
.gplot .gy{left:0;right:0;border-top:1px solid var(--rule)}
.gplot .gy span{position:absolute;right:100%;top:0;transform:translateY(-50%);padding-right:.75rem;
 font-size:.875rem;color:var(--muted);white-space:nowrap}
.gplot .gx{top:100%;padding-top:.75rem;font-size:.875rem;color:var(--muted);transform:translateX(-50%);white-space:nowrap}
.gplot .gpt{width:.5625rem;height:.5625rem;transform:translate(-50%,-50%);border-radius:50%;background:var(--quiet)}
.gplot .grec{width:1rem;height:1rem;background:var(--c);border:2.5px solid var(--panel)}
.gplot .gh{border-top:2px solid var(--ink);margin-top:-1px}
.gplot .gv{border-left:2px solid var(--ink);margin-left:-1px}
.gplot .glab{font-size:.875rem;line-height:1.3;color:var(--ink);white-space:nowrap}
.gplot .glab b{font-weight:600;font-size:1rem}
.gplot .glab i{font-style:normal;color:var(--muted)}
#cost .gplot{margin-right:9.5rem}
#cost .glab{background:var(--panel);padding:0 .25rem 0 0}
#cost .gend{background:none;left:100%;transform:translateY(-.75rem);padding-left:.75rem}
.gplot .gl80{border-color:var(--grey)}.gplot .gl90{border-color:var(--muted)}

/* one row per kind of mistake: where it was, where it is */
.gmiss{margin:0;padding:0;list-style:none;font-variant-numeric:tabular-nums}
.gmiss li{display:grid;grid-template-columns:20rem minmax(0,1fr) repeat(3,5.5rem);gap:0 1rem;align-items:center;
 min-height:4rem;border-top:1px solid var(--rule)}
.gmiss li:last-child{border-bottom:1px solid var(--rule)}
.gmiss .ghead{min-height:0;padding-bottom:.75rem;border:0;align-items:end;font-size:.8125rem;line-height:1.35;color:var(--muted)}
.gmiss h4{margin:0;font:600 1rem/1.35 var(--read);color:var(--ink)}
.gmiss h4 span{display:block;font-weight:400;font-size:.8125rem;color:var(--muted)}
.gmiss b,.ghead span{font-weight:400;text-align:right}
.gmiss b{font-size:1rem;color:var(--muted)}
.gmiss .gnow{font-weight:600;color:var(--ink)}
.gtrack{position:relative;height:1.25rem}
.gtrack>*{position:absolute;top:50%;transform:translate(-50%,-50%)}
.gtrack .grun{height:.375rem;border-radius:.1875rem;background:var(--rule);transform:translateY(-50%)}
.gtrack .gwas{width:.875rem;height:.875rem;border-radius:50%;background:var(--panel);border:2px solid var(--grey)}
.gtrack .gis{width:1rem;height:1rem;border-radius:50%;background:var(--ink)}
.gtrack .gtop{width:.1875rem;height:1.375rem;border-radius:.125rem;background:var(--ink);box-shadow:0 0 0 2px var(--panel)}
.gkey{display:flex;flex-wrap:wrap;gap:.25rem 1.75rem;margin:0 0 1.5rem;font-size:.875rem;color:var(--text)}
.gkey span{display:inline-flex;align-items:center;gap:.5rem}
.gkey .gtrack{width:1rem}
.gkey .gtrack i{left:50%}
.grow table{width:100%}
.grow tbody th{border-bottom:1px solid var(--hair)}
.grow td.n,.grow th.n{text-align:right;white-space:nowrap}
@media(max-width:1000px){.gmiss li{grid-template-columns:15rem minmax(0,1fr) repeat(3,3.75rem);gap:0 .75rem}}
/* The page's split: a chart's title on the left, what it shows on the right. */
@media screen and (min-width:1000px){
.grow figure{display:grid;grid-template-columns:var(--split);column-gap:3.5rem;align-items:baseline}
.grow figure>*{grid-column:1/-1;min-width:0}
.grow figure>h3{grid-column:1}
.grow figure>.gsub{grid-column:2}
.grow .gfoot{max-width:none;columns:2;column-gap:3.5rem}
#cost .gplot{height:24rem}
/* Grid items' margins add up, where a block's would overlap. */
.grow .gplot~.gfoot{margin-top:-.25rem}
.grow figure>.gdetail{margin-bottom:0}
}
/* a model's name reads from the left, like the level before it */
#cost :is(th,td):nth-child(2){text-align:left}
/* The last chart's table and the full scatter after it are one list, not two boxes. */
.grow figure:last-child,.grow figure:last-child>.gdetail{margin-bottom:0}
.grow figure:last-child>.gdetail{border-bottom:0}
@media(max-width:760px){.grow figure{margin-bottom:3.5rem}.grow h3{font-size:1.5rem}
 .grow table:not(.hist):not(.matrix):not(.stack) :is(th,td):first-child{padding-left:0}
 /* Five periods with intervals do not fit across: each takes a line under the mistake. */
 #misses table,#misses tbody{display:block}
 #misses thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
 #misses tbody tr{display:block;padding:.875rem 0;border-top:1px solid var(--rule)}
 #misses table:not(.hist):not(.matrix):not(.stack) tbody :is(th,td){display:flex;justify-content:space-between;
  padding:.125rem 0;border:0}
 #misses td::before{content:attr(data-label);color:var(--muted)}
 .grow .gsub{margin-bottom:1.75rem}
 .gplot{height:22rem;margin-left:2.25rem}.gplot .gmid,#cost .glab i,#cost .glab br{display:none}
 #cost .gplot{margin-right:6.75rem}
 .gmiss li{grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem .5rem;padding:1rem 0}
 .gmiss li>:is(h4,.gtrack){grid-column:1/-1}.gmiss .ghead{padding:0 0 .75rem}.ghead>i{display:none}
 .gmiss b,.ghead span{text-align:left}}
@media(max-width:374px){#cost .glab{font-size:.6875rem}#cost td:nth-child(2){white-space:normal}}
@media(forced-colors:active){.gtrack .gis,.gtrack .gtop,.gplot .grec{forced-color-adjust:none;background:CanvasText}}
@media print{.gtrack *,.gplot .gpt{print-color-adjust:exact}}
"""


# --- scales -------------------------------------------------------------------

class _Plot:
    """Dates across, a log scale up; positions in per cent of the plot."""

    def __init__(self, first: str, last: str, low: float, high: float):
        self.start = date.fromisoformat(first).toordinal() - EDGE_DAYS
        self.end = date.fromisoformat(last).toordinal() + EDGE_DAYS
        self.low, self.high = math.log(low), math.log(high)

    def x(self, day: str) -> float:
        return 100 * (date.fromisoformat(day).toordinal() - self.start) / (self.end - self.start)

    def y(self, value: float) -> float:
        return 100 * (self.high - math.log(value)) / (self.high - self.low)

    def years(self) -> list[tuple[float, str]]:
        """A tick at each January and July inside the plot; Julys are dropped on
        a phone (class gmid)."""
        out = []
        for year in range(date.fromordinal(self.start).year, date.fromordinal(self.end).year + 1):
            for month, text in ((1, f"Jan {year}"), (7, f"Jul {year}")):
                day = date(year, month, 1)
                if day.toordinal() > self.start + EDGE_DAYS / 2 and self.x(day.isoformat()) < LAST_TICK:
                    out.append((self.x(day.isoformat()), text))
        return out


def _grid(plot: _Plot, ticks: tuple, text: Callable[[float], str]) -> str:
    rows = "".join(f'<div class="gy" style="top:{plot.y(t):.2f}%"><span>{text(t)}</span></div>'
                   for t in ticks)
    return rows + "".join(
        f'<span class="gx{" gmid" if label.startswith("Jul") else ""}" style="left:{x:.2f}%">{label}</span>'
        for x, label in plot.years())


def _steps(points: list[tuple[float, float]], end: float, cls: str = "") -> str:
    """A step line through (x, y) points, carried flat to `end`."""
    out = ""
    for i, (x, y) in enumerate(points):
        nxt = points[i + 1][0] if i + 1 < len(points) else end
        out += f'<s class="gh{cls}" style="left:{x:.2f}%;width:{nxt - x:.2f}%;top:{y:.2f}%"></s>'
        if i + 1 < len(points):
            low, high = sorted((y, points[i + 1][1]))
            out += (f'<s class="gv{cls}" style="left:{nxt:.2f}%;top:{low:.2f}%;'
                    f'height:{high - low:.2f}%"></s>')
    return out


def _month(day: str) -> str:
    return f"{date.fromisoformat(day):%b %Y}"


def _money(cost: float) -> str:
    return f"${cost:.2f}"


def _table(summary: str, heads: list[str], rows: list[list[str]]) -> str:
    head = "".join(f'<th scope="col"{"" if i == 0 else " class=n"}>{h}</th>' for i, h in enumerate(heads))
    body = "".join("<tr>" + "".join(
        f'<th scope="row">{c}</th>' if i == 0 else f'<td class="n" data-label="{heads[i]}">{c}</td>'
        for i, c in enumerate(r))
        + "</tr>" for r in rows)
    return (f'<details class="gdetail"><summary>{summary}</summary><div class="tablewrap" tabindex="0">'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></details>')


# --- the three charts ---------------------------------------------------------

def _named(record: list[dict]) -> list[dict]:
    """The new bests that get a label: the first, each clear step down, the last."""
    named = record[:1]
    for p in record[1:]:
        if p["errors"] <= named[-1]["errors"] * LABEL_STEP or p is record[-1]:
            named.append(p)
    return named


def _pace(data: dict, name: Callable) -> str:
    pace = data["pace"]
    points, every, best = pace["points"], pace["every_model"], pace["record_setters"]
    word = pace["word_match"]
    plot = _Plot(points[0]["released"], points[-1]["released"], *ERROR_RANGE)
    record = [p for p in points if p["record"]]
    marks = ""
    for p in sorted(points, key=lambda p: p["record"]):
        tip = f'{p["label"]}, {name(p["provider"])}, {_month(p["released"])}: {p["errors"]:.1f} per 100'
        ink = f'--c:var(--{p["provider"]});' if p["record"] else ""
        marks += (f'<i class="gpt{" grec" if p["record"] else ""}" title="{escape(tip)}" '
                  f'style="{ink}left:{plot.x(p["released"]):.2f}%;top:{plot.y(p["errors"]):.2f}%"></i>')
    first, last = record[0], record[-1]
    labels = ""
    for p in _named(record):
        # Every other dot sits above the line, so the space below and left of a new
        # best is free. Nothing is above the first.
        ends = p is first or p is last
        place = (f'left:{plot.x(p["released"]):.2f}%;transform:translate(-.5rem,calc(-100% - .625rem))' if p is first else
                 f'right:{100 - plot.x(p["released"]):.2f}%;transform:translate(-.5rem,.375rem)')
        labels += (f'<span class="glab{"" if ends else " gmid"}" style="top:{plot.y(p["errors"]):.2f}%;{place}">'
                   f'<b>{p["errors"]:.1f}</b> {escape(p["label"])}</span>')
    line = _steps([(plot.x(p["released"]), plot.y(p["errors"])) for p in record], 100)
    rows = [[escape(p["label"]), _month(p["released"]), f'{p["errors"]:.1f}'] for p in record]
    return f"""<figure id="pace">
<h3>{PACE_TITLE}</h3>
<p class="gsub">Errors per 100 graded checks, by release date. Each line on the scale is half the one
above it. Large dots made fewer errors than every model before them.</p>
<div class="gplot" role="img" aria-label="Errors per 100 checks fell from {first["errors"]:.1f} ({escape(first["label"])},
{_month(first["released"])}) to {last["errors"]:.1f} ({escape(last["label"])}, {_month(last["released"])}); values in the table below">
{_grid(plot, ERROR_TICKS, str)}{line}{marks}{labels}</div>
<p class="gfoot">Halving time across all {every["models"]} dated models: {every["months"]} months, 95% interval
<span class="nw">[{every["lo"]}, {every["hi"]}]</span>. The older word-match grader, reading the same answers, gives <span class="nw">{word["months"]}
[{word["lo"]}, {word["hi"]}]</span>, so the speed depends on the grader. Across the {best["models"]} that set a new best: <span class="nw">{best["months"]} [{best["lo"]}, {best["hi"]}]</span>,
which is flattered because a running best only moves one way. The models are the ones this board ran, and the earliest are
all from one lab. The fit describes the past; it does not forecast.</p>
{_table("The models that set a new best", ["Model", "Released", "Errors per 100"], rows)}
</figure>"""


def _share(value: float) -> str:
    """A whole per cent, with one decimal under 1."""
    return f"{value:.0f}%" if value >= 1 else f"{value:.1f}%"


def _misses(data: dict) -> str:
    groups = data["groups"]
    then, since, top = 0, len(groups) - 2, len(groups) - 1      # the three periods drawn

    def at(value: float) -> str:
        return f"{100 * value / MISS_SCALE:.1f}%"

    items = ""
    for miss in data["misses"]:
        was, now, best = (miss["cells"][i]["value"] for i in (then, since, top))
        low, high = min(was, now, best), max(was, now, best)
        tip = "; ".join(f'{g["label"]}: {c["value"]}% [{c["lo"]}, {c["hi"]}]'
                        for g, c in zip(groups, miss["cells"]))
        items += (f'<li><h4>{escape(miss["label"])}<span>{miss["skill"].capitalize()}</span></h4>'
                  f'<div class="gtrack" title="{escape(tip)}" aria-hidden="true">'
                  f'<i class="grun" style="left:{at(low)};width:{at(high - low)}"></i>'
                  f'<i class="gwas" style="left:{at(was)}"></i><i class="gis" style="left:{at(now)}"></i>'
                  f'<i class="gtop" style="left:{at(best)}"></i></div>'
                  f'<b>{_share(was)}</b><b class="gnow">{_share(now)}</b><b>{_share(best)}</b></li>')
    heads = "".join(f"<span>{escape(groups[i]['label'])}</span>" for i in (then, since, top))
    marks = "".join(f'<span><i class="gtrack"><i class="{cls}"></i></i>{escape(words)}</span>' for cls, words in (
        ("gwas", f"Models released {groups[then]['label'].lower().replace('jun', 'Jun')}"),
        ("gis", f"Released {groups[since]['label']}"),
        ("gtop", "The five highest-scoring current models")))
    rows = [[escape(m["label"])] + [f'{c["value"]} [{c["lo"]}, {c["hi"]}]' for c in m["cells"]]
            for m in data["misses"]]
    counts = ", ".join(f'{g["label"]} ({g["models"]})' for g in groups)
    return f"""<figure id="misses">
<h3>{MISS_TITLE}</h3>
<p class="gsub">Share of the credit lost to each kind of mistake, out of the credit where that mistake was
possible, by when the models came out. The five highest-scoring current models are picked by
score, so they are a best case and not the next step in time.</p>
<p class="gkey" aria-hidden="true">{marks}</p>
<ul class="gmiss"><li class="ghead"><i></i><i></i>{heads}</li>{items}</ul>
<p class="gfoot">Models in each group: {escape(counts)}. A miss is a disagreement with the documented
answer. All eight rows share one scale, from 0 to {MISS_SCALE}%; the table has the periods between.</p>
{_table("Every figure with its 95% interval", ["Percent of possible credit lost"] + [escape(g["label"]) for g in groups], rows)}
</figure>"""


def _cost(data: dict) -> str:
    levels = data["levels"]
    steps = [s for level in levels for s in level["steps"]]
    plot = _Plot(min(s["released"] for s in steps), data["updated"], *COST_RANGE)
    drawn, rows = "", []
    for level in levels:
        first, last = level["steps"][0], level["steps"][-1]
        points = [(plot.x(s["released"]), plot.y(s["cost"])) for s in level["steps"]]
        drawn += _steps(points, 100, f' gl{level["score"]}')
        drawn += (f'<span class="glab" style="left:{points[0][0]:.2f}%;top:{points[0][1]:.2f}%;'
                  f'transform:translate(0,calc(-100% - .5rem))"><b>{_money(first["cost"])}</b><br>'
                  f'<i>{escape(first["label"])}</i></span>')
        drawn += (f'<span class="glab gend" style="top:{points[-1][1]:.2f}%"><b>{_money(last["cost"])}</b> '
                  f'for {level["score"]}+<br><i>{escape(last["label"])}</i></span>')
        rows += [[f'{level["score"]}+', escape(s["label"]), _month(s["released"]),
                  f'{s["score"]:.1f}', _money(s["cost"])] for s in level["steps"]]
    low = levels[0]
    return f"""<figure id="cost">
<h3>{COST_TITLE}</h3>
<p class="gsub">The cheapest full run by any model scoring at least {", ".join(str(v["score"]) for v in levels[:-1])} or
{levels[-1]["score"]}. At today's list prices, the first model to reach {low["score"]} ({escape(low["steps"][0]["label"])},
{_month(low["steps"][0]["released"])}) costs {_money(low["steps"][0]["cost"])}, and the cheapest now costs {_money(low["steps"][-1]["cost"])}.</p>
<div class="gplot" role="img" aria-label="Cheapest run at each score level over time; values in the table below">
{_grid(plot, COST_TICKS, lambda t: f"${t:g}")}{drawn}</div>
<p class="gfoot">A full run is {data["requests"]} requests: 100 cases twice, every follow-up turn included. Cost is the tokens each
model used at the list price on record for it now, with no batch discount, so it is not always the price on release day. Levels
use the score itself, not its interval.</p>
{_table("Each new cheapest model", ["Score", "Model", "Released", "Ship Sense Score", "Cost of a run"], rows)}
</figure>"""


# --- the README's copy of the first chart ---------------------------------------

SVG_W, SVG_H = 960, 560
SVG_PLOT = (58, 96, 936, 480)      # left, top, right, bottom
SVG_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def render_svg(data: dict, inks: dict, lab_ink: Callable[[str], str]) -> str:
    """docs/growth.svg: literal colours and system type, because GitHub shows it
    as an image. The figures are in growth.json."""
    pace = data["pace"]
    points, every, word = pace["points"], pace["every_model"], pace["word_match"]
    plot = _Plot(points[0]["released"], points[-1]["released"], *ERROR_RANGE)
    left, top, right, bottom = SVG_PLOT

    def at(p: dict) -> tuple[float, float]:
        return (left + plot.x(p["released"]) * (right - left) / 100,
                top + plot.y(p["errors"]) * (bottom - top) / 100)

    def text(x: float, y: float, words: str, size: int = 13, ink: str = "ink2", extra: str = "") -> str:
        return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{inks[ink]}" {extra}>{words}</text>'

    out = text(24, 38, PACE_TITLE, 22, "ink", 'font-weight="700"')
    out += text(24, 62, "Errors per 100 graded checks, by release date. Each line is half the one above it.", 14)
    for tick in ERROR_TICKS:
        y = top + plot.y(tick) * (bottom - top) / 100
        out += f'<path d="M{left} {y:.1f}H{right}" stroke="{inks["rule"]}"/>'
        out += text(left - 10, y + 4, str(tick), extra='text-anchor="end"')
    for x, label in plot.years():
        out += text(left + x * (right - left) / 100, bottom + 22, label, extra='text-anchor="middle"')
    record = [p for p in points if p["record"]]
    path = "M" + "H".join(f"{at(p)[0]:.1f} {at(p)[1]:.1f}" if i == 0 else f"{at(p)[0]:.1f}V{at(p)[1]:.1f}"
                          for i, p in enumerate(record)) + f"H{right}"
    for p in points:
        if not p["record"]:
            out += (f'<circle cx="{at(p)[0]:.1f}" cy="{at(p)[1]:.1f}" r="4" fill="{inks["quiet"]}"/>')
    out += f'<path d="{path}" fill="none" stroke="{inks["ink"]}" stroke-width="2"/>'
    for p in record:
        out += (f'<circle cx="{at(p)[0]:.1f}" cy="{at(p)[1]:.1f}" r="7" fill="{lab_ink(p["provider"])}" '
                f'stroke="{inks["panel"]}" stroke-width="2"/>')
    for p in _named(record):
        x, y = at(p)
        words = f'<tspan font-weight="600">{p["errors"]:.1f}</tspan>  {escape(p["label"])}'
        out += (text(x - 6, y - 15, words, 14, "ink") if p is record[0] else
                text(x - 9, y + 20, words, 14, "ink", 'text-anchor="end"'))
    out += text(24, SVG_H - 16, f'Ship Sense {data["version"]}, {every["models"]} models. Errors halve every {every["months"]} months [{every["lo"]}, {every["hi"]}] '
                f'under the score’s grader, {word["months"]} [{word["lo"]}, {word["hi"]}] under the older one.', 13)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SVG_W} {SVG_H}" width="{SVG_W}" height="{SVG_H}" '
            f'font-family="{SVG_FONT}"><rect width="{SVG_W}" height="{SVG_H}" '
            f'fill="{inks["panel"]}"/>{out}</svg>\n')


def render(data: dict | None, provider_name: Callable) -> str:
    """The charts, or nothing when there is no file for this version."""
    if not data:
        return ""
    return (f'<div class="grow" id="growth">\n{_pace(data, provider_name)}\n{_misses(data)}\n'
            f'{_cost(data)}\n</div>')
