"""v4.11's one-seat re-read (NEXT_VERSION section 16; registrations/v4.11/seat_read.py):
saved request lines go out byte for byte, unreadable verdicts are re-sent once, and the
merge replaces the Google vote only. Synthetic answers and replies; nothing here calls
a provider."""
import importlib.util
import json
from pathlib import Path

import pytest

from src import batch, panel_batch, panel_grade
from src.panel_grade import Phase, Pool

from tests.test_panel_batch import ITEMS, REPLY_BOTH, _job, _reply_line

SPEC = importlib.util.spec_from_file_location(
    "seat_read_v411", Path(__file__).resolve().parents[1] / "registrations" / "v4.11" / "seat_read.py")
seat = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(seat)

OLD_VOTE = {"anthropic": True, "openai": False, "google": True}
KEYS = ["claude-haiku-4-5|pb_h|0", "grok-4.3|pb_h|0", "grok-4.3|pb_h|1"]


def _saved_phase(tmp_path, monkeypatch):
    """A phase as the board saved it: Argon's request files and three frozen votes."""
    for module in (panel_grade, batch, seat):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(seat, "OUT", tmp_path / "outputs")
    jobs = [_job(KEYS[0]), _job(KEYS[1], "xai"), _job(KEYS[2], "xai", lims=("Other.",))]
    phase = panel_batch.write_phase("saved", Pool.MID, Phase.BOARD, jobs, ITEMS)
    part = phase / "round-1" / "google" / "part-001"
    manifest = json.loads((part / "manifest.json").read_text())
    manifest.update(model_name=seat.OLD_MODEL, model_id=seat.OLD_MODEL)
    (part / "manifest.json").write_text(json.dumps(manifest))
    design = json.loads((phase / panel_batch.DESIGN_FILE).read_text())
    design["reviewers"]["google"] = {"name": seat.OLD_MODEL, "id": seat.OLD_MODEL}
    (phase / panel_batch.DESIGN_FILE).write_text(json.dumps(design))
    entries = {}
    for job in jobs:
        votes = {lm: dict(OLD_VOTE) for lm in job["landmines"]}
        entries[job["key"]] = panel_grade.make_entry(
            job, votes, {lm: {"google": "old quote"} for lm in job["landmines"]},
            {"anthropic": "claude-sonnet-5-5", "openai": "gpt-6.1-sol", "google": seat.OLD_MODEL},
            {"anthropic": 1, "openai": 1, "google": 1})
    panel_grade.write_verdicts(phase, design, entries)
    return phase


def _prepared(tmp_path, monkeypatch):
    phase = _saved_phase(tmp_path, monkeypatch)
    target = panel_grade.phase_dir("new", Pool.MID, Phase.BOARD)
    monkeypatch.setattr(seat, "targets",
                        lambda what, run_id=None: [(target, lambda: seat._phase_wanted("saved", Phase.BOARD))])
    seat.prepare("board", "new")
    return phase, target


def _answer(target, round_no, reply_for):
    """Fake a fetched round: `reply_for(answer key)` is the reply text, or None for no line."""
    plan = json.loads((target / seat.SEAT_DIR / seat.PLAN_FILE).read_text())
    for part_rel, plan_part in plan["rounds"][str(round_no)].items():
        part = seat.ROOT / part_rel
        lines = [json.dumps(_reply_line("google", qid, reply_for(key), seat.MODEL))
                 for qid, key, _ in plan_part["lines"] if reply_for(key) is not None]
        (part / panel_batch.RESULTS_FILE).write_text("\n".join(lines) + ("\n" if lines else ""))
        (part / "gemini-batch.json").write_text("{}")
        (part / panel_batch.FETCHED_FILE).write_text(json.dumps({"state": "JOB_STATE_SUCCEEDED"}))


def test_prepare_sends_the_saved_lines_byte_for_byte_to_neon(tmp_path, monkeypatch):
    phase, target = _prepared(tmp_path, monkeypatch)
    saved = (phase / "round-1" / "google" / "part-001" / "requests.jsonl").read_bytes()
    part = target / seat.SEAT_DIR / "round-1" / "part-001"
    assert (part / "requests.jsonl").read_bytes() == saved
    manifest = json.loads((part / "manifest.json").read_text())
    assert manifest["model_id"] == "gemini-4-neon" and manifest["provider"] == "google"
    source = json.loads((part / "source.json").read_text())
    assert source["whole_saved_file"] and source["model_was"] == "gemini-4-argon"
    assert not (target / panel_batch.JOBS_FILE).exists()   # the board's own commands never see it


def test_large_reads_split_by_saved_part_and_stay_byte_identical(tmp_path, monkeypatch):
    monkeypatch.setattr(seat, "MAX_PART", 2)
    phase, target = _prepared(tmp_path, monkeypatch)
    saved = (phase / "round-1" / "google" / "part-001" / "requests.jsonl").read_bytes()
    parts = sorted((target / seat.SEAT_DIR / "round-1").glob("part-*"))
    assert len(parts) == 2
    assert b"".join((p / "requests.jsonl").read_bytes() for p in parts) == saved


def test_retry_resends_only_unreadable_requests_and_freeze_replaces_only_google(tmp_path, monkeypatch):
    phase, target = _prepared(tmp_path, monkeypatch)
    first = {KEYS[0]: REPLY_BOTH, KEYS[1]: "not json", KEYS[2]: None}
    _answer(target, 1, first.get)
    assert seat.retry("board", "new") == 2
    assert seat.retry("board", "new") == 0                  # one retry round, never a second
    second = (target / seat.SEAT_DIR / "round-2" / "part-001" / "requests.jsonl").read_bytes()
    saved = (phase / "round-1" / "google" / "part-001" / "requests.jsonl").read_bytes()
    assert len(second.splitlines()) == 2
    assert all(line in saved.splitlines() for line in second.splitlines())
    reread = json.dumps({"P1": {"named": False, "evidence": ""}, "P2": {"named": False, "evidence": ""}})
    _answer(target, 2, {KEYS[1]: reread, KEYS[2]: "still not json"}.get)

    seat.freeze("board", "new")
    frozen = json.loads((target / panel_grade.VERDICTS_FILE).read_text())
    old = json.loads((phase / panel_grade.VERDICTS_FILE).read_text())["entries"]
    a, b, c = (frozen["entries"][k] for k in KEYS)
    assert a["votes"] == {"single": {**OLD_VOTE, "google": True}, "window": {**OLD_VOTE, "google": False}}
    assert a["rounds"]["google"] == 1 and a["resolved"]["google"] == "gemini-4-neon"
    assert a["evidence"]["single"]["google"] == "one seller"
    assert b["votes"]["single"]["google"] is False and b["rounds"]["google"] == 2
    assert c["votes"]["single"]["google"] is None and "google" not in c["rounds"]
    for key in KEYS:
        new, was = frozen["entries"][key], old[key]
        assert all(new[f] == was[f] for f in ("case", "lab", "view_sha", "context_sha", "landmines"))
        for lm in was["landmines"]:
            assert {lab: new["votes"][lm][lab] for lab in seat.OTHER_SEATS} == \
                   {lab: was["votes"][lm][lab] for lab in seat.OTHER_SEATS}
    design = frozen["design"]
    assert design["reviewers"]["google"] == {"name": "gemini-4-neon", "id": "gemini-4-neon"}
    assert design["reviewers"]["openai"]["id"] == "gpt-6.1-sol"
    assert design["seat_read"]["sources"][0]["entries"] == 3
    assert frozen["summary"]["unreadable_requests"] == 1
    assert frozen["summary"]["round_2_requests"] == 2
    seat.freeze("board", "new")                              # frozen once: a second call changes nothing
    assert json.loads((target / panel_grade.VERDICTS_FILE).read_text()) == frozen


def test_a_saved_request_that_does_not_match_its_frozen_entry_stops_the_run(tmp_path, monkeypatch):
    phase = _saved_phase(tmp_path, monkeypatch)
    wanted = seat._phase_wanted("saved", Phase.BOARD)
    seat._check_hashes(wanted)
    verdicts = phase / panel_grade.VERDICTS_FILE
    frozen = json.loads(verdicts.read_text())
    frozen["entries"][KEYS[0]]["view_sha"] = "0" * 64
    verdicts.write_text(json.dumps(frozen))
    with pytest.raises(SystemExit):
        seat._check_hashes(wanted)


def test_spend_counts_fetched_parts_at_cost_and_submitted_parts_at_their_upper_estimate(tmp_path, monkeypatch):
    _, target = _prepared(tmp_path, monkeypatch)
    assert seat.spend()["total_usd"] == 0.0
    part = target / seat.SEAT_DIR / "round-1" / "part-001"
    (part / "gemini-batch.json").write_text("{}")
    assert seat.spend()["pending_upper_usd"] == pytest.approx(3 * seat.UPPER_PER_REQUEST_USD)
    _answer(target, 1, lambda key: REPLY_BOTH)
    after = seat.spend()
    assert after["pending_upper_usd"] == 0.0 and after["measured_usd"] > 0.0


def test_the_fresh_reads_are_five_copies_of_the_known_phase(tmp_path, monkeypatch):
    """Section 17: five fresh reads of the validation run's known-phase requests, each in
    its own run, beside the registered read."""
    monkeypatch.setattr(seat, "OUT", tmp_path / "outputs")
    monkeypatch.setattr(panel_grade, "ROOT", tmp_path)
    found = seat.targets("reads")
    runs = [target.relative_to(tmp_path / "outputs").parts[0] for target, _ in found]
    assert runs == [f"panel-val-v4.11-read{n}" for n in range(2, 7)]
    assert all(target.name == "mid-known" for target, _ in found)
    assert len(seat.READ_RUNS) + 1 == seat.panel_validate.V411_READS
    assert seat.READS_REQUESTS == 5 * 201
