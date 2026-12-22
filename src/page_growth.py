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
COST_RANGE = (0.1, 14.0)
BAR_TOP = 56.0                    # per cent of possible credit at the top of a bar panel
EDGE_DAYS = 24                    # room before the first and after the last date
LAST_TICK = 96.0                  # a date label past this would leave the plot

SCORES_HEAD = "Every model’s score and skills"       # the heading of the chart that follows
PACE_TITLE = "Newer models make fewer mistakes"
MISS_TITLE = "Which mistakes are going away"
COST_TITLE = "What a good score costs"

CSS = """
.grow{margin-bottom:8px}
.grow h3{font:600 1.5rem/1.2 var(--head);color:var(--ink);margin:0 0 6px;text-wrap:balance}
.grow figure{margin:0 0 24px}
.grow .gsub{color:var(--text);max-width:46em;margin:0 0 20px;text-wrap:pretty}
.grow .gfoot{font-size:.875rem;line-height:1.55;color:var(--muted);max-width:60em;margin:16px 0 0}
.gplot{position:relative;height:340px;margin:0 8px 28px 34px;border-bottom:1px solid var(--line)}
.gplot>*{position:absolute}
.gplot .gy{left:0;right:0;border-top:1px solid var(--rule)}
.gplot .gy span{position:absolute;right:100%;top:0;transform:translateY(-50%);padding-right:8px;
 font-size:12px;color:var(--muted);white-space:nowrap}
.gplot .gx{top:100%;padding-top:7px;font-size:12px;color:var(--muted);transform:translateX(-50%);white-space:nowrap}
.gplot .gpt{width:9px;height:9px;margin:-4.5px 0 0 -4.5px;border-radius:50%;background:var(--panel);
 border:1.5px solid var(--grey)}
.gplot .grec{width:12px;height:12px;margin:-6px 0 0 -6px;background:var(--ink);border:2px solid var(--panel)}
.gplot .gh{border-top:2px solid var(--ink);margin-top:-1px}
.gplot .gv{border-left:2px solid var(--ink);margin-left:-1px}
.gplot .glab{font-size:13px;line-height:1.3;color:var(--ink);white-space:nowrap;background:var(--panel);padding:0 3px}
.gplot .glab b{font-weight:700}
.gplot .glab i{font-style:normal;color:var(--muted)}
.gplot .gl80{border-color:var(--grey)}.gplot .gl90{border-color:var(--muted)}
.gmiss{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:28px 32px;margin:0;padding:0;list-style:none}
.gmiss li{display:flex;flex-direction:column}.gmiss li .gbars{margin-top:auto}
.gmiss h4{padding-bottom:10px;font:600 15px/1.35 var(--read);color:var(--ink);margin:0;text-wrap:balance}
.gmiss h4 span{display:block;font-weight:400;font-size:12.5px;color:var(--muted)}
.gbars{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:6px;height:118px;
 border-bottom:1px solid var(--line);margin-top:10px}
.gbars div{position:relative}
.gbars s{position:absolute;left:0;right:0;bottom:0;background:var(--grey);border-radius:3px 3px 0 0;text-decoration:none}
.gbars .gnow s{background:var(--ink)}
.gbars b{position:absolute;left:-4px;right:-4px;text-align:center;font-size:12.5px;font-weight:400;color:var(--ink);
 line-height:1;padding-bottom:5px}
.gbars .gnow b{font-weight:700}
.gwhen{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:6px;font-size:11.5px;line-height:1.3;
 color:var(--muted);text-align:center;margin-top:6px}
.grow table{width:100%}
.grow td.n,.grow th.n{text-align:right;white-space:nowrap}
@media(max-width:1180px){.gmiss{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:640px){.gmiss{grid-template-columns:minmax(0,1fr);gap:26px}.gmiss h4{min-height:0}
 .gplot{height:300px}.gplot .glab{font-size:12px}.gplot .gmid,#cost .glab i,#cost .glab br{display:none}.gbars{height:104px}}
@media(forced-colors:active){.gbars s,.gplot .grec{forced-color-adjust:none;background:CanvasText}}
@media print{.gbars s,.gplot .gpt{print-color-adjust:exact}}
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
        f'<th scope="row">{c}</th>' if i == 0 else f'<td class="n">{c}</td>' for i, c in enumerate(r))
        + "</tr>" for r in rows)
    return (f'<details class="gdetail"><summary>{summary}</summary><div class="tablewrap" tabindex="0">'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></details>')


# --- the three charts ---------------------------------------------------------

def _pace(data: dict, name: Callable) -> str:
    pace = data["pace"]
    points, every, best = pace["points"], pace["every_model"], pace["record_setters"]
    word = pace["word_match"]
    plot = _Plot(points[0]["released"], points[-1]["released"], *ERROR_RANGE)
    record = [p for p in points if p["record"]]
    marks = ""
    for p in sorted(points, key=lambda p: p["record"]):
        tip = f'{p["label"]}, {name(p["provider"])}, {_month(p["released"])}: {p["errors"]:.1f} per 100'
        marks += (f'<i class="gpt{" grec" if p["record"] else ""}" title="{escape(tip)}" '
                  f'style="left:{plot.x(p["released"]):.2f}%;top:{plot.y(p["errors"]):.2f}%"></i>')
    first, last = record[0], record[-1]
    labels = (f'<span class="glab" style="left:{plot.x(first["released"]):.2f}%;top:{plot.y(first["errors"]):.2f}%;'
              f'transform:translate(-6px,calc(-100% - 7px))"><b>{first["errors"]:.1f}</b> {escape(first["label"])}</span>'
              f'<span class="glab" style="right:{100 - plot.x(last["released"]):.2f}%;top:{plot.y(last["errors"]):.2f}%;'
              f'transform:translate(-12px,6px)"><b>{last["errors"]:.1f}</b> {escape(last["label"])}</span>')
    line = _steps([(plot.x(p["released"]), plot.y(p["errors"])) for p in record], 100)
    rows = [[escape(p["label"]), _month(p["released"]), f'{p["errors"]:.1f}'] for p in record]
    return f"""<figure class="sheet" id="pace">
<h3>{PACE_TITLE}</h3>
<p class="gsub">Errors per 100 graded checks, by release date. Each line on the scale is half the one
above it. Filled dots made fewer errors than every model before them.</p>
<div class="gplot" role="img" aria-label="Errors per 100 checks fell from {first["errors"]:.1f} ({escape(first["label"])},
{_month(first["released"])}) to {last["errors"]:.1f} ({escape(last["label"])}, {_month(last["released"])}); values in the table below">
{_grid(plot, ERROR_TICKS, str)}{line}{marks}{labels}</div>
<p class="gfoot">Halving time across all {every["models"]} dated models: {every["months"]} months, 95% interval
[{every["lo"]}, {every["hi"]}]. The older word-match grader, reading the same answers, gives {word["months"]}
[{word["lo"]}, {word["hi"]}], so the speed depends on the grader. Across the {best["models"]} that set a new best: {best["months"]} [{best["lo"]}, {best["hi"]}],
which is flattered because a running best only moves one way. The models are the ones this board ran, and the earliest are
all from one lab. The fit describes the past; it does not forecast.</p>
{_table("The models that set a new best", ["Model", "Released", "Errors per 100"], rows)}
</figure>"""


def _misses(data: dict) -> str:
    groups = data["groups"]
    panels = ""
    for miss in data["misses"]:
        bars = ""
        for group, cell in zip(groups, miss["cells"]):
            height = 100 * cell["value"] / BAR_TOP
            tip = f'{group["label"]}: {cell["value"]}% [{cell["lo"]}, {cell["hi"]}]'
            now = ' class="gnow"' if group is groups[-1] else ""
            bars += (f'<div{now} title="{escape(tip)}"><s style="height:{height:.1f}%"></s>'
                     f'<b style="bottom:{height:.1f}%">{cell["value"]:.0f}%</b></div>'
                     if cell["value"] >= 1 else
                     f'<div{now} title="{escape(tip)}"><s style="height:{height:.1f}%"></s>'
                     f'<b style="bottom:{height:.1f}%">{cell["value"]:.1f}%</b></div>')
        when = "".join(f"<span>{escape(g['label'])}</span>" for g in groups)
        panels += (f'<li><h4>{escape(miss["label"])}<span>{miss["skill"].capitalize()}</span></h4>'
                   f'<div class="gbars" aria-hidden="true">{bars}</div>'
                   f'<div class="gwhen" aria-hidden="true">{when}</div></li>')
    rows = [[escape(m["label"])] + [f'{c["value"]} [{c["lo"]}, {c["hi"]}]' for c in m["cells"]]
            for m in data["misses"]]
    counts = ", ".join(f'{g["label"]} ({g["models"]})' for g in groups)
    return f"""<figure class="sheet" id="misses">
<h3>{MISS_TITLE}</h3>
<p class="gsub">Share of the credit lost to each kind of mistake, out of the credit where that mistake was
possible, by when the models came out. The dark bar is the five highest-scoring
current models, picked by score, so it is a best case and not the next step in time.</p>
<ul class="gmiss">{panels}</ul>
<p class="gfoot">Models in each group: {escape(counts)}. A miss is a disagreement with the documented
answer. All eight panels share one scale.</p>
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
                  f'transform:translate(-3px,calc(-100% - 5px))"><b>{_money(first["cost"])}</b><br>'
                  f'<i>{escape(first["label"])}</i></span>')
        drawn += (f'<span class="glab" style="right:0;top:{points[-1][1]:.2f}%;text-align:right;'
                  f'transform:translate(0,5px)"><b>{level["score"]}+: {_money(last["cost"])}</b> '
                  f'<i>{escape(last["label"])}</i></span>')
        rows += [[f'{level["score"]} or more', escape(s["label"]), _month(s["released"]),
                  f'{s["score"]:.1f}', _money(s["cost"])] for s in level["steps"]]
    low = levels[0]
    return f"""<figure class="sheet" id="cost">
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

SVG_W, SVG_H = 960, 470
SVG_PLOT = (58, 92, 936, 400)      # left, top, right, bottom
SVG_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def render_svg(data: dict, inks: dict) -> str:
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
            out += (f'<circle cx="{at(p)[0]:.1f}" cy="{at(p)[1]:.1f}" r="4" fill="{inks["panel"]}" '
                    f'stroke="{inks["grey"]}" stroke-width="1.5"/>')
    out += f'<path d="{path}" fill="none" stroke="{inks["ink"]}" stroke-width="2"/>'
    for p in record:
        out += (f'<circle cx="{at(p)[0]:.1f}" cy="{at(p)[1]:.1f}" r="5.5" fill="{inks["ink"]}" '
                f'stroke="{inks["panel"]}" stroke-width="2"/>')
    first, last = record[0], record[-1]
    out += text(at(first)[0] - 5, at(first)[1] - 13, f'{first["errors"]:.1f}  {escape(first["label"])}', 14, "ink")
    out += text(at(last)[0] - 12, at(last)[1] + 20, f'{last["errors"]:.1f}  {escape(last["label"])}', 14, "ink",
                'text-anchor="end"')
    out += text(24, SVG_H - 16, f'Ship Sense {data["version"]}, {every["models"]} models. Errors halve every {every["months"]} months [{every["lo"]}, {every["hi"]}] '
                f'under the score’s grader, {word["months"]} [{word["lo"]}, {word["hi"]}] under the older one.', 13)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SVG_W} {SVG_H}" width="{SVG_W}" height="{SVG_H}" '
            f'font-family="{SVG_FONT}"><rect x=".5" y=".5" width="{SVG_W - 1}" height="{SVG_H - 1}" rx="8" '
            f'fill="{inks["panel"]}" stroke="{inks["line"]}"/>{out}</svg>\n')


def render(data: dict | None, provider_name: Callable) -> str:
    """The charts, or nothing when there is no file for this version."""
    if not data:
        return ""
    return (f'<div class="grow" id="growth">\n{_pace(data, provider_name)}\n{_misses(data)}\n'
            f'{_cost(data)}\n<h3>{SCORES_HEAD}</h3>\n</div>')
