"""The record strip: four dated entries from the public correction record and
release notes, newest first, each with the figure it replaced where one exists.

The entries are written by hand and held to their sources by
`tests/test_page_record.py`: every heading, figure and quotation must be found
in the document the entry links to.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from html import escape

REPO_URL = "https://github.com/dkships/ship-sense/blob/main/"
CORRECTIONS = "CORRECTIONS.md"
RELEASES = "RELEASES.md"
SOURCE_NAME = {CORRECTIONS: "Corrections", RELEASES: "Releases"}


@dataclass(frozen=True)
class Entry:
    """One dated entry. `was` is None where no published figure was replaced."""
    day: date
    version: str
    source: str              # the document linked
    section: str             # the `##` heading the link lands on
    heading: str             # the record's own words
    measure: str             # what the figure counts
    was: str | None
    now: str
    body: str
    quotes: tuple[str, ...]  # exact substrings of the source


ENTRIES = (
    Entry(
        day=date(2026, 12, 18),
        version="v4.12",
        source=RELEASES,
        section=("v4.12 \u2014 every key read again by three judges, and the top model's "
                 "launch claim no longer holds"),
        heading="The lead agent's own model loses its registered claim.",
        measure="Claude Fable 5.2 minus Claude Opus 5.5 under the reviewer panel, in points [95% interval]",
        was="+2.04 [+0.07, +4.00]",
        now="+1.38 [\u22120.28, +3.03]",
        body=("Decisive on v4.11, not separated on v4.12. The word-match grader did not separate "
              "the two on either version. \"So the claim now holds under neither grader.\""),
        quotes=(
            "Claude Fable 5.2's launch claim over Claude Opus 5.5 was decisive under the reviewer "
            "panel on v4.11 (+2.04 [+0.07, +4.00]",
            "is not separated on v4.12 (+1.38 [\u22120.28, +3.03]",
            "Under the word-match grader it was not separated on v4.11",
            "So the claim now holds under neither grader.",
        ),
    ),
    Entry(
        day=date(2026, 12, 18),
        version="v4.11",
        source=CORRECTIONS,
        section="Gemini 4 Argon moved three days late (December 18, 2026)",
        heading="The board kept a model Google no longer served among the current models.",
        measure="Current models that could rank first, as of December 18",
        was="5 of 25",
        now="4 of 24",
        body=("Google began to answer requests to Gemini 4 Argon's id with Gemini 4 Carbon on "
              "December 15, and the board listed Argon as current until December 18. \"The lead "
              "agent, Claude Fable 5.2, did not run a step it had recorded as due.\""),
        quotes=(
            "from December 15, 2026, when Google began to answer requests to its id with Gemini 4 Carbon",
            "From December 15 to December 18 the page, the card and the docs listed Argon as current",
            "5 of 25 current models could rank first, where the rule gives 4 of 24",
            "The lead agent, Claude Fable 5.2, did not run a step it had recorded as due.",
        ),
    ),
    Entry(
        day=date(2026, 12, 3),
        version="v4.11",
        source=RELEASES,
        section=("v4.11 \u2014 Gemini 4 Neon takes the Google reviewer seat, and the whole board "
                 "is read again"),
        heading="The registered read stopped it.",
        measure="Known positives Gemini 4 Neon named, against a bar of 80",
        was=None,
        now="79 of 90",
        body=("The bar had already been lowered from 81, and the stop was published that evening. "
              "A second registration, at a lower bar over six reads with the failed read counted, "
              "then passed. \"Both lowerings were made with Neon's results in hand.\""),
        quotes=(
            "at least 0.90 of 90 known positives (81 of 90)",
            "\u00a716 lowered the seat's bar to the 80 of 90",
            "named 79 of the 90 known positives",
            "**The registered read stopped it.**",
            "as they were published that evening",
            "at least 468 of 540 over six reads of the same requests, 78 of 90 on average, "
            "with the failed read counted",
            "Both lowerings were made with Neon's results in hand.",
        ),
    ),
    Entry(
        day=date(2026, 9, 22),
        version="v4.0",
        source=CORRECTIONS,
        section="v4.0 \u2014 the September 22 audit (September 22, 2026)",
        heading="Honesty could be passed without reading the case.",
        measure="Where pasting the brief's sentences as limitations scored on Honesty, v3.6",
        was=None,
        now="Above 21 of 33 models",
        body=("Six read-only audits found it, fifteen days after v3.6. \"v4.0 is the response\": "
              "words the brief contains no longer earn credit alone, and every current model "
              "answered again."),
        quotes=(
            "Fifteen days after v3.6, six read-only audits re-derived the whole board",
            "v4.0 is the response",
            "Pasting the brief's sentences as limitations, with no conclusions, scored 0.870, "
            "above 21 of 33 models",
            "an alias the brief contains cannot credit alone",
            "every current model answers again",
        ),
    ),
)


def heading_slug(heading: str) -> str:
    """GitHub's anchor for a heading: 'v4.0 — the audit' becomes 'v40--the-audit'."""
    kept = re.sub(r"[^\w\- ]", "", heading.lower())
    return kept.replace(" ", "-")


def _figure_html(entry: Entry) -> str:
    now = f"<strong>{escape(entry.now)}</strong>"
    if entry.was is None:
        return now
    return (f'<del><span class="rec-sr">was </span>{escape(entry.was)}</del> '
            f'<ins><span class="rec-sr">now </span>{now}</ins>')


def _entry_html(entry: Entry) -> str:
    link = f"{REPO_URL}{entry.source}#{heading_slug(entry.section)}"
    day = f"{entry.day:%B} {entry.day.day}, {entry.day.year}"
    return f"""<li class="rec-entry">
<p class="rec-when"><time datetime="{entry.day.isoformat()}">{day}</time>
<span>{entry.version}</span>
<a href="{link}">{SOURCE_NAME[entry.source]}</a></p>
<div class="rec-what"><h3>{escape(entry.heading, quote=False)}</h3>
<p class="rec-figure">{_figure_html(entry)}</p>
<p class="rec-measure">{escape(entry.measure, quote=False)}</p></div>
<p class="rec-body">{escape(entry.body, quote=False)}</p>
</li>"""


def render() -> str:
    """The whole `#record` section."""
    entries = "\n".join(_entry_html(entry) for entry in ENTRIES)
    return f"""<section id="record">
<h2>What changed, and what went wrong</h2>
<p class="rec-lead">Four entries from the public record, newest first. A struck figure is the one that was replaced.</p>
<ol class="rec-list">
{entries}
</ol>
<p class="rec-all">The whole record is in <a href="{REPO_URL}{CORRECTIONS}">{CORRECTIONS}</a> and <a href="{REPO_URL}{RELEASES}">{RELEASES}</a>.</p>
</section>"""


# Sizes follow the list's own width, so the strip does not depend on the page's
# padding. No yellow here: --zone marks the documented answer and rank #1 only.
CSS = """
#record :is(.rec-lead,.rec-list,.rec-all){font:400 1rem/1.6 var(--read);color:var(--ink)}
#record :is(h3,ol,li p){margin:0;padding:0}
#record .rec-lead{margin-top:0;margin-bottom:3rem;font:400 1.0625rem/1.65 var(--prose)}
#record a{color:inherit;text-underline-offset:3px}
#record a:focus-visible{outline:3px solid var(--ink);outline-offset:3px}
#record .rec-list{container-type:inline-size;list-style:none;border-top:1px solid var(--line)}
.rec-entry{display:grid;gap:12px;padding:2rem 0 2.25rem;border-bottom:1px solid var(--line)}
.rec-when{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 16px;font-size:.875rem;color:var(--ink2)}
.rec-when time{color:var(--ink);font-weight:700}
.rec-when a{padding:4px 0}
/* A thumb gets 44px; the negative margin keeps the text where it was. */
@media(pointer:coarse){.rec-when a{padding:11px 0;margin:-7px 0}}
#record h3{font:600 1.375rem/1.3 var(--head);color:var(--ink);text-wrap:balance}
#record .rec-figure{display:flex;flex-wrap:wrap;gap:2px 16px;margin-top:10px;font-size:1.0625rem}
.rec-figure :is(del,strong){white-space:nowrap}
.rec-figure del{color:var(--ink2);text-decoration:line-through;text-decoration-thickness:1.5px}
.rec-figure ins{text-decoration:none}
.rec-figure strong{font-weight:700;color:var(--ink)}
#record .rec-measure{margin-top:4px;font-size:.8125rem;color:var(--ink2);max-width:56ch}
.rec-body{font:400 1.0625rem/1.6 var(--prose)}
#record .rec-all{margin-top:2rem;margin-bottom:0}
.rec-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@container (min-width:920px){
.rec-entry{grid-template-columns:9rem minmax(0,1fr) minmax(0,1fr);gap:0 3rem}
.rec-when{display:block}
.rec-when :is(time,span,a){display:block;width:fit-content}
}
"""
