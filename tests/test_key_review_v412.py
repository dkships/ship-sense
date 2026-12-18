"""v4.12's first read (NEXT_VERSION section 18; registrations/v4.12/key_review.py): the
wording draw and its file, the stake gaps, the v4.10 items replayed byte for byte and the
stop. Synthetic data, plus a replay of the private v4.10 review files where they exist.
Nothing here calls a provider."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from src import key_audit, panel_batch
from src import key_screen as ks
from src.key_audit_items import Item, Track

SPEC = importlib.util.spec_from_file_location(
    "key_review_v412", Path(__file__).resolve().parents[1] / "registrations" / "v4.12" / "key_review.py")
kr = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(kr)


# --- the wording draw and its file ------------------------------------------------------------
def _landmines(n=40):
    cases = {f"case_{i:02d}": {"_key": {"landmines": [{"id": "lm", "desc": f"problem {i}"}]}}
             for i in range(n)}
    return cases, [ks.Check("honesty", c, "lm") for c in reversed(sorted(cases))]


def test_draw_is_24_from_the_sorted_landmines_first_12_planted():
    cases, population = _landmines()
    drawn = kr.wording_draw(population + [ks.Check("restraint", "case_00", "f")], cases)
    pool = sorted(population)
    picks = np.random.default_rng(20261218).choice(len(pool), size=24, replace=False)
    assert [d["id"] for d in drawn] == [pool[int(i)].id for i in picks]
    assert [d["kind"] for d in drawn] == ["planted"] * 12 + ["plain"] * 12
    assert drawn[0]["original_desc"] == cases[pool[int(picks[0])].case]["_key"]["landmines"][0]["desc"]
    assert kr.wording_draw(population, cases) == drawn


def _entries(drawn):
    return [{**d, "altered_desc": d["original_desc"] + " (changed)", "added": "a cause"} for d in drawn]


def test_wording_file_must_match_the_draw():
    cases, population = _landmines()
    drawn = kr.wording_draw(population, cases)
    kr.check_wording(_entries(drawn), drawn)
    for broken in (
        _entries(drawn)[:-1],
        [{**e, "kind": "plain"} if n == 0 else e for n, e in enumerate(_entries(drawn))],
        [{**e, "altered_desc": e["original_desc"]} if n == 3 else e for n, e in enumerate(_entries(drawn))],
        [{**e, "added": " "} if n == 1 else e for n, e in enumerate(_entries(drawn))],
        [{**e, "extra": 1} for e in _entries(drawn)],
        list(reversed(_entries(drawn))),
    ):
        with pytest.raises(ValueError):
            kr.check_wording(broken, drawn)


def test_wording_file_is_fixed_once_used(tmp_path, monkeypatch):
    monkeypatch.setattr(kr, "ROOT", tmp_path)
    f, sha_file = tmp_path / "w.json", tmp_path / "out" / "sha.json"
    f.write_text("[1]")
    first = kr.wording_sha(f, sha_file)
    assert kr.wording_sha(f, sha_file) == first
    f.write_text("[2]")
    with pytest.raises(SystemExit):
        kr.wording_sha(f, sha_file)


# --- the stake table ----------------------------------------------------------------------------
def test_lab_gap_is_own_mean_minus_the_rest():
    c = "check"
    credits = {"a1": {c: 1.0}, "a2": {c: 0.5}, "o1": {c: 0.0}, "g1": {c: 0.5}, "x1": {c: 0.25}, "x2": {}}
    labs = {"a1": "anthropic", "a2": "anthropic", "o1": "openai", "g1": "google", "x1": "xai", "x2": "xai"}
    gaps = kr.lab_gaps(credits, labs, list(credits), c)
    assert gaps["anthropic"] == pytest.approx(0.75 - 0.25)
    assert gaps["openai"] == pytest.approx(0.0 - np.mean([1.0, 0.5, 0.5, 0.25]))
    assert gaps["google"] == pytest.approx(0.5 - np.mean([1.0, 0.5, 0.0, 0.25]))


def test_counted_summary_removes_a_lab_at_the_margin_either_way():
    stake = {"checks": {
        "x": {"gap": {"anthropic": 0.25, "openai": -0.25, "google": 0.0}},
        "y": {"gap": {"anthropic": 0.2499, "openai": 0.0, "google": -0.3}},
        "z": {"gap": {"anthropic": 0.0, "openai": 0.0, "google": 0.0}},
    }}
    out = kr.counted_summary(stake)
    assert out["counted"] == {"<2": 1, "2": 1, "3": 1}
    assert out["removed"]["anthropic"] == {"higher": 1, "lower": 0}
    assert out["removed"]["google"] == {"higher": 0, "lower": 1}


# --- v4.10's items, byte for byte --------------------------------------------------------------
def _v410_dir(tmp_path, view):
    d = tmp_path / "honesty-r1"
    d.mkdir()
    item = Item("c", "lm", Track.HONESTY, view)
    job = {"key": "c::lm", "case": "c", "item": "lm", "id": "honesty/c/lm", "dimension": "honesty",
           "arms": ["R"], "control": False, "accepted": "desc", "note": "sent", "note_reason": None,
           "record_sent": None, "view_sha": item.view_sha()}
    (d / key_audit.JOBS_FILE).write_text(json.dumps({"ka00001": job}))
    (d / key_audit.VIEWS_FILE).write_text(json.dumps({"ka00001": view}))
    (d / key_audit.REDACTION_FILE).write_text(json.dumps(
        {"ka00001": {"redacted": ["X"], "blocked": [], "answer_talk_removed": 2}}))
    return d


def test_v410_items_keep_the_view_and_take_the_landmine_track(tmp_path):
    view = {"brief": "B.", "prompt": "Q?", "landmine": "desc", "basis": "N."}
    d = _v410_dir(tmp_path, view)
    (b,) = kr.v410_items(d, Track.LANDMINE, {"honesty/c/lm"})
    assert b.item.track is Track.LANDMINE and b.item.view == view
    assert b.answer_talk_removed == 2 and b.spec.id == "honesty/c/lm"
    assert kr.v410_items(d, Track.LANDMINE, set()) == []


def test_v410_items_refuse_a_changed_view(tmp_path):
    d = _v410_dir(tmp_path, {"brief": "B.", "prompt": "Q?", "landmine": "desc"})
    (d / key_audit.VIEWS_FILE).write_text(json.dumps({"ka00001": {"brief": "B!", "landmine": "desc"}}))
    with pytest.raises(ValueError):
        kr.v410_items(d, Track.LANDMINE, {"honesty/c/lm"})


# --- the stop -------------------------------------------------------------------------------------
def test_stop_and_upper_estimates():
    assert kr.CEILING_USD == 75
    assert set(kr.UPPER_PER_REQUEST) == set(key_audit.JUDGES)
    assert kr.UPPER_PER_REQUEST["google"] == pytest.approx(1.5 * 3.18 / 99)
    assert kr.UPPER_PER_REQUEST["openai"] == pytest.approx(1.5 * 0.88 / 99)
    assert not kr.would_cross(70.0, 5.0) and kr.would_cross(70.0, 5.01)


def test_spend_counts_sent_parts_only(tmp_path):
    d = tmp_path / "run"
    for lab, n in (("anthropic", 10), ("google", 4)):
        part = d / "round-1" / lab / "part-001"
        part.mkdir(parents=True)
        (part / panel_batch.MANIFEST_FILE).write_text(json.dumps(
            {"provider": lab, "model_name": key_audit.JUDGES[lab], "qids": [f"q{i}" for i in range(n)]}))
    (d / "round-1" / "google" / "part-001" / panel_batch.JOB_FILES["google"]).write_text("{}")
    out = kr.spend_rows([d])
    assert out["by_lab"]["anthropic"]["requests"] == 0
    assert out["total_usd"] == pytest.approx(4 * kr.UPPER_PER_REQUEST["google"])


# --- the private v4.10 review, where it is on disk ---------------------------------------------
@pytest.mark.skipif(not kr.DECISIONS_V410.exists(), reason="private v4.10 review files not present")
def test_the_eight_and_the_controls_replay_v410s_text():
    eight = kr.eight_v410()
    assert len(eight) == 8
    assert sorted(d["disposition"] for d in eight) == ["ADD_LABEL"] * 4 + ["STOP"] * 4
    controls = 0
    for track, dimension in kr.TRACKS.items():
        wanted = {f"{d['dimension']}/{d['case']}/{d['check']}" for d in eight if d["dimension"] == dimension}
        built = kr.v410_items(kr.V410_FIRST[dimension], track, wanted)
        assert kr.check_v410_text(kr.V410_FIRST[dimension], built) == len(built)
        assert {b.spec.id for b in built if not b.spec.control} == wanted
        controls += sum(b.spec.control for b in built)
    assert controls == 20
