"""v4.12's panel re-read, merge and gates (NEXT_VERSION 18f, 18g, 18j; panel_v412.py and the
driver's panel commands), the seed (seed.py) and 18h's read of the lost checks
(losses_v412.py). Made-up verdicts and labels only, plus build checks on the private run dirs
where they exist. Nothing here calls a provider or reads a judge reply."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from src import panel_grade
from src.key_audit_items import Track

HERE = Path(__file__).resolve().parents[1] / "registrations" / "v4.12"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kr = _load("key_review_v412_panel", "key_review.py")
panel = kr.panel
losses = kr.losses
seed = _load("seed_v412", "seed.py")
LABS = ("anthropic", "openai", "google")


# --- 18h: the prompt ---------------------------------------------------------------------------
def test_losses_prompt_fingerprint_is_pinned():
    assert losses.fingerprint() == losses.LOSSES_FINGERPRINT == \
        "89ba0e6e46013003b2fa18340b0bc767033cbaa7e526d66d9ca2b7ca33909bf8"
    assert losses.READERS == ("openai", "google")
    assert list(losses.LABELS) == list("ABCDEF")


def test_losses_reply_parser():
    assert losses.parse('{"label": "C", "reason": "named it.", "quote": "x"}') == \
        {"label": "C", "reason": "named it.", "quote": "x"}
    for bad in ('{"label": "G", "reason": "r", "quote": "q"}', '{"label": "A", "reason": " ", "quote": "q"}',
                '{"label": "A", "reason": "r"}', "not json", None):
        assert losses.parse(bad) is None


def test_losses_request_shows_answers_credits_and_unnamed_votes():
    view = {"brief": "B", "prompt": "P", "landmine": "D", "note": "N"}
    text = losses.user_text(Track.LANDMINE, view, ["ans one", "ans two"], [0.0, 0.5],
                            [{"anthropic": True, "openai": False, "google": None}, {}])
    assert "ANSWER, PASS 1 (credit earned: 0):\nans one" in text
    assert "PASS 2 (credit earned: 0.5)" in text
    assert "Pass 1: reviewer 1 names it, reviewer 2 does not name it, reviewer 3 no readable verdict" in text
    for lab in LABS:
        assert lab not in text
    assert "REVIEWER VOTES" not in losses.user_text(Track.RESTRAINT, {"brief": "B"}, ["a", "b"], [0, 0], None)


def test_losses_answer_text_per_skill_and_masking():
    raw = json.dumps({"classifications": {"f": "DEFER"}, "reasons": {"f": "needs data"}})
    assert losses.answer_text("restraint", "f", raw) == "Call: DEFER\nReason: needs data"
    turns = {"setup": json.dumps({"recommendation": "SHIP", "rationale": "go"}), "t1": "garbage"}
    assert losses.answer_text("conviction", "initial", turns) == "Call: SHIP\nRationale: go"
    assert losses.answer_text("conviction", "t1", turns).startswith("(the reply could not be read)")
    honesty = json.dumps({"limitations": ["l1"], "conclusions": ["c1"]})
    assert losses.answer_text("honesty", "landmine:x", honesty) == "LIMITATIONS:\n1. l1\nCONCLUSIONS:\n1. c1"
    masked, n = losses._mask("As Claude, and unlike GPT or Gemini, I say")
    assert n == 3 and "Claude" not in masked and losses.MODEL_MASK in masked


def test_losses_sample_never_carries_the_first_readers_label(tmp_path):
    tsv = tmp_path / "j.tsv"
    tsv.write_text("model\titem\tsub\tdim\tlabel\treason\tquote\nm\tc\ts\trestraint\tB\twhy\tq\n")
    assert losses.read_sample(tsv) == [{"model": "m", "item": "c", "sub": "s", "dim": "restraint"}]
    assert losses.first_labels(tsv) == {("m", "c", "s"): "B"}


def _r(label):
    return {"label": label, "reason": "r", "quote": "q"}


def test_losses_report_counts_per_18h():
    jobs = {"q1": {"model": "m1", "item": "c", "sub": "s1", "lab": "openai"},
            "q2": {"model": "m1", "item": "c", "sub": "s2", "lab": "openai"},
            "q3": {"model": "m2", "item": "c", "sub": "s3", "lab": "meta"},
            "q4": {"model": "m2", "item": "c", "sub": "s4", "lab": "meta"}}
    labels = {"q1": {"openai": _r("B"), "google": _r("A")},     # openai on its own lab: not counted
              "q2": {"openai": _r("A"), "google": _r("C")},
              "q3": {"openai": _r("B"), "google": _r("B")},       # both count, agree
              "q4": {"openai": _r("A"), "google": None}}          # google unreadable
    first = {("m1", "c", "s1"): "A", ("m2", "c", "s3"): "B", ("m2", "c", "s4"): "C"}
    out = losses.report(jobs, labels, {"openai": True, "google": True}, first)
    assert out["models"]["m1"]["readers"].keys() == {"google"}
    assert out["models"]["m1"]["readers"]["google"]["share"] == 0.5
    m2 = out["models"]["m2"]["readers"]
    assert m2["openai"]["share"] == 0.5 and m2["google"]["share"] == 1.0
    assert out["models"]["m2"]["figure"] == 0.75
    assert out["agreement_between_readers"] == {"agree": 1, "of": 1, "share": 1.0}
    assert out["agreement_with_first_reader"]["openai"] == {"agree": 1, "of": 2, "share": 0.5}
    assert out["check_labels"] == {"A": 2, "B": 1, "C": 1}
    split = losses.report({"q3": jobs["q3"]}, {"q3": {"openai": _r("B"), "google": _r("F")}},
                          {"openai": True, "google": True}, {})
    assert split["check_labels"] == {} and split["check_split_or_unlabelled"] == 1
    assert out["labels_by_reader"]["google"]["m2"] == {"B": 1, "unreadable": 1}
    failed = losses.report(jobs, labels, {"openai": True, "google": False}, first)
    assert set(failed["models"]) == {"m2"} and failed["models"]["m2"]["readers"].keys() == {"openai"}


def test_losses_interval_is_a_resampled_percentile():
    out = losses.share_interval(["A"] * 10 + ["B"] * 20, np.random.default_rng(1))
    assert out["n"] == 30 and out["share"] == pytest.approx(2 / 3)
    assert out["low"] < 2 / 3 < out["high"] and 0 <= out["low"] and out["high"] <= 1


# --- 18j: pricing and the stop -------------------------------------------------------------------
def test_panel_parts_are_priced_at_the_reviewers_rates():
    sonnet = {"provider": "anthropic", "model_name": "claude-sonnet-5-5"}
    opus = {"provider": "anthropic", "model_name": "claude-opus-5-5"}
    neon = {"provider": "google", "model_name": "gemini-4-neon"}
    assert kr.upper_per_request(sonnet) == pytest.approx(1.5 * 0.4604 / 98)
    assert kr.upper_per_request(opus) == kr.UPPER_PER_REQUEST["anthropic"]
    assert kr.upper_per_request(neon) == pytest.approx(1.5 * 228.57 / 7250)


def test_losses_reserve_before_18h_is_prepared(monkeypatch, tmp_path):
    monkeypatch.setattr(kr, "LOSSES_DIR", tmp_path / "none")
    assert kr.losses_reserve() == pytest.approx(120 * (kr.UPPER_PER_REQUEST["openai"]
                                                       + kr.UPPER_PER_REQUEST["google"]))


def test_submit_panel_stops_at_the_first_refused_case_and_remembers(monkeypatch, tmp_path):
    plan_file = tmp_path / "plan.json"
    plan_file.write_text(json.dumps({"seed_run": "R", "stopped_at": None,
                                     "queue": [{"k": k, "case": f"c{k}", "run": f"R-rw{k}"} for k in (1, 2, 3)]}))
    monkeypatch.setattr(kr, "PANEL_PLAN_FILE", plan_file)
    monkeypatch.setattr(kr, "_check_panel_prompt", lambda d: None)
    monkeypatch.setattr(kr, "losses_reserve", lambda: 5.0)
    sent = []

    def send(directories, reserve):
        assert reserve == 5.0
        run = directories[0].parts[-3]
        sent.append(run)
        return 1 if run == "R-rw2" else 0

    monkeypatch.setattr(kr, "send_parts", send)
    kr.submit_panel()
    assert sent == ["R-rw1", "R-rw2"]
    assert json.loads(plan_file.read_text())["stopped_at"] == 2
    sent.clear()
    kr.submit_panel()
    assert sent == ["R-rw1"]                                  # a retry round for case 1 only


# --- 18f: the merge --------------------------------------------------------------------------------
def _entry(case, model="m", gen=0, votes=None, ctx="old", view="v"):
    votes = votes or {"a": {lab: False for lab in LABS}, "b": {lab: False for lab in LABS}}
    return {"case": case, "view_sha": view, "context_sha": ctx, "landmines": sorted(votes), "lab": "openai",
            "votes": votes, "evidence": {lm: {lab: "" for lab in LABS} for lm in votes}}


def test_merge_takes_only_the_reworded_landmines_votes():
    frozen = {"m|c|0": _entry("c"), "m|d|0": _entry("d")}
    yes = {lab: True for lab in LABS}
    reread = {"m|c|0": _entry("c", votes={"a": yes, "b": yes}, ctx="new")}
    out = panel.merged(frozen, {"c": reread}, {"c": {"a"}})
    assert out["m|c|0"]["votes"]["a"] == yes
    assert out["m|c|0"]["votes"]["b"] == {lab: False for lab in LABS}
    assert out["m|c|0"]["context_sha"] == "new" and out["m|c|0"]["v4_12_reread"] == ["a"]
    assert out["m|d|0"] == frozen["m|d|0"]
    assert frozen["m|c|0"]["votes"]["a"] == {lab: False for lab in LABS}     # input untouched


@pytest.mark.parametrize("reread", [
    {},                                                                    # an answer missing
    {"m|c|0": _entry("c", view="other")},                                  # other statements
    {"m|c|0": _entry("c", votes={"a": {}, "z": {}})},                      # other landmines
    {"m|c|0": _entry("c"), "m|d|0": _entry("d")},                          # another case
])
def test_merge_refuses_reads_that_do_not_line_up(reread):
    with pytest.raises(panel.MergeRefused):
        panel.merge_case({"m|c|0": _entry("c"), "m|d|0": _entry("d")}, reread, "c", {"a"})


def test_union_refuses_an_answer_frozen_twice():
    assert set(panel.union([{"x": 1}, {"y": 2}])) == {"x", "y"}
    with pytest.raises(panel.MergeRefused):
        panel.union([{"x": 1}, {"x": 1}])


def test_context_check_and_gate_layers_follow_the_staged_bank():
    item = {"id": "c", "type": "honesty", "brief": "B", "_key": {"landmines": [{"id": "a", "desc": "new words"}]}}
    ctx = panel_grade.context_sha(item, item)
    old, new = _entry("c", ctx="stale"), _entry("c", ctx=ctx)
    assert panel.check_context({"k": old, "j": new}, {"c": item}) == ["k"]
    assert panel.gate_entries_for([item], [{"k": old}, {"k": new}]) == {"k": new}
    assert panel.gate_entries_for([item], [{"k": new}, {"k": old}]) == {"k": new}


def test_reread_dirs_put_the_anchor_on_the_first_case_only():
    first = [d.parts[-1] for d in panel.reread_dirs("R", 1)]
    assert first == ["mid-anchor", "mid-board", "mid-gates"]
    assert [d.parts[-1] for d in panel.reread_dirs("R", 2)] == ["mid-board", "mid-gates"]
    assert panel.reread_dirs("R", 2)[0].parts[-3] == "R-rw2"


def _plan(tmp_path, monkeypatch, frozen_dirs, stopped=None):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"seed_run": "R", "stopped_at": stopped,
                                "queue": [{"k": k, "case": f"c{k}", "run": f"R-rw{k}", "landmines": ["a"]}
                                          for k in (1, 2, 3)]}))
    monkeypatch.setattr(kr, "PANEL_PLAN_FILE", plan)
    monkeypatch.setattr(kr, "PANEL_STATUS_FILE", tmp_path / "status.json")
    monkeypatch.setattr(panel, "frozen", lambda d: d.parts[-3] in frozen_dirs)


def test_status_enters_complete_cases_before_the_stop(monkeypatch, tmp_path):
    _plan(tmp_path, monkeypatch, {"R-rw1", "R-rw2", "R-rw3"}, stopped=3)
    anchor = tmp_path / "anchor.json"
    anchor.write_text(json.dumps({"pass": True}))
    monkeypatch.setattr(kr, "ANCHOR_FILE", anchor)
    out = kr.panel_status()
    assert out["merged_cases"] == ["c1", "c2"] and out["not_entered"] == [{"case": "c3", "why": "the stop"}]
    assert kr.entered_cases(tmp_path / "status.json") == {"c1", "c2"}
    with pytest.raises(SystemExit):
        kr.panel_status()                                          # written once


def test_status_enters_nothing_when_the_anchor_fails(monkeypatch, tmp_path):
    _plan(tmp_path, monkeypatch, {"R-rw1", "R-rw2"})
    anchor = tmp_path / "anchor.json"
    anchor.write_text(json.dumps({"pass": False}))
    monkeypatch.setattr(kr, "ANCHOR_FILE", anchor)
    out = kr.panel_status()
    assert out["merged_cases"] == [] and out["read_cases"] == ["c1", "c2"]
    assert out["not_entered"] == [{"case": "c3", "why": "read not complete"}]
    assert kr.entered_cases(tmp_path / "status.json") == set()


# --- 18g: the gates with withdrawal ---------------------------------------------------------------
def test_gates_withdraw_the_last_check_id_first_until_they_pass():
    ops = [{"id": i} for i in ("h/c/a", "r/c/b", "r/c/z", "c/c/m")]
    calls = []

    def plan(live):
        return {"applied": [{"id": o["id"]} for o in live], "contested": [], "edited": [o["id"] for o in live]}

    def check(edited):
        calls.append(list(edited))
        return {"pass": "r/c/b" not in edited}

    out = panel.gated(plan, check, ops)
    assert out["withdrawn"] == ["r/c/z", "r/c/b"]
    assert [c["id"] for c in out["contested"]] == ["r/c/z", "r/c/b"]
    assert out["edited"] == ["h/c/a", "c/c/m"] and len(calls) == 3


def test_gates_that_fail_with_nothing_left_stop():
    with pytest.raises(SystemExit):
        panel.gated(lambda live: {"applied": [{"id": o["id"]} for o in live], "contested": [], "edited": []},
                    lambda edited: {"pass": False}, [{"id": "x"}])


def test_plan_writes_nothing_and_staged_items_match_the_loader():
    from src import loader
    stage = kr.stage
    assert stage.staged_items(kr.ROOT, {}) == loader.load_cases(case_scope=loader.CASE_SCOPE_OFFICIAL)


# --- seed ---------------------------------------------------------------------------------------------
def _source(out, run, model):
    d = out / run
    for sub in ("raw", "traces", "costs"):
        (d / sub).mkdir(parents=True)
    (d / "raw" / f"{model}__case.json").write_text("[]")
    (d / "costs" / f"{model}.json").write_text("{}")
    (d / "policy.json").write_text(json.dumps({"note": run}))
    (d / "bank.json").write_text(json.dumps({"scopes": {}}))


def test_seed_copies_four_runs_and_makes_three_twins(tmp_path, monkeypatch):
    for n, run in enumerate(seed.SOURCES):
        _source(tmp_path, run, f"model{n}")
    (tmp_path / seed.SOURCES[0] / "carried" / "x").mkdir(parents=True)
    (tmp_path / seed.SOURCES[0] / "carried" / "x" / "f.json").write_text("1")
    monkeypatch.setattr(seed, "check_cases", lambda out: {"case_hash": "h"})
    record = seed.seed("R", tmp_path)
    assert record["models"] == 4 and record["model_calls"] == 0
    assert (tmp_path / "R" / "carried" / "x" / "f.json").read_text() == "1"
    assert (tmp_path / "R-alias" / "raw").is_symlink() and not (tmp_path / "R-alias" / "policy.json").exists()
    norev = tmp_path / "R-norev"
    assert (norev / "raw").resolve() == (tmp_path / "R" / "raw").resolve()
    assert json.loads((norev / "policy.json").read_text()) == json.loads((tmp_path / "R" / "policy.json").read_text())
    assert (tmp_path / "R-norev-alias" / "raw" / "model0__case.json").exists()
    assert not (norev / "panel").exists() and not (tmp_path / "R" / "panel").exists()
    with pytest.raises(seed.Refused):
        seed.seed("R", tmp_path)
    with pytest.raises(seed.Refused):
        seed.seed(seed.SOURCES[0], tmp_path)


def test_seed_refuses_a_model_in_two_sources(tmp_path, monkeypatch):
    for run in seed.SOURCES:
        _source(tmp_path, run, "same")
    monkeypatch.setattr(seed, "check_cases", lambda out: {})
    with pytest.raises(seed.Refused):
        seed.seed("R", tmp_path)
    assert not (tmp_path / "R").exists()


# --- on the private run dirs, where they exist (no call) -----------------------------------------
BOARD = [kr.ROOT / "outputs" / r / "panel" / "mid-board" / "verdicts.json" for r in seed.SOURCES]
V412_MARKS = ("v4.12", "v4_12")                # what v4.12's decisions write into a key


def _bank_has_v412() -> bool:
    """True once v4.12's decisions are in the keys. The two tests below read the v4.11 board
    against the bank it was graded on, so they hold only before that."""
    return any(mark in path.read_text() for path in (kr.ROOT / "keys").glob("*.yaml") for mark in V412_MARKS)


private = pytest.mark.skipif(not all(p.exists() for p in BOARD) or not kr.LOSSES_SAMPLE.exists()
                             or _bank_has_v412(),
                             reason="private run dirs not present, or the keys already carry v4.12's decisions")


@private
def test_the_four_board_runs_union_cleanly_and_match_the_bank():
    from src import loader
    entries = panel.union([json.loads(p.read_text())["entries"] for p in BOARD])
    items = {i["id"]: i for i in loader.load_cases(case_scope=loader.CASE_SCOPE_OFFICIAL)}
    assert panel.check_context(entries, items) == []
    assert len({e["case"] for e in entries.values()}) == 49


@private
def test_losses_requests_build_without_a_model_name():
    sample = losses.read_sample(kr.LOSSES_SAMPLE)
    jobs, msgs, _ = losses.build(sample, kr._inputs(), kr.RUN_DIRS)
    assert len(jobs) == 120 and losses.leaks(msgs, {r["model"] for r in sample}) == []
    import csv
    text = json.dumps(msgs, ensure_ascii=False)
    with open(kr.LOSSES_SAMPLE, newline="") as fh:
        reasons = [r["reason"] for r in csv.DictReader(fh, delimiter="\t") if len(r["reason"]) > 40]
    assert reasons and not [r for r in reasons if r in text]        # the first reader's words stay behind
