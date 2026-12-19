"""v4.12 section 18f and 18g: the reviewer panel's re-read of the queued cases, the selective
merge, and the gates with withdrawal. Pure functions; key_review.py's `panel` and `gates`
commands call them.

    decisions.json panel_queue (at most 6 cases, 18f's order)
        │  keys of the queued cases with their decisions applied in memory (never written)
        v
    outputs/<RUN>-rw<k>/panel/mid-board   every saved answer of the case, all 77 models, both passes
    outputs/<RUN>-rw<k>/panel/mid-gates   the content-free policies on the case
    outputs/<RUN>-rw1/panel/mid-anchor    the 4c sample, once, read against panel-val-v4.11 (16c)
        │  submit in queue order under the $75 stop (18h's upper estimate set aside first);
        │  a part that would cross is not sent and no later case is re-read
        v
    merge: outputs/<RUN>/panel/mid-board/verdicts.json = the four board runs' frozen entries,
           and for each case that entered only the reworded landmines' votes from its re-read
           (with the re-read's context); the same file for <RUN>-norev. panel-status.json says
           which cases entered: none if the anchor failed.

Nothing here sends a request; key_review.send_parts does, after the stop check.
"""
from __future__ import annotations

import copy
from pathlib import Path

from src import adversarial, headline_add, panel_batch, panel_grade, panel_validate
from src.panel_grade import Phase, Pool

POOL = Pool.MID
REREAD_SUFFIX = "-rw"
NOREV_SUFFIX = "-norev"
ANCHOR_REFERENCE = "panel-val-v4.11"     # 16c: every seat against the registered reading's retest-a
GATE_LAYERS = ("panel-val-v4.11", "panel-val-v4.11-checks")   # seat_read.gate_entries' layering
REREAD_PHASES = (Phase.BOARD, Phase.GATES)


class MergeRefused(SystemExit):
    """A re-read and the frozen verdicts do not line up: nothing is written."""


def reread_run(seed_run: str, k: int) -> str:
    return f"{seed_run}{REREAD_SUFFIX}{k}"


def reread_dirs(seed_run: str, k: int) -> list[Path]:
    """The phase folders of the k-th queued case, the anchor first on the first case."""
    run = reread_run(seed_run, k)
    phases = ((Phase.ANCHOR,) if k == 1 else ()) + REREAD_PHASES
    return [panel_grade.phase_dir(run, POOL, p) for p in phases]


def prepared(directory: Path) -> bool:
    return (directory / panel_batch.JOBS_FILE).exists()


def frozen(directory: Path) -> bool:
    return (directory / panel_grade.VERDICTS_FILE).exists()


# --- Jobs ----------------------------------------------------------------------------------------
def queued_ops(ops: list[dict], queue: list[dict]) -> list[dict]:
    """The staged ops of the queued cases (scope all), so the re-read sees each case's key as
    it will stand if the case enters."""
    cases = {q["case"] for q in queue}
    return [op for op in ops if op["case"] in cases]


def case_jobs(seed_run: str, items: dict, case: str) -> dict[Phase, list[dict]]:
    honesty = {cid: it for cid, it in items.items() if it["type"] == panel_batch.HONESTY}
    return {Phase.BOARD: panel_batch.board_jobs(seed_run, honesty, cases=[case]),
            Phase.GATES: panel_batch.gate_jobs([honesty[case]])}


def anchor_jobs() -> tuple[list[dict], dict]:
    """The 4c sample on today's bank, as `panel_validate prepare-anchor` writes it."""
    items = panel_batch.honesty_items()
    jobs, _ = panel_validate.retest_jobs(panel_validate.load_sample(), items)
    return jobs, items


# --- The merge -----------------------------------------------------------------------------------
def union(frozen_sets: list[dict]) -> dict:
    """The four board runs' frozen entries; an answer frozen twice is refused."""
    out = {}
    for entries in frozen_sets:
        clash = set(out) & set(entries)
        if clash:
            raise MergeRefused(f"{len(clash)} answer(s) frozen in two board runs")
        out.update(entries)
    return out


def merge_case(entries: dict, reread: dict, case: str, landmines: set[str]) -> dict:
    """`entries` with one case's reworded landmines taken from its re-read: the votes,
    the quotes and the context they were read in. Every other landmine keeps its frozen
    votes. The two reads must hold the same answers, statements and landmines."""
    old = {k: e for k, e in entries.items() if e["case"] == case}
    new = {k: e for k, e in reread.items() if e["case"] == case}
    if set(old) != set(new):
        raise MergeRefused(f"{case}: the re-read holds {len(new)} answers, the frozen file {len(old)}")
    stray = sorted({e["case"] for e in reread.values()} - {case})
    if stray:
        raise MergeRefused(f"the re-read of {case} holds answers of {len(stray)} other case(s)")
    out = dict(entries)
    for key, before in old.items():
        after = new[key]
        if after["view_sha"] != before["view_sha"]:
            raise MergeRefused(f"{case}: an answer's statements differ between the reads")
        if not landmines <= set(after["landmines"]) or set(after["landmines"]) != set(before["landmines"]):
            raise MergeRefused(f"{case}: the landmines differ between the reads")
        entry = copy.deepcopy(before)
        for lm in sorted(landmines):
            entry["votes"][lm] = copy.deepcopy(after["votes"][lm])
            entry["evidence"][lm] = copy.deepcopy(after["evidence"][lm])
        entry["context_sha"] = after["context_sha"]
        entry["v4_12_reread"] = sorted(landmines)
        out[key] = entry
    return out


def merged(entries: dict, rereads: dict[str, dict], reworded: dict[str, set[str]]) -> dict:
    """Every entered case merged in turn; `rereads` = {case: its frozen re-read entries}."""
    out = entries
    for case in sorted(rereads):
        out = merge_case(out, rereads[case], case, reworded[case])
    return out


def check_context(entries: dict, items: dict) -> list[str]:
    """Answer keys whose context no longer matches the bank (the regrade would stop on them)."""
    bad = []
    for key, e in entries.items():
        item = items.get(e["case"])
        if item is None:
            continue
        if e["context_sha"] != panel_grade.context_sha(item, item):
            bad.append(key)
    return sorted(bad)


# --- Anchor (16c) --------------------------------------------------------------------------------
def anchor_result(run_id: str) -> dict:
    return panel_validate.anchor(run_id, ANCHOR_REFERENCE, POOL)


# --- Gates (18g) ---------------------------------------------------------------------------------
def base_gate_entries() -> dict:
    """The gate verdicts on today's bank: the registered reading, the checks run's replacing
    the cases it read (registrations/v4.11/seat_read.py gate_entries)."""
    base, layer = (panel_validate._frozen(run, POOL, Phase.GATES) for run in GATE_LAYERS)
    cases = {e["case"] for e in layer.values()}
    out = {k: e for k, e in base.items() if e["case"] not in cases}
    if set(out) & set(layer):
        raise MergeRefused("a gate verdict key is in both layers")
    out.update(layer)
    return out


def gate_entries_for(items: list[dict], layers: list[dict]) -> dict:
    """For each case, the gate verdicts read in the context the staged bank gives it: a
    reworded case uses its merged re-read, a case whose rewording was withdrawn its old
    reading. Later layers win."""
    by_case = {i["id"]: panel_grade.context_sha(i, i) for i in items if i["type"] == panel_batch.HONESTY}
    out = {}
    for entries in layers:
        for key, e in entries.items():
            if by_case.get(e["case"]) == e["context_sha"]:
                out[key] = e
    return out


def gate_report(items: list[dict], entries: dict) -> dict:
    """Every gate under both graders: the panel (Honesty landmines through the gate verdicts)
    and the word-match grader (src.adversarial as `make gates` runs it)."""
    panel = headline_add.gates(items, entries)
    word = adversarial.run_gates(items)
    return {"panel": {"pass": panel["pass"], "failures": panel["failures"],
                      "headline": panel["headline"], "headline_gate": panel["headline_gate"]},
            "word_match": {"pass": not word["failures"], "failures": word["failures"],
                           "headline": word["headline"], "headline_gate": word["headline_gate"]},
            "pass": bool(panel["pass"]) and not word["failures"]}


def withdraw_order(applied: list[dict]) -> list[str]:
    """18g as settled (18k): the last check id first."""
    return sorted((a["id"] for a in applied), reverse=True)


def gated(plan, check, ops: list[dict]) -> dict:
    """Plan every op, check the gates, and withdraw applied ops one at a time, the last
    check id first, until they pass. `plan(ops) -> {applied, contested, edited}`,
    `check(edited) -> gate report`. Each withdrawn op is listed as contested."""
    withdrawn: list[str] = []
    while True:
        live = [op for op in ops if op["id"] not in withdrawn]
        result = plan(live)
        report = check(result["edited"])
        if report["pass"]:
            break
        order = [i for i in withdraw_order(result["applied"]) if i not in withdrawn]
        if not order:
            raise SystemExit("the gates fail with every change withdrawn: the bank itself fails")
        withdrawn.append(order[0])
    result["contested"] = result["contested"] + [
        {"id": i, "why": "18g: withdrawn so the gates pass (last check id first)"} for i in withdrawn]
    result["gates"] = report
    result["withdrawn"] = withdrawn
    return result
