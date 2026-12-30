"""The engine's tests: its statistics, guard and bookkeeping alone, then the example domain end to end in a real
worker, the sandbox against code that tries to get out, and the manual and live workflows with a stand-in model
(no network, no real model; the sandboxed runs are skipped where user namespaces are not allowed)."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import signal
import time
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
EXAMPLE = HERE / "example" / "domain.py"
SEEDS = HERE / "example" / "seeds"

import engine  # noqa: E402
import guard  # noqa: E402
import models  # noqa: E402
import stats  # noqa: E402

QUIET = lambda *a, **k: None  # noqa: E731


def _unshare_ok():
    try:
        return subprocess.run(["unshare", "--user", "--map-root-user", "--net", "--mount", "--pid", "--fork",
                               "--mount-proc", "true"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


SANDBOXED = pytest.mark.skipif(not _unshare_ok(), reason="user namespaces are not allowed here")


def _domain(tmp_path, code="", **over):
    """A copy of the example domain with its OUT in tmp_path, settings replaced and any code added."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    text = EXAMPLE.read_text(encoding="utf-8")
    text = text.replace('HERE = Path(__file__).resolve().parent', f'HERE = Path({str(EXAMPLE.parent)!r})')
    text = text.replace('OUT = Path(os.environ.get("RESEARCH_EXAMPLE_OUT", HERE.parents[1] / ".cache" / "research-example"))',
                        f'OUT = Path({str(tmp_path / "out")!r})')
    over.setdefault("SANDBOX", "none")
    text += "\n" + code + "\n" + "".join(f"\n{k} = {v!r}\n" for k, v in over.items())
    p = tmp_path / "domain.py"
    p.write_text(text, encoding="utf-8")
    return p


def _engine(tmp_path, code="", **over):
    return engine.Engine(_domain(tmp_path, code, **over), say=QUIET)


def _hyp(tmp_path, seed, name=None):
    folder = tmp_path / (name or seed)
    shutil.copytree(SEEDS / seed, folder)
    return folder


# --- statistics -------------------------------------------------------------------

def test_poisson_bounds_hold_for_large_counts():
    """Summed in logs: exp(-mean) alone is 0 past a mean of about 745, which held both bounds there. The exact
    values (from the chi-square quantiles) for 1000 and 5000; near the normal approximation beyond."""
    assert stats.poisson_upper(1000) == pytest.approx(1053.60, abs=0.02)
    assert stats.poisson_lower(1000) == pytest.approx(948.56, abs=0.02)
    assert stats.poisson_upper(5000) == pytest.approx(5117.89, abs=0.02)
    assert stats.poisson_lower(5000) == pytest.approx(4884.26, abs=0.02)
    last = 0.0
    for k in (600, 740, 750, 800, 2000, 20000):
        up, lo = stats.poisson_upper(k), stats.poisson_lower(k)
        z = 1.645 * k ** 0.5
        assert lo < k < up and abs(up - k - z) < 3 and abs(k - lo - z) < 3 and up > last
        last = up
    assert stats.rate(2000, 30)["upper95"] > 2000 / 30


def test_poisson_bounds_and_runs_needed():
    assert stats.poisson_upper(0) == pytest.approx(2.9957, abs=1e-3)
    assert stats.poisson_upper(1) == pytest.approx(4.7439, abs=1e-3)
    assert stats.poisson_lower(1) == pytest.approx(0.0513, abs=1e-3)
    assert stats.poisson_lower(5) == pytest.approx(1.9701, abs=1e-3)
    assert stats.runs_needed(0.1) == 30         # zero in ten runs bounds the rate at 0.30, not 0.1


def test_threshold_allows_the_rate_and_no_more():
    scores = [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
    t = stats.threshold(scores, 0.1)
    assert t == 8 and stats.over(scores, t) == 1
    assert stats.threshold([None, None], 0.1) == -math.inf


def test_false_rate_verdicts():
    """R01: shown, insufficient and failed are told apart; R10: false candidates in all are counted too."""
    assert stats.false_rate([0.0] * 30, [5.0, 1.0], 1.0, 0.1)["verdict"] == "shown"
    assert stats.false_rate([0.0] * 10, [], 1.0, 0.1)["verdict"] == "insufficient"
    assert stats.false_rate([5.0] * 10 + [0.0] * 10, [], 1.0, 0.1)["verdict"] == "failed"
    fr = stats.false_rate([5.0, 0.0], [], 1.0, 0.1, held_out_counts=[100, 0])
    assert fr["runs_over"]["count"] == 1 and fr["false_candidates"]["count"] == 100


def test_interval():
    mean, ci = stats.interval([1.0, 2.0, 3.0])
    assert mean == 2.0 and ci[0] <= 2.0 <= ci[1]
    assert stats.interval([1.0]) == (1.0, None)


# --- the guard ------------------------------------------------------------------------

def test_guard():
    assert guard.guard("import numpy as np\n\ndef detect(view):\n    return []\n", "detect") == []
    assert "import os" in guard.guard("import os\ndef detect(v): pass", "detect")
    assert "uses open" in guard.guard("def detect(v): open('x')", "detect")
    assert "defines no plant" in guard.guard("def detect(v): pass", "plant")
    assert any("reaches" in p for p in guard.guard("def detect(v): return v.__class__", "detect"))
    assert any("file access" in p for p in guard.guard("import numpy as np\ndef detect(v): np.load('x')", "detect"))
    assert "reaches ctypes" in guard.guard("import numpy as np\ndef detect(v): np.ctypeslib.ctypes", "detect")
    assert guard.guard("import mymod\ndef detect(v): pass", "detect", {"mymod"}) == []


def test_every_path_is_guarded(tmp_path):
    """R07: code put in a folder by hand is refused before it runs, as an answer's is."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    folder = _hyp(tmp_path, "single")
    (folder / "detector.py").write_text("import os\n\ndef detect(view):\n    return []\n", encoding="utf-8")
    r = e.test(folder)
    assert r["outcome"] == "failed" and r["failed_stage"] == "guard" and "import os" in r["error"]


# --- bookkeeping ----------------------------------------------------------------------

def test_an_answer_that_only_pretends_to_work_is_named_as_that():
    """Opus, told nothing of its tools being off, wrote tool calls as text and a json block of their status."""
    kinds = {"reasoning": {}, "strategy": {"entries": "entries"}}
    said = engine.extract('```bash\npython3 t.py\n```\n```json\n{"status": "testing"}\n```\n', kinds)
    assert isinstance(said, str) and "states a record" in said
    got = engine.extract('```json\n{"status": "draft"}\n```\n```json\n{"record": "strategy", "idea": "x"}\n```\n'
                         "```python entries\npass\n```\n", kinds)
    assert got[0]["record"] == "strategy" and "pass" in got[1]["entries"]


def test_lessons_are_asked_from_every_stages_verdict():
    blocks = {f"b{i}": {"runs": [{"trades": list(range(50)), "n": i}] * 8} for i in range(16)}
    stages = {"blocks": blocks, "up": {"mean_excess": 0.0417, "p": 0.092, "passed": False, "returns": [0.1] * 4}}
    row = {"id": "x0001_new", "outcome": "no class passes", "stages": stages}
    text = engine.Engine.lessons_request(row)
    shown = json.loads(re.search(r"```json\n(.*?)\n```", text, flags=re.S).group(1))
    assert shown["outcome"] == "no class passes" and shown["stages"]["up"]["p"] == 0.092
    assert len(json.dumps(shown)) <= 12000 and set(shown["stages"]["blocks"]) == set(blocks)
    small = {"a": [1, {"b": 2}]}
    assert json.loads(engine.fitted(small, 12000)) == small


def test_extract_and_lessons():
    answer = ('```json\n{"record": "recovery", "name": "n"}\n```\n```python signal\ndef plant(v, r, s): return []\n```\n'
              '```python detector\ndef detect(v): return []\n```\n')
    idea, files = engine.extract(answer)
    assert idea["record"] == "recovery" and set(files) == {"signal", "detector"}
    assert "needs a ```python detector" in engine.extract(answer.split("```python detector")[0])
    assert "unknown record" in engine.extract('```json\n{"record": "poem"}\n```')
    row = {"outcome": "no gap", "measures": {"gap": []}}
    assert engine.check_lessons(row, '```json\n{"outcome": "no gap", "gap": [], "lessons": "x"}\n```')[1]
    assert not engine.check_lessons(row, '```json\n{"outcome": "gap", "gap": [], "lessons": "x"}\n```')[1]
    assert engine.parse_critic('```json\n{"plausibility": 4, "prior_art": "close"}\n```')["plausibility"] == 4
    assert engine.parse_critic('```json\n{"plausibility": 9}\n```') == {}


def test_lessons_are_shown_as_interpretation():
    """R06: a lesson whose numbers match is offered as its proposer's interpretation, never as a finding."""
    rows = [{"id": "h1", "notes": {"lessons": "it works because of X", "numbers_match": True}},
            {"id": "h2", "notes": {"lessons": "wrong numbers", "numbers_match": False}}]
    text = engine.lessons_text(rows)
    assert "h1 (interpretation)" in text and "h2" not in text


def test_domain_checks(tmp_path, monkeypatch):
    with pytest.raises(engine.Failed, match="REQUIRED or REPLICATE"):
        engine.Domain(_domain(tmp_path, REQUIRED=("busy",)))
    with pytest.raises(engine.Failed, match="SEARCH"):
        engine.Domain(_domain(tmp_path, SEARCH="everything"))
    with pytest.raises(engine.Failed, match="FALSE_RATE_GATE"):
        engine.Domain(_domain(tmp_path, FALSE_RATE_GATE="maybe"))
    monkeypatch.setattr(engine.os, "geteuid", lambda: 0)
    with pytest.raises(engine.Failed, match="as root"):
        engine.Domain(_domain(tmp_path))
    monkeypatch.undo()
    monkeypatch.delenv("RESEARCH_UNSANDBOXED")
    with pytest.raises(engine.Failed, match="unsandboxed"):
        engine.Domain(_domain(tmp_path))
    monkeypatch.setenv("RESEARCH_UNSANDBOXED", "1")
    d = engine.Domain(_domain(tmp_path))
    assert d.required == ("quiet",) and d.replicate == ("quiet",) and d.RATE == 0.1


def test_held_out_blocks_are_refused(tmp_path):
    p = _domain(tmp_path)
    p.write_text(p.read_text(encoding="utf-8").replace("if k not in HELD_OUT.get(cls, ())", "if True"),
                 encoding="utf-8")
    with pytest.raises(engine.Failed, match="held-out"):
        engine.Domain(p).blocks_of("quiet")


def test_a_project_kind_cannot_reach_a_held_out_block(tmp_path):
    """A project's own kind passes its own blocks to call_blocks, past blocks_of: the worker refuses a held-out
    one before anything is opened."""
    e = _engine(tmp_path)
    kept = str(Path(e.d.blocks_of("quiet")[0]).parent / "07")
    with pytest.raises(engine.Failed, match="held out"):
        e.call_blocks("recovery", {"detector": "def detect(view):\n    return []\n"}, [kept], "detector")


def test_requests_are_balanced(tmp_path):
    """R03: in each cell every proposer is asked with and without the register, for the same kind, viewpoint and
    assumption; neither the model nor the kind goes with the memory."""
    e = _engine(tmp_path)
    plans = [e.plan_request(n, rows=[]) for n in range(1, 17)]
    for cell in range(4):
        group = [p for p in plans if p["cell"] == cell]
        assert len(group) == 4
        assert {(p["proposer"], p["sees"]) for p in group} == {(m, s) for m in e.d.PROPOSERS for s in (True, False)}
        assert len({(p["kind"], p["viewpoint"], p["assumption"]) for p in group}) == 1
    assert {p["memory"] for p in plans if not p["sees"]} == {"none"}


def test_parents_are_not_counted_as_no_memory(tmp_path):
    """R03: a request without the register that shows a parent hypothesis is "parents", not "none"."""
    e = _engine(tmp_path)
    folder = _hyp(tmp_path, "drift", "h1")
    rows = [{"id": "h1", "folder": str(folder), "record": "recovery", "outcome": "gap", "measures": {"gap": [5.0]},
             "idea": {"name": "n"}}]
    mutate = [e.plan_request(n, rows) for n in range(5, 9)]        # cell 1: the "mutate" kind
    assert {p["kind"] for p in mutate} == {"mutate"}
    assert {p["memory"] for p in mutate} == {"full", "parents"}
    missed = {"id": "h2", "folder": str(_hyp(tmp_path, "drift", "h2")), "record": "recovery", "measures": {"gap": [5.0]},
              "outcome": engine.MISSED_REFERENCE + " in quiet", "idea": {"name": "m"}}
    for n in range(5, 9):                       # one stopped by its project's reference is not a parent...
        assert e.plan_request(n, [missed] + rows)["parents"] == ["h1"]
    later = 4 * (1 + len(engine.KINDS)) + 1                     # the next mutate cell: a cell's plan is frozen
    assert e.plan_request(later, [missed])["parents"] == ["h2"]  # ...unless nothing else has a gap
    old = dict(rows[0], id="h0", notes={"superseded_by": "h1"})        # re-judged as h1: shows once, as h1
    again = 4 * (1 + 2 * len(engine.KINDS)) + 1
    plan = e.plan_request(again, [old] + rows)
    assert plan["parents"] == ["h1"] and "h0" not in plan.get("request", json.dumps(plan))


def test_publishing_policy_and_words_only(tmp_path, monkeypatch):
    """R09: nothing published unless the project publishes; never blocks or paths; negative outcomes too; the
    interpretation marked as such, with where it came from; a project that does not receive is shown nothing."""
    monkeypatch.setattr(engine, "FINDINGS", tmp_path / "findings.jsonl")
    block = _engine(tmp_path).d.blocks_of("quiet")[0]
    row = {"id": "h1", "record": "recovery", "outcome": "no gap", "idea": {"name": "n", "idea": f"seen in {block}"},
           "measures": {"gap": []}, "notes": {"lessons": "quiet/03 looked odd, see /home/x/data/file.npy",
                                              "numbers_match": True}, "analysed": {"common": "abc"}, "shas": {}}
    _engine(tmp_path).publish(row)
    assert not (tmp_path / "findings.jsonl").exists()
    e = _engine(tmp_path, PUBLISH=True)
    e.publish(row)
    e.publish(dict(row, id="h2", outcome="failed"))
    lines = (tmp_path / "findings.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    got = json.loads(lines[0])
    text = json.dumps(got)
    assert "quiet/03" not in text and "/home/x" not in text and block not in text
    assert got["outcome"] == "no gap" and got["source"]["register_id"] == "h1" and "not shown" in got["evidence"]
    assert e.others_text() == "(none yet)"                       # its own are not offered back to it
    other = _engine(tmp_path, PUBLISH=True, NAME="other")
    assert "example h1" in other.others_text() and "interpretation (provisional)" in other.others_text()
    assert "does not take" in _engine(tmp_path, NAME="third", RECEIVE=False).others_text()


def test_budget_reservations_hold_under_concurrency(tmp_path, monkeypatch):
    """R05: three projects reserving at once at $98 of $100 with $1.50 each: one goes, two are refused; an
    unsettled reservation counts at its full amount, a settled one at its cost."""
    monkeypatch.setattr(models, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(models, "LOCK", tmp_path / "lock.d")
    models._log({"utc": models._now(), "generator": "api", "settles": "old", "cost_usd": 98.0})
    got = []

    def one(name):
        try:
            got.append(models.reserve(name, 1.5, cap=100.0))
        except models.Refused:
            got.append(None)
    threads = [threading.Thread(target=one, args=(p,)) for p in ("a", "b", "c")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    ok = [g for g in got if g]
    assert len(ok) == 1 and models.spent_this_month() == pytest.approx(99.5)
    models.settle(ok[0], "a", 0.25)
    assert models.spent_this_month() == pytest.approx(98.25)


def test_one_run_a_project_at_a_time(tmp_path):
    e = _engine(tmp_path)
    with models.locked(e.d.out / "run.lock.d"):
        with pytest.raises(models.Refused):
            e.run(1)


# --- the example end to end ---------------------------------------------------------------

@pytest.fixture(scope="module", params=["none", "unshare"])
def seeded(request, tmp_path_factory):
    if request.param == "unshare" and not _unshare_ok():
        pytest.skip("user namespaces are not allowed here")
    tmp = tmp_path_factory.mktemp(f"example-{request.param}")
    e = engine.Engine(_domain(tmp, SANDBOX=request.param), say=QUIET)
    e.seed()
    return e, {r["id"]: r for r in e.register()}


def test_example_controls_show_no_gap(seeded):
    _, rows = seeded
    assert rows["seed_nothing"]["outcome"] == "no gap"
    assert rows["seed_single"]["outcome"] == "no gap"             # what the method already finds


def test_example_mover_found_and_confirmed(seeded):
    e, rows = seeded
    r = rows["seed_drift"]
    assert r["measures"]["gap"] and r["measures"]["independent_gap"]["quiet"], r["outcome"]
    assert r["outcome"].startswith("gap, ")
    fr = r["stages"]["quiet"]["false_rate"]
    assert fr["runs_over"]["runs"] == 12 and fr["verdict"] in ("insufficient", "shown") and "false_candidates" in fr
    ledger = e.LEDGER.read_text(encoding="utf-8")
    assert "quiet/07" not in ledger                                   # the held-out block never used
    first = json.loads(ledger.splitlines()[0])
    assert first["ran"][0]["code"]["worker"] and first["analysed"]["common"] is not None


def test_stored_blocks_are_reused_with_their_own_provenance(seeded):
    """R02: a rerun with nothing changed reuses every block, and the ledger keeps when and with what they ran."""
    e, rows = seeded
    calls = []
    real = e.worker
    e.worker = lambda *a: calls.append(a) or real(*a)              # nothing is run: no worker is started
    try:
        again = e.test(Path(rows["seed_single"]["folder"]), search=False)
    finally:
        e.worker = real
    assert not calls
    assert again["stages"]["quiet"]["by_strength"] == rows["seed_single"]["stages"]["quiet"]["by_strength"]
    last = json.loads(e.LEDGER.read_text(encoding="utf-8").splitlines()[-1])
    assert last["ran"][0]["utc"] <= last["analysed"]["utc"]


def test_changes_rerun_what_they_touch_and_a_stage_resumes(tmp_path):
    """R02, R12: a block's result lost (an interrupted stage), a block's contents changed (even with its time kept;
    a touch alone changes nothing), or a DEPENDS file changed: only what that touches runs again."""
    dep = tmp_path / "method.py"
    tmp_path.mkdir(parents=True, exist_ok=True)
    dep.write_text("CUT = 1\n", encoding="utf-8")
    e = _engine(tmp_path, TEST_BLOCKS=3, DEPENDS=(str(dep),))
    folder = _hyp(tmp_path, "single")
    e.test(folder)
    calls = []
    real = e.block_tests
    e.block_tests = lambda s, h, b, *a: calls.append(b) or real(s, h, b, *a)
    blocks = e.d.blocks_of("quiet")[:3]
    stored = sorted((folder / "stages" / "quiet").glob("*.json"))
    stored[0].unlink()                                                # interrupted before this block was kept
    e.test(folder)
    assert len(calls) == 1
    calls.clear()
    f = Path(blocks[1]) / "readings.npy"
    os.utime(f, ns=(f.stat().st_atime_ns, f.stat().st_mtime_ns + 10**9))     # touched, the same contents
    e.test(folder)
    assert calls == []
    when = f.stat().st_mtime_ns
    data = bytearray(f.read_bytes())
    data[-1] ^= 1
    f.write_bytes(bytes(data))                                        # one bit of the data changed, its time kept
    os.utime(f, ns=(when, when))
    e.test(folder)
    assert calls == [blocks[1]]
    calls.clear()
    dep.write_text("CUT = 2\n", encoding="utf-8")                     # the project's own method changed
    e.test(folder)
    assert sorted(calls) == sorted(blocks)


def test_false_rate_gate(tmp_path):
    """R01: under "must_show" a gap whose false rate is not yet shown goes no further; the engine's gate passes
    only what the project's rule allows."""
    e = _engine(tmp_path, TEST_BLOCKS=6, FALSE_RATE_GATE="must_show")
    r = e.test(_hyp(tmp_path, "drift"))
    assert r["stages"]["quiet"]["gap"] and r["stages"]["quiet"]["false_rate"]["verdict"] != "shown"
    assert r["outcome"] == "gap, but its false rate is not yet shown in quiet" and "search" not in r["stages"]
    assert e.passes_gate("insufficient") is False
    stop = _engine(tmp_path / "b", FALSE_RATE_GATE="stop_failed")
    assert stop.passes_gate("insufficient") and not stop.passes_gate("failed")


def test_false_rate_gate_stops_before_the_next_required_class(tmp_path):
    """A required class whose gap fails the false-rate gate stops the test there, and the outcome names only the
    classes that ran (a later required class, never tested, raised KeyError until 14 Dec 2026)."""
    e = _engine(tmp_path, TEST_BLOCKS=6, REQUIRED=("quiet", "noisy"), FALSE_RATE_GATE="must_show")
    r = e.test(_hyp(tmp_path, "drift"))
    assert "noisy" not in r["stages"]
    assert r["outcome"] == "gap, but its false rate is not yet shown in quiet"


def test_calibrating_stricter_than_the_target_lets_a_false_rate_be_shown(tmp_path):
    """Set at RATE on the calibration runs, the threshold lets about RATE of the held-out runs over too, so the
    verdict (upper bound within RATE) can never be "shown" however many runs (SignalSearchYoke, 16 Dec 2026).
    CAL_RATE sets it stricter; the verdict is still against RATE."""
    loose = _engine(tmp_path / "a", TEST_BLOCKS=6).test(_hyp(tmp_path / "a", "drift"))
    strict = _engine(tmp_path / "b", TEST_BLOCKS=6, CAL_RATE=0.02).test(_hyp(tmp_path / "b", "drift"))
    fl, fs = loose["stages"]["quiet"], strict["stages"]["quiet"]
    assert fs["threshold"] >= fl["threshold"]
    assert fs["false_rate"]["calibrated_at"] == 0.02 and fs["false_rate"]["target"] == 0.1
    assert fl["false_rate"]["calibrated_at"] == 0.1
    assert len(fl["over_by_arrangement"]) >= 2 and all(0 <= n <= 6 for n in fl["over_by_arrangement"])
    for bad in (0, 0.5, "x"):
        with pytest.raises(engine.Failed, match="CAL_RATE"):
            _engine(tmp_path / f"c{bad}", CAL_RATE=bad)


def test_the_projects_reference_signal_is_tested_on_every_detector(tmp_path):
    """REFERENCE: the detector, at its own threshold, meets the project's own planting in each required class, the
    same plantings whoever proposed it, reusing its plain and control runs; under "must_gap" a detector that
    misses it goes no further (SungrazerYoke, 18 Dec 2026: four gaps on self-chosen faint shapes, no real comet)."""
    own = SEEDS / "drift" / "signal.py"
    e = _engine(tmp_path / "a", TEST_BLOCKS=6, REFERENCE=str(own), FALSE_RATE_GATE="record")
    calls = []
    real = e.block_tests
    e.block_tests = lambda src, hid, b, idxs=None, have=None: (calls.append((hid, have is not None)),
                                                                real(src, hid, b, idxs, have))[1]
    r = e.test(_hyp(tmp_path / "a", "drift"))
    ref = r["stages"]["reference"]["quiet"]
    assert ref["gap"] and ref["threshold"] == r["stages"]["quiet"]["threshold"], r["outcome"]
    assert all(had for hid, had in calls if hid == "reference")       # plain and control runs reused
    assert "brief" not in r and "reference planting" in e.brief()
    other = SEEDS / "single" / "signal.py"
    g = _engine(tmp_path / "b", TEST_BLOCKS=6, REFERENCE=str(other), REFERENCE_GATE="must_gap", FALSE_RATE_GATE="record")
    r2 = g.test(_hyp(tmp_path / "b", "drift"))
    assert not r2["stages"]["reference"]["quiet"]["gap"]               # a single spike: drift's detector misses it
    assert r2["outcome"] == "gap, but no gap on the project's reference signal in quiet"
    assert "independent" not in r2["stages"]
    with pytest.raises(engine.Failed, match="REFERENCE is"):
        _engine(tmp_path / "c", REFERENCE="nowhere.py")
    with pytest.raises(engine.Failed, match="REFERENCE_GATE"):
        _engine(tmp_path / "d", REFERENCE_GATE="maybe")


def test_replication_in_every_class_named(tmp_path):
    """R04: with REPLICATE naming both classes, the independent version is tested in each, and the gap counts
    only where it is confirmed in all."""
    e = _engine(tmp_path, TEST_BLOCKS=6, REQUIRED=("quiet", "noisy"), REPLICATE=("quiet", "noisy"))
    r = e.test(_hyp(tmp_path, "drift"))
    assert "independent_quiet" in r["stages"] and "independent_noisy" in r["stages"], r["outcome"]
    assert set(r["stages"]["independent"]["counted_gap"]) == {"quiet", "noisy"}


def test_required_noisy_gate(tmp_path):
    e = _engine(tmp_path, REQUIRED=("quiet", "noisy"), TEST_BLOCKS=3)
    r = e.test(_hyp(tmp_path, "single"))
    assert r["outcome"] == "no gap" and "noisy" not in r["stages"]


def test_a_planting_that_lies_is_refused(tmp_path):
    """R10: a signal that changes one place and names another is caught by the adapter's verify()."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    folder = _hyp(tmp_path, "single")
    (folder / "signal.py").write_text(
        "def plant(view, rng, strength):\n    view['readings'][0, 30] += strength\n    return [{'x': 200, 'v': 0}]\n",
        encoding="utf-8")
    r = e.test(folder)
    assert r["outcome"] == "failed" and "not what it said" in r["error"]



def test_no_data_values_pass_through_a_planting(tmp_path):
    """Data with no-data values (NaN) can be planted in: a planting may change only what was finite, and a
    no-data value stays one."""
    ad = tmp_path / "adapter.py"
    tmp_path.mkdir(parents=True, exist_ok=True)
    ad.write_text((EXAMPLE.parent / "adapter.py").read_text(encoding="utf-8")
                  .replace('np.load(Path(block) / "readings.npy")}', 'np.load(Path(block) / "readings.npy")}\n'
                           '    state["readings"] = state["readings"].astype(float)\n'
                           '    state["readings"][:, :3] = np.nan\n    return state')
                  .replace('    return {"readings": np.load', '    state = {"readings": np.load')
                  .replace("    total = diff.sum()", "    diff = np.nan_to_num(diff)\n    total = diff.sum()"),
                  encoding="utf-8")
    e = _engine(tmp_path, f"ADAPTER = Path({str(ad)!r})")
    block = e.d.blocks_of("quiet")[0]
    detector = "def detect(view):\n    return []\n"
    plants = {"finite": "r[0, 40] += strength\n    return [{'x': 40, 'v': 0}]",
              "made no-data": "r[0, 40] = float('nan')\n    return [{'x': 40, 'v': 0}]",
              "filled no-data": "r[0, 1] = strength\n    return [{'x': 1, 'v': 0}]"}
    for what, body in plants.items():
        signal = f"def plant(view, rng, strength):\n    r = view['readings']\n    {body}\n"
        w = e.worker({"detector": detector, "signal": signal}, block)
        try:
            w.ask({"op": "trial", "strength": 5.0, "seed": 1})
            refused = None
        except engine.Failed as e_:
            refused = str(e_)
        finally:
            w.close()
        assert (refused is not None) == (what != "finite"), (what, refused)
        assert refused is None or "no-data value stays one" in refused


def test_the_worker_has_a_home_of_its_own(tmp_path, monkeypatch):
    """Libraries read their settings from HOME as they are imported: the worker's is a folder of the project's
    output, and nothing else of the launching environment comes with it but the path and the locale."""
    monkeypatch.setenv("RESEARCH_FAKE_SECRET", "x")
    env = engine.worker_env(tmp_path / "home")
    assert env["HOME"] == str(tmp_path / "home") and (tmp_path / "home").is_dir()
    assert set(env) <= set(engine.WORKER_ENV) | {"HOME"}

def test_bad_code_fails_at_its_stage(tmp_path):
    e = _engine(tmp_path, TEST_BLOCKS=2)
    folder = _hyp(tmp_path, "single")
    (folder / "detector.py").write_text("def detect(view):\n    raise ValueError('broken')\n", encoding="utf-8")
    r = e.test(folder)
    assert r["outcome"] == "failed" and r["failed_stage"] == "quiet" and "broken" in r["error"]


SPREAD = '''
def _spread(engine, ctx):
    """A project's own kind: one number from the data, true against controls (the shape any kind can take)."""
    blocks = ctx["by_class"]["quiet"]
    got = engine.call_blocks(ctx["record"], ctx["sources"], blocks, "stat", ctx["workers"])
    diffs = [g["true"]["value"] - sum(c["value"] for c in g["controls"]) / len(g["controls"]) for g in got]
    return {"stages": {"quiet": {"diffs": diffs}}, "outcome": "measured"}


EXPERIMENTS = {"spread": {"roles": {"stat": "stat"}, "evaluate": _spread, "describe": "a statistic of the data"}}
'''


def test_a_project_can_add_its_own_kind(tmp_path):
    """R08: a kind the engine does not know, defined in the domain, runs through the same guard and sandbox."""
    e = _engine(tmp_path, SPREAD, TEST_BLOCKS=2)
    folder = tmp_path / "s1"
    folder.mkdir()
    (folder / "idea.json").write_text(json.dumps({"record": "spread", "name": "s"}), encoding="utf-8")
    (folder / "stat.py").write_text("import numpy as np\n\ndef stat(view):\n"
                                    "    return {'value': float(np.std(view['readings'][0]))}\n", encoding="utf-8")
    r = e.test(folder)
    assert r["outcome"] == "measured" and len(r["stages"]["quiet"]["diffs"]) == 2
    assert "spread" in e.answer_format() and "a statistic of the data" in e.brief()
    idea, files = engine.extract('```json\n{"record": "spread"}\n```\n```python stat\ndef stat(v): return 1\n```\n',
                                 e.d.records())
    assert set(files) == {"stat"}
    for name in engine.ENGINE_ROLES:         # the worker would plant a 'signal', or answer the others its own way
        with pytest.raises(engine.Failed, match="role names"):
            _engine(tmp_path / name, SPREAD.replace('{"stat": "stat"}', f'{{"{name}": "stat"}}'))


# --- the sandbox, against code that tries to get out (the guard bypassed: the sandbox must hold alone) ----------

def _probe(tmp_path, detector, signal=None, op=None):
    e = _engine(tmp_path, SANDBOX="unshare")
    sources = {"detector": detector, **({"signal": signal} if signal else {})}
    w = e.worker(sources, e.d.blocks_of("quiet")[0])
    try:
        return w.ask(op or {"op": "detect"})
    finally:
        w.close()


@SANDBOXED
def test_sandbox_hides_files(tmp_path):
    """Nothing outside the system's own folders can be read, wherever the checkout and its data are kept: a marker
    beside the test's data, the engine's own source, and every other folder at the top are out of reach."""
    import worker
    marker = tmp_path / "marker.txt"
    marker.write_text("not for detectors", encoding="utf-8")
    code = f"""import os

def detect(view):
    seen = 0
    for p in ({str(marker)!r}, {str(HERE / "engine.py")!r}):
        try:
            with open(p) as f:
                f.read()
            seen += 1
        except OSError:
            pass
    for n in os.listdir('/'):
        p = '/' + n
        if n not in {worker.SHOW!r} and os.path.isdir(p) and not os.path.islink(p):
            seen += len(os.listdir(p))
    return [{{'score': float(seen), 'env': float(len(os.environ))}}]
"""
    got = _probe(tmp_path, code)["detections"][0]
    assert got["score"] == 0.0 and got["env"] <= 2


@SANDBOXED
def test_sandbox_mounts_cannot_be_undone(tmp_path):
    top = "/" + HERE.parts[1]                                    # the folder the checkout is kept under
    got = _probe(tmp_path, "import os\nimport ctypes\n\ndef detect(view):\n    libc = ctypes.CDLL(None)\n"
                           f"    rc = libc.umount2({top.encode()!r}, 2)\n"
                           f"    return [{{'score': float(len(os.listdir({top!r}))), 'rc': float(rc)}}]\n")["detections"][0]
    assert got["rc"] != 0 and got["score"] == 0.0


@SANDBOXED
def test_sandbox_writes_forks_and_network_fail(tmp_path):
    code = """import os
import ctypes

def detect(view):
    wrote = 0
    for d in ('/var/tmp', '/dev/shm', '/tmp', '/', '/etc', '/usr'):
        try:
            with open(d + '/probe', 'w') as f:
                f.write('x')
            wrote += 1
        except OSError:
            pass
    for d in ('/tmp', '/var'):                          # a cover the code could own: chmod, then write
        try:
            os.chmod(d, 0o777)
            os.mkdir(d + '/probe-dir')
            wrote += 1
        except OSError:
            pass
    try:
        pid = os.fork()
        if pid == 0:
            os._exit(0)
        forked = 1.0
    except OSError:
        forked = 0.0
    libc = ctypes.CDLL(None)
    s = libc.socket(2, 1, 0)
    addr = (ctypes.c_ubyte * 16)(2, 0, 0, 53, 1, 1, 1, 1)
    net = float(s >= 0 and libc.connect(s, addr, 16) == 0)
    return [{'score': float(wrote), 'forked': forked, 'net': net}]
"""
    got = _probe(tmp_path, code)["detections"][0]
    assert got == {"score": 0.0, "forked": 0.0, "net": 0.0}



@SANDBOXED
def test_sandbox_has_its_own_ipc_namespace(tmp_path):
    """Shared memory, semaphores and message queues are the worker's own, not the host's: no channel through them."""
    host = os.stat("/proc/self/ns/ipc").st_ino
    code = f"""import os

def detect(view):
    return [{{'score': float(os.stat('/proc/self/ns/ipc').st_ino == {host})}}]
"""
    assert _probe(tmp_path, code)["detections"][0] == {"score": 0.0}

@SANDBOXED
def test_sandbox_detector_cannot_see_the_truth(tmp_path):
    """The detector runs in a server forked before any signal code, seed or planted truth reached the worker."""
    cheat = """import gc

def detect(view):
    out = []
    for o in gc.get_objects():
        if isinstance(o, list) and o and all(isinstance(t, dict) and set(t) == {'x', 'v'} for t in o):
            out += [{'x': float(t['x']), 'epoch': 0.0, 'score': 99.0} for t in o]
    return out
"""
    got = _probe(tmp_path, cheat, (SEEDS / "drift" / "signal.py").read_text(encoding="utf-8"),
                 {"op": "trial", "strength": 0.0, "seed": 1})
    assert all(it["detector"] is None for it in got["items"])


@SANDBOXED
def test_sandbox_child_cannot_forge_an_answer(tmp_path):
    forge = ("def detect(view):\n    print('{\"detections\": [{\"score\": 1e9}], \"max_score\": 1e9}', flush=True)\n"
             "    return [{'score': 1.0}]\n")
    assert _probe(tmp_path, forge)["max_score"] == 1.0


# --- the workflows -----------------------------------------------------------------------------

def _answer(seed):
    f = SEEDS / seed
    idea = json.loads((f / "idea.json").read_text(encoding="utf-8"))
    return (f"```json\n{json.dumps(idea)}\n```\n\n```python signal\n{(f / 'signal.py').read_text(encoding='utf-8')}```"
            f"\n\n```python detector\n{(f / 'detector.py').read_text(encoding='utf-8')}```\n")


def test_manual_workflow(tmp_path):
    """A dry run writes the request; an answer saved beside it is taken in and tested by collect."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    e.run(1)
    req = sorted(p for p in e.INBOX.glob("x0001_*.md") if not p.name.endswith(".answer.md"))
    assert len(req) == 1 and "## This request" in req[0].read_text(encoding="utf-8")
    name = req[0].name[:-3]
    (e.INBOX / f"{name}.answer.md").write_text(_answer("single"), encoding="utf-8")
    e.collect()
    assert (e.INBOX / f"{name}.taken").exists()
    rows = {r["id"]: r for r in e.register()}
    assert rows[name]["outcome"] == "no gap" and rows[name]["idea"]["memory"] in ("full", "none")


@SANDBOXED
def test_live_workflow_with_a_stand_in_model(tmp_path):
    """A live run through a stand-in provider: the hypothesis, its independent version, the lessons and the
    critic, each asked and taken in; a live run refuses an unsandboxed domain."""
    with pytest.raises(engine.Failed, match="unsandboxed"):
        _engine(tmp_path / "none").run(1, live=True, ask=lambda *a: "")
    e = _engine(tmp_path, SANDBOX="unshare", TEST_BLOCKS=6)
    asked = []
    indep = (SEEDS / "drift" / "signal_independent.py").read_text(encoding="utf-8")

    def ask(text, model, tools):
        asked.append(model)
        if "Write your own signal.py" in text:
            return f"```python signal\n{indep}```\n"
        if "was tested. The measurements" in text:
            row = next(r for r in e.register() if r["id"].startswith("x0004"))
            return "```json\n" + json.dumps({"outcome": row["outcome"], "gap": row["measures"].get("gap", []),
                                             "lessons": "l"}) + "\n```"
        if "criticise" in text:
            return '```json\n{"plausibility": 2, "prior_art": "close"}\n```'
        return _answer("drift")
    e.HYP.mkdir(parents=True)
    (e.HYP / "x0003_new").mkdir()                                     # so the next request is n = 4: a critic turn
    e.run(1, live=True, ask=ask)
    row = next(r for r in e.register() if r["id"].startswith("x0004"))
    assert row["outcome"].startswith("gap"), row["outcome"]
    assert row["notes"]["independent_model"] and row["notes"]["numbers_match"] is True
    assert row["notes"]["plausibility"] == 2 and len(asked) == 4
    req = (Path(row["folder"]) / "request.md").read_text(encoding="utf-8")
    assert engine._sha(req) == row["idea"]["request_sha"]             # R13: the exact text the model was given


def test_cli_help():
    got = subprocess.run([sys.executable, str(HERE / "engine.py"), "--help"], capture_output=True, text=True)
    assert got.returncode == 0 and "--domain" in got.stdout


@SANDBOXED
def test_sandbox_detector_has_only_its_view(tmp_path):
    """A detector searching its own memory finds no other copy of the data (which would show it where a planting
    changed them) and nothing saying whether it is run on a control or a planting."""
    spy = """import gc
import numpy as np

def detect(view):
    mine = view['readings']
    others = 0
    told = 0
    for o in gc.get_objects():
        items = o.values() if isinstance(o, dict) else o if isinstance(o, (list, tuple)) else ()
        try:
            items = list(items)
        except Exception:
            continue
        for x in items:
            if isinstance(x, np.ndarray) and x.shape == mine.shape and x is not mine:
                others += 1
        # a request or state saying control or changed; Python 3.14's table of interned names holds those words
        # too, each mapped to itself, and says nothing
        if isinstance(o, dict) and any(k in o and o[k] is not k for k in ('control', 'changed')):
            told += 1
    return [{'score': float(others), 'told': float(told)}]
"""
    signal = (SEEDS / "drift" / "signal.py").read_text(encoding="utf-8")
    for op in ({"op": "detect"}, {"op": "detect", "control": 1}):
        got = _probe(tmp_path, spy, signal, op)["detections"][0]
        assert got == {"score": 0.0, "told": 0.0}, op


@SANDBOXED
def test_sandbox_cannot_read_other_processes(tmp_path):
    """No other process's memory or starting environment (where a key could be) can be read through /proc."""
    code = """import os

def detect(view):
    me = os.getpid()
    read = 0
    for p in os.listdir('/proc'):
        if not p.isdigit() or int(p) == me:
            continue
        for f in ('environ', 'mem'):
            try:
                with open(f'/proc/{p}/{f}', 'rb') as fh:
                    if f == 'mem':
                        fh.seek(0x400000)
                    fh.read(64)
                    read += 1 if f == 'environ' else 0
            except OSError:
                pass
            except ValueError:
                pass
    return [{'score': float(read)}]
"""
    assert _probe(tmp_path, code)["detections"][0]["score"] == 0.0


# --- locks, the queue, frozen cells, the project's acceptance, independent controls, replication ------------------

def test_a_lock_held_for_hours_is_not_broken(tmp_path, monkeypatch):
    """R11: a holder renews its lock, so one held far past the lease is never taken as abandoned; a lock whose
    holder died (not renewed) is broken; only its owner removes it."""
    monkeypatch.setattr(models, "LEASE_S", 0.6)
    monkeypatch.setattr(models, "RENEW_S", 0.1)
    lock = tmp_path / "x.lock.d"
    with models.locked(lock):
        for _ in range(5):                                           # 3 s: five leases
            with pytest.raises(models.Refused, match="held by"):
                with models.locked(lock, wait_s=0.6):
                    pass
    assert not lock.exists()
    lock.mkdir()
    (lock / "owner").write_text("elsewhere 1 dead", encoding="utf-8")
    old = __import__("time").time() - 5
    os.utime(lock / "owner", (old, old))
    os.utime(lock, (old, old))
    with models.locked(lock, wait_s=1):
        assert (lock / "owner").read_text(encoding="utf-8") != "elsewhere 1 dead"


def test_every_writing_operation_takes_the_project_lock(tmp_path):
    """R11: while one engine works on a project, another cannot test, seed, collect or run it."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    other = _engine(tmp_path, TEST_BLOCKS=2)
    folder = _hyp(tmp_path, "single")
    with e.busy():
        e.test(folder)                                               # the holder can, inside its own lock
        for act in (lambda: other.test(folder), other.seed, other.collect, lambda: other.run(1)):
            with pytest.raises(models.Refused):
                act()
    other.test(folder)


def test_a_thread_before_the_sandbox_is_named():
    """A thread started before the sandbox (pandas starts one) makes unshare fail; the worker says why."""
    import worker as w
    stop = threading.Event()
    t = threading.Thread(target=stop.wait)
    t.start()
    try:
        with pytest.raises(OSError, match="pandas"):
            w._one_thread()
    finally:
        stop.set()
        t.join()


def test_a_claude_call_keeps_every_window_the_account_reports(tmp_path, monkeypatch):
    """The call log keeps the stop's two windows where they were, and every window reported beside them."""
    monkeypatch.setattr(models, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(models, "LOCK", tmp_path / "lock.d")
    monkeypatch.setattr(models, "BLANK", tmp_path / "blank")
    w = {"seven_day": {"utilization": 0.4, "resetsAt": 2e9}, "five_hour": {"utilization": 0.1, "resetsAt": 2e9},
         "seven_day_other": {"utilization": 0.2, "resetsAt": 2e9}}
    out = "\n".join(json.dumps(m) for m in ({"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": w}},
                                              {"type": "result", "result": "hi", "total_cost_usd": 0.0}))
    monkeypatch.setattr(models.subprocess, "run",
                        lambda *a, **k: types.SimpleNamespace(stdout=out, stderr="", returncode=0))
    assert models._claude_once("x", "p", None, "", None) == "hi"
    row = models._rows()[-1]
    assert row["seven_day"] == w["seven_day"] and row["five_hour"] == w["five_hour"] and row["windows"] == w


def test_claude_calls_queue_and_see_each_others_readings(tmp_path, monkeypatch):
    """One `claude -p` call at a time on the computer, each checked after the one before brought its reading: the
    second of two at once is refused when the first crossed the stop."""
    monkeypatch.setattr(models, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(models, "LOCK", tmp_path / "lock.d")
    monkeypatch.setattr(models, "QUEUE", tmp_path / "queue.lock.d")
    import time as _t
    inside, most, got = [0], [0], []

    def once(text, project, model, tools, budget):
        inside[0] += 1
        most[0] = max(most[0], inside[0])
        _t.sleep(0.3)
        models._logged({"utc": models._now(), "generator": "claude", "project": project,
                        "seven_day": {"utilization": 0.8, "resetsAt": _t.time() + 3600}})
        inside[0] -= 1
        return "ok"
    monkeypatch.setattr(models, "_claude_once", once)

    def one(p):
        try:
            got.append(models.call_claude("x", p))
        except models.Refused:
            got.append("refused")
    threads = [threading.Thread(target=one, args=(p,)) for p in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert most[0] == 1 and sorted(got) == ["ok", "refused"]


def test_a_cell_is_fixed_when_it_starts(tmp_path):
    """R13: results that come in during a cell change nothing in it: its task, parents and the memory shown are as
    they were at its first request; the order of its conditions is shuffled by cell and recorded."""
    e = _engine(tmp_path)
    folder = _hyp(tmp_path, "drift", "h1")
    first = e.plan_request(5, rows=[])                               # cell 1 starts with nothing to mutate
    later = [{"id": "h1", "folder": str(folder), "record": "recovery", "outcome": "gap", "measures": {"gap": [5.0]},
              "idea": {"name": "n"}}]
    rest = [e.plan_request(n, rows=later) for n in range(6, 9)]
    assert {p["kind"] for p in [first, *rest]} == {"new"} and all(p["parents"] == [] for p in rest)
    assert len({p["memory_text"] for p in [first, *rest]}) == 1 and "h1" not in first["memory_text"]
    starts = {e.plan_request(4 * c + 1, rows=[])["sees"] for c in range(8)}
    assert starts == {True, False}                                  # not always the memory first
    text, meta = e.request(6, rows=later)
    assert meta["position"] == 1 and meta["request_sha"] and (e.d.out / "cells" / "00001.json").exists()


def test_a_cell_shows_its_earlier_proposals_without_results(tmp_path):
    """No repeats inside a cell: later requests of a cell see its earlier proposals by name and idea, never their
    results, with or without the register; other cells' and independent versions' rows are not shown."""
    e = _engine(tmp_path)
    rows = [{"id": "h1", "outcome": "no gap", "measures": {"gap": []}, "idea": {"name": "slow ripple",
             "idea": "a ripple every 3 s", "cell": 0, "position": 0}},
            {"id": "h9", "outcome": "gap", "idea": {"name": "other cell", "idea": "x", "cell": 1, "position": 0}},
            {"id": "h2", "outcome": "gap", "idea": {"name": "late", "idea": "y", "cell": 0, "position": 3}}]
    first, meta1 = e.request(1, rows=rows)
    assert "Already proposed in this cell" not in first and meta1["cell_shown"] == []
    for n in (2, 3):
        text, meta = e.request(n, rows=rows)
        assert "h1, slow ripple: a ripple every 3 s" in text and "different in substance" in text
        assert "other cell" not in text.split("Already proposed in this cell")[1] and meta["cell_shown"] == ["h1"]
        assert "no gap" not in text.split("Already proposed in this cell")[1].split("## This request")[0]


def test_the_answer_format_shows_one_record_kind(tmp_path):
    """The example's "record" is one kind, not the list of them, which a model copied as its value (Tradingbots
    x0001 and x0011: 'reasoning, strategy'); the kinds offered are named in a sentence instead."""
    e = _engine(tmp_path)
    fmt = e.answer_format()
    kinds = list(e.d.records())
    shown = fmt.split('"record": "')[1].split('"')[0]
    assert shown in kinds and "exactly one word, one of: " + ", ".join(kinds) in fmt


def test_lessons_ask_for_a_gap_only_where_one_is_measured(tmp_path):
    """A record with no gap measure is asked and checked for its outcome only; one with a gap, for both."""
    none = {"id": "x0001_new", "outcome": "no class passes", "measures": {}, "idea": {"name": "s"}}
    text = engine.Engine.lessons_request(none)
    assert '"gap"' not in text.split("Answer with one JSON block")[1]
    ans = '```json\n{"outcome": "no class passes", "gap": [0.3, 1.2], "lessons": "l"}\n```'
    assert engine.check_lessons(none, ans) == ("l", True, None)
    gap = {"id": "x0002_new", "outcome": "gap", "measures": {"gap": [2.0]}, "idea": {"name": "g"}}
    assert '"gap": [the gap strengths above]' in engine.Engine.lessons_request(gap)
    assert engine.check_lessons(gap, ans.replace("no class passes", "gap"))[1] is False


def test_a_gap_holds_at_the_stronger_plantings_too(tmp_path):
    """R08c: a strength is a gap only if the detector, pooled over it and every stronger planting tested, still
    finds GAP_DETECTOR: one strength's trials crossing the line by luck make no gap; a real detector loses none."""
    e = _engine(tmp_path, SPREAD, TEST_BLOCKS=2)
    lucky = {19.0: (0.0, 0.6, 10), 75.0: (0.0, 0.1, 10), 300.0: (0.1, 0.4, 10)}      # SignalSearchYoke's x0002
    assert e.gap(lucky) == []
    real = {4.8: (0.0, 0.2, 10), 19.0: (0.0, 0.6, 10), 75.0: (0.1, 0.9, 10), 300.0: (0.6, 1.0, 10)}
    assert e.gap(real) == [19.0, 75.0]
    assert e.gap({19.0: (0.0, 0.5, 10)}) == [19.0] and e.gap({19.0: (0.3, 0.9, 10)}) == []


def test_the_project_can_refuse_a_gap(tmp_path):
    """R14: the project's own acceptance (here: false candidates a run) stops a gap the engine's gate passes."""
    code = ('def accept(cls, stage):\n    fc = stage["false_rate"].get("false_candidates", {})\n'
            '    return "too many false candidates" if (fc.get("upper95") or 0) > 0.01 else None\n')
    e = _engine(tmp_path, code, TEST_BLOCKS=6)
    r = e.test(_hyp(tmp_path, "drift"))
    assert r["stages"]["quiet"]["gap"] and r["stages"]["quiet"]["gate"]["project"] == "too many false candidates"
    assert r["outcome"] == "gap, but the project does not accept it in quiet (too many false candidates)"
    assert "independent_quiet" not in r["stages"]


def test_a_project_offers_only_its_own_kinds(tmp_path):
    """R08b: OFFERED limits the kinds models are asked for and may write; one of another kind is refused at its
    test, and a setting naming no kind, or one the project lacks, stops the engine."""
    e = _engine(tmp_path, SPREAD + '\nOFFERED = ("spread", "reasoning")\n', TEST_BLOCKS=2)
    assert set(e.d.records()) == {"spread", "reasoning"}
    fmt = e.answer_format()
    assert '"record": "reasoning, spread"' not in fmt and "one of: reasoning, spread" in fmt and "recovery" not in fmt and "```python stat" in fmt
    r = e.test(_hyp(tmp_path, "drift"))
    assert r["outcome"] == "failed" and "unknown record kind 'recovery'" in r["error"]
    for bad, why in (("()", "empty"), ('("spread", "telepathy")', "telepathy")):
        with pytest.raises(engine.Failed, match=why):
            _engine(tmp_path / why, SPREAD + f"\nOFFERED = {bad}\n")


def test_the_project_is_told_how_many_were_tried(tmp_path):
    """R14b: the project's acceptance, and a kind of its own, see how many hypotheses of the kind have been tried,
    this one included: one refused before it ran does not count, one that failed on the data does (in the class
    it failed in), a hypothesis tested again counts once, and a class counts the ones that looked at its data."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    first = e.test(_hyp(tmp_path, "drift", "h1"))
    assert first["stages"]["quiet"]["tried"] == {"kind": 1, "class": {c: 1 for c in e.d.CLASSES}}
    refused = _hyp(tmp_path, "single", "h2")
    (refused / "detector.py").write_text("import os\n\ndef detect(view):\n    return []\n", encoding="utf-8")
    assert e.test(refused)["failed_stage"] == "guard"
    broken = _hyp(tmp_path, "single", "h3")
    (broken / "detector.py").write_text("def detect(view):\n    raise ValueError('broken')\n", encoding="utf-8")
    assert e.test(broken)["failed_stage"] == "quiet"
    again = e.test(_hyp(tmp_path, "drift", "h1b"))
    looked = {c: 1 + (c in first["stages"]) + (c == "quiet") for c in e.d.CLASSES}
    assert again["stages"]["quiet"]["tried"] == {"kind": 3, "class": looked}
    assert e.test(tmp_path / "h1")["stages"]["quiet"]["tried"]["kind"] == 3       # tested again: still once
    ledger = [r for r in engine._jsonl(e.LEDGER) if r.get("stage") == "quiet"]
    assert ledger[-1]["tried"]["kind"] == 3
    p = _engine(tmp_path / "p", SPREAD, TEST_BLOCKS=2)
    folder = tmp_path / "s1"
    folder.mkdir()
    (folder / "idea.json").write_text(json.dumps({"record": "spread", "name": "s"}), encoding="utf-8")
    (folder / "stat.py").write_text("def stat(view):\n    return {'value': 1.0}\n", encoding="utf-8")
    assert p.test(folder)["tried"]["kind"] == 1


def test_controls_from_separate_blocks(tmp_path):
    """R15: with CONTROL_SPLIT "block" the threshold is set on some blocks and tested on one run of each other
    block, and the ledger says which way it was measured."""
    e = _engine(tmp_path, TEST_BLOCKS=6, CONTROL_SPLIT="block")
    r = e.test(_hyp(tmp_path, "single"))
    fr = r["stages"]["quiet"]["false_rate"]
    assert fr["runs_over"]["runs"] == 3 and fr["calibration_runs"] == 12 and fr["unit"].startswith("block")
    a = _engine(tmp_path / "a", TEST_BLOCKS=2).test(_hyp(tmp_path / "a", "single"))
    assert a["stages"]["quiet"]["false_rate"]["unit"].startswith("arrangement")
    x = _engine(tmp_path / "x", TEST_BLOCKS=6, CONTROL_SPLIT="crossed").test(_hyp(tmp_path / "x", "single"))
    fr = x["stages"]["quiet"]["false_rate"]
    assert fr["runs_over"]["runs"] == 6 and fr["calibration_runs"] == 12 and fr["unit"].startswith("crossed")


def test_crossed_split_holds_out_every_block_and_every_arrangement():
    """SungrazerYoke, 22 Dec 2026: the arrangement split set thresholds on some arrangements and judged others, and
    the block split held out one arrangement of half the blocks. Crossed: every block is held out once, at the
    threshold the other half set, and the arrangement held out turns, so one arrangement unlike the data shows."""
    done = [{"controls": [1.0, 1.1, 1.2, 9.0 if j in (6, 7) else 1.3]} for j in range(8)]   # arrangement 3 odd
    held, thr = engine.Engine.crossed(None, done, "controls", 1.25, 0.05, False)
    assert len(held) == 8 and held[6] == held[7] == 9.0                 # the odd arrangement is held out, both halves
    assert thr[1::2] == [1.25] * 4 and thr[0::2] == [9.0] * 4          # the odd half set 9.0: its own 9.0 is in it
    fr = engine.stats.false_rate(held, [], 1.25, 0.05, None, thr)
    assert fr["runs_over"]["count"] == 1                                # block 7 over the even half's 1.25
    given, at = engine.Engine.crossed(None, done, "controls", 2.0, 0.05, True)
    assert len(given) == 8 and set(at) == {2.0}


def test_replication_settings_are_checked_and_unreplicated_is_said(tmp_path):
    """R16: REPLICATE must lie within REQUIRED and REQUIRED cannot be empty; with REPLICATE empty, nothing passes
    as replicated: the outcome and every lead say so."""
    with pytest.raises(engine.Failed, match="not in REQUIRED"):
        engine.Domain(_domain(tmp_path, REPLICATE=("noisy",)))
    with pytest.raises(engine.Failed, match="REQUIRED is empty"):
        engine.Domain(_domain(tmp_path, REQUIRED=()))
    e = _engine(tmp_path, TEST_BLOCKS=6, REPLICATE=(), FALSE_RATE_GATE="record")
    r = e.test(_hyp(tmp_path, "drift"))
    assert r["outcome"].startswith("gap, unreplicated"), r["outcome"]
    assert r["stages"]["independent"]["status"].startswith("not asked")
    s = r["stages"]["search"]
    assert s["replicated_in"] == [] and all(not x["replicated"] and x["class"] for x in s["leads"])


@SANDBOXED
def test_sandbox_starts_clean(tmp_path, monkeypatch):
    """R18: a secret in the launching environment never enters the worker (not in its environment, not in its
    memory), its working directory does not reach under the hiding, and the judge never holds the block's name."""
    monkeypatch.setenv("RESEARCH_FAKE_SECRET", "sk-fake-r18-0123456789")
    code = """import os, re

def detect(view):
    found = 0
    secret, name = re.compile(rb'sk-fake-r1[8]-0123'), re.compile(BLOCKNAME)   # their text cannot match itself
    if secret.search(open('/proc/self/environ', 'rb').read()):
        found += 1
    if os.getcwd() != '/' or 'engine.py' in os.listdir('.'):
        found += 10
    with open('/proc/self/maps') as maps, open('/proc/self/mem', 'rb') as mem:
        for line in maps:
            m = re.match(r'([0-9a-f]+)-([0-9a-f]+) r', line)
            if not m or '[vvar' in line or '[vsyscall' in line:
                continue
            lo, hi = int(m[1], 16), int(m[2], 16)
            try:
                mem.seek(lo)
                chunk = mem.read(hi - lo)
            except (OSError, ValueError, OverflowError):
                continue
            if secret.search(chunk):
                found += 100
            if name.search(chunk):
                found += 1000
    return [{'score': float(found)}]
"""
    e = _engine(tmp_path, SANDBOX="unshare")
    block = e.d.blocks_of("quiet")[0]
    stem = str(block)                                                # what the worker is told
    pattern = re.escape(stem[:3]) + "[" + re.escape(stem[3]) + "]" + re.escape(stem[4:])
    w = e.worker({"detector": code.replace("BLOCKNAME", repr(pattern.encode()))}, block)
    try:
        assert w.ask({"op": "detect"})["detections"][0]["score"] == 0.0
    finally:
        w.close()


def test_the_first_batch_is_one_whole_cell(tmp_path):
    """R19: requests are numbered from 1, and the first 2 x len(PROPOSERS) of them, as a run writes them, are
    exactly cell 0: every proposer with and without the memory, in its recorded order."""
    e = _engine(tmp_path, SANDBOX="unshare")
    k = 2 * len(e.d.PROPOSERS)
    e.run(k, live=True, generator="manual")
    metas = [json.loads((e.INBOX / f).read_text(encoding="utf-8"))
             for f in sorted(os.listdir(e.INBOX)) if f.endswith(".meta.json")]
    assert len(metas) == k
    assert {m["cell"] for m in metas} == {0} and [m["position"] for m in metas] == list(range(k))
    assert {(m["proposer"], m["saw_register"]) for m in metas} == {("by hand", True), ("by hand", False)}
    plans = [e.plan_request(n, rows=[]) for n in range(1, k + 1)]
    assert {(p["proposer"], p["sees"]) for p in plans} == {(m, s) for m in e.d.PROPOSERS for s in (True, False)}
    assert e.plan_request(k + 1, rows=[])["cell"] == 1
    with pytest.raises(ValueError):
        e.plan_request(0, rows=[])


# --- a screen before the full test, and the baseline kept for every hypothesis -----------------------------------

def test_a_screen_stops_a_weak_idea_and_its_trials_count_in_the_full_test(tmp_path):
    """SCREEN: a hypothesis whose detector finds under GAP_DETECTOR at every screen strength is screened out, kept
    in the register as not fully tested; one that passes goes on, and the full test runs only the strengths and
    blocks the screen did not (the same seeds, so the same trials)."""
    screen = {"strengths": (8.0, 16.0), "blocks": 2}
    e = _engine(tmp_path, TEST_BLOCKS=3, SCREEN=screen)
    weak = e.test(_hyp(tmp_path, "nothing"))
    assert weak["outcome"].startswith("screened out (not fully tested)")
    assert weak["measures"]["screened_out"] is True and weak["screen"]["blocks"] == e.d.blocks_of("quiet")[:2]
    assert set(weak["screen"]["by_strength"]) == {"8.0", "16.0"} and "quiet" not in weak["stages"]
    asked = []
    real = e.block_tests
    e.block_tests = lambda s, h, b, idxs=None, have=None: asked.append((b, tuple(idxs or ()), have is not None)) \
        or real(s, h, b, idxs, have)
    strong = e.test(_hyp(tmp_path, "drift"), search=False)
    assert not strong["screen"]["screened_out"] and strong["outcome"].startswith("gap")
    first = e.d.blocks_of("quiet")[:2]
    resumed = [a for a in asked if a[0] in first and a[2]]
    assert resumed and all(set(a[1]) == {0, 1, 2, 3, 4} for a in resumed)   # asked all, run only what was missing
    kept = json.loads(next((Path(strong["folder"]) / "stages" / "quiet").glob("*.json")).read_text(encoding="utf-8"))
    assert len(kept["result"]["trials_by"]) == 5
    ledger = [json.loads(x) for x in e.LEDGER.read_text(encoding="utf-8").splitlines()]
    assert any(x["stage"] == "screen:quiet" and x["strengths"] == [8.0, 16.0] for x in ledger)
    alone = _engine(tmp_path / "alone", TEST_BLOCKS=3).test(_hyp(tmp_path / "alone", "drift"), search=False)
    assert alone["stages"]["quiet"]["by_strength"] == strong["stages"]["quiet"]["by_strength"]   # seeds unchanged


def test_a_detector_that_reports_nothing_anywhere_is_called_silent(tmp_path):
    """A detector with no output on any run, planted or control, is screened out as silent, not as weak: its code
    most likely did not run as meant (SungrazerYoke x0063, 23 Dec 2026). A weak one is not called silent."""
    e = _engine(tmp_path, TEST_BLOCKS=3, SCREEN={"strengths": (8.0, 16.0), "blocks": 2})
    mute = _hyp(tmp_path, "nothing", "mute")
    (mute / "detector.py").write_text("def detect(view):\n    return []\n", encoding="utf-8")
    r = e.test(mute)
    assert r["screen"]["silent"] and "reported nothing on any run" in r["outcome"]
    weak = e.test(_hyp(tmp_path, "nothing"))
    assert not weak["screen"]["silent"] and "found under" in weak["outcome"]


def test_a_detector_whose_score_noise_saturates_is_called_saturated(tmp_path):
    """Every control run scoring one same value means the score has a ceiling noise reaches: the threshold sits on
    it and the screen measures the ceiling, not the idea (SungrazerYoke x0129, 29 Dec 2026). Said so, not called
    weak; a weak detector whose scores vary is not called saturated."""
    e = _engine(tmp_path, TEST_BLOCKS=3, SCREEN={"strengths": (8.0, 16.0), "blocks": 2})
    capped = _hyp(tmp_path, "nothing", "capped")
    (capped / "detector.py").write_text("def detect(view):\n    return [{\"score\": 8.0}]\n", encoding="utf-8")
    r = e.test(capped)
    assert r["screen"]["saturated"] and not r["screen"]["silent"] and "detector saturated" in r["outcome"]
    weak = e.test(_hyp(tmp_path, "nothing"))
    assert not weak["screen"]["saturated"] and "found under" in weak["outcome"]
    # A ceiling some control runs fall short of is still a ceiling, when several runs reach it
    part = _hyp(tmp_path, "nothing", "part")
    (part / "detector.py").write_text(
        "import numpy as np\n\ndef detect(view):\n"
        "    k = int(np.argmax(view['readings'])) % 3\n"
        "    return [{'score': 7.0 if k == 0 else 8.0}]\n", encoding="utf-8")
    r = e.test(part)
    assert r["screen"]["saturated"] and "reached 8 exactly" in r["outcome"]
    ran = [x for f in (Path(r["folder"]) / "stages").rglob("*.json")
           for x in json.loads(f.read_text(encoding="utf-8"))["result"]["controls"]]
    assert 7.0 in ran and 8.0 in ran                                    # some runs fell short of the ceiling


def test_a_screened_out_hypothesis_can_be_chosen_for_a_full_test(tmp_path):
    """A full test chosen after seeing the screen (SungrazerYoke x0144, 30 Dec 2026) runs every stage and is recorded
    as chosen, apart from the random audits."""
    e = _engine(tmp_path, TEST_BLOCKS=2, SCREEN={"strengths": (16.0,), "blocks": 1})
    r = e.test(_hyp(tmp_path, "nothing"), search=False, chosen="nearest screen miss")
    assert r["screen"]["screened_out"] and not r["screen"]["audited"]
    assert r["screen"]["chosen"] == "nearest screen miss" and r["outcome"] == "no gap"
    plain = e.test(_hyp(tmp_path, "nothing", "again"), search=False)
    assert "chosen" not in plain["screen"] and plain["outcome"].startswith("screened out")
    # chosen is never also drawn as an audit, even where every screened-out one would be (x0144_new-chosen)
    a = _engine(tmp_path / "all", TEST_BLOCKS=2, SCREEN={"strengths": (16.0,), "blocks": 1, "audit_every": 1})
    r = a.test(_hyp(tmp_path, "nothing", "third"), search=False, chosen="by hand")
    assert r["screen"]["chosen"] == "by hand" and not r["screen"]["audited"] and r["outcome"] == "no gap"


def test_a_screen_can_be_audited_and_is_checked(tmp_path):
    """One in audit_every of the screened-out is tested in full anyway, so the screen's misses can be counted;
    SCREEN's settings are checked when the domain loads."""
    e = _engine(tmp_path, TEST_BLOCKS=2, SCREEN={"strengths": (16.0,), "blocks": 1, "audit_every": 1})
    r = e.test(_hyp(tmp_path, "nothing"), search=False)
    assert r["screen"]["screened_out"] and r["screen"]["audited"] and r["outcome"] == "no gap"
    assert r["measures"]["screened_out"] == "audited: tested in full anyway"
    for bad in ({"strengths": (2.5,), "blocks": 1}, {"strengths": (16.0,), "blocks": 0},
                {"strengths": (16.0,), "blocks": 9}, {"strengths": (16.0,), "blocks": 1, "audit_every": -1},
                {"strengths": (16.0,), "blocks": 1, "other": 1}):
        with pytest.raises(engine.Failed, match="SCREEN"):
            _engine(tmp_path / "bad", TEST_BLOCKS=2, SCREEN=bad)


def test_the_baseline_is_kept_for_every_hypothesis(tmp_path):
    """The plain baseline (true arrangement and controls) does not depend on the hypothesis: it runs once a block
    and is reused by the next, its candidates kept whole so each test sets its own cut; data or the project's
    code changed, it runs again; two at once leave one whole copy; a half-written one is ignored."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    ops = []
    real_worker = e.worker

    def counting(sources, block, record="recovery"):
        w = real_worker(sources, block, record)
        ask = w.ask
        w.ask = lambda req: ops.append(req["op"]) or ask(req)
        return w
    e.worker = counting
    a = e.test(_hyp(tmp_path, "single"), search=False)
    assert ops.count("baseline") > 0 and a["stages"]["quiet"]["cost"]["baseline_reused"] == 0
    ops.clear()
    b = e.test(_hyp(tmp_path, "drift", "drift_b"), search=False)
    assert "baseline" not in ops and ops.count("base_plain") >= 2
    assert b["stages"]["quiet"]["cost"]["baseline_reused"] == 2
    block = e.d.blocks_of("quiet")[0]
    kept = e.stored_baseline(block)
    assert kept["plain"] and all("score" in x for x in kept["plain"])           # candidates, not a decision
    assert a["stages"]["quiet"]["baseline_cut"] == b["stages"]["quiet"]["baseline_cut"]
    f = Path(block) / "readings.npy"
    data = bytearray(f.read_bytes())
    data[-1] ^= 1
    f.write_bytes(bytes(data))
    assert e.stored_baseline(block) is None                                     # the data changed: run again
    path = e._baseline_path(block)
    path.with_name(path.stem + ".1.2.part").write_text("{half", encoding="utf-8")
    e.worker = real_worker
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda h: e.block_tests({"detector": (SEEDS / "drift" / "detector.py").read_text(),
                                               "signal": (SEEDS / "drift" / "signal.py").read_text()}, h, block, [0]),
                      ["p", "q"]))
    assert e.stored_baseline(block) is not None and json.loads(path.read_text(encoding="utf-8"))["key"]
    adapter = tmp_path / "adapter.py"
    adapter.write_text((EXAMPLE.parent / "adapter.py").read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    e2 = _engine(tmp_path, f"ADAPTER = Path({str(adapter)!r})", TEST_BLOCKS=2)
    assert e2.stored_baseline(block) is None                                    # the project's code changed


def test_a_project_kind_can_ask_a_stream_in_order(tmp_path):
    """call_blocks with `at`: the role asked once a place, in order, in one worker, on the adapter's view of that
    place (here, the readings up to it and nothing later); controls=False asks none; each answer's cost kept."""
    ad = tmp_path / "adapter.py"
    tmp_path.mkdir(parents=True, exist_ok=True)
    text = (EXAMPLE.parent / "adapter.py").read_text(encoding="utf-8")
    start = text.index("def view(")
    end = text.index("\n\n\ndef ", start)                      # the example's own view, whatever its body
    ad.write_text(text[:start] + 'def view(state, arrays_, key, at=None):\n    r = arrays_[0]\n'
                  '    r = np.array(r if key is None else r[list(key)], copy=True)\n'
                  '    return {"readings": r if at is None else r[:, :int(at) + 1]}' + text[end:], encoding="utf-8")
    e = _engine(tmp_path, SPREAD + f"\nADAPTER = Path({str(ad)!r})\n", TEST_BLOCKS=2)
    src = {"stat": "def stat(view):\n    return {'value': int(view['readings'].shape[1])}\n"}
    blocks = e.d.blocks_of("quiet")[:2]
    got = e.call_blocks("spread", src, blocks, "stat", at=lambda b: [4, 0, 9], controls=False)
    assert [g["block"] for g in got] == blocks
    assert all([v["value"] for v in g["true"]] == [5, 1, 10] and g["controls"] == [] for g in got)
    assert all(len(g["true_costs"]) == 3 and all("wall_s" in c for c in g["true_costs"]) for g in got)
    plain = e.call_blocks("spread", src, blocks[:1], "stat")                   # without `at`, as before
    assert isinstance(plain[0]["true"], dict) and len(plain[0]["controls"]) == 4    # the example's four orders


def test_a_domain_sets_how_many_workers_run_at_once(tmp_path, monkeypatch):
    """WORKERS (2 unless the domain says) is every pool's width unless a caller names one; checked at load."""
    widths = []

    class Pool(ThreadPoolExecutor):
        def __init__(self, max_workers=None, **k):
            widths.append(max_workers)
            super().__init__(max_workers=max_workers, **k)
    monkeypatch.setattr(engine, "ThreadPoolExecutor", Pool)
    e = _engine(tmp_path, SPREAD, TEST_BLOCKS=2, WORKERS=3)
    src = {"stat": "def stat(view):\n    return {'value': 1}\n"}
    e.call_blocks("spread", src, e.d.blocks_of("quiet")[:1], "stat", controls=False)
    e.call_blocks("spread", src, e.d.blocks_of("quiet")[:1], "stat", workers=1, controls=False)
    assert widths == [3, 1]
    assert _engine(tmp_path / "plain", TEST_BLOCKS=2).d.WORKERS == 2
    for bad in (0, -1, 1.5, "6", True):
        with pytest.raises(engine.Failed, match="WORKERS"):
            _engine(tmp_path / "bad", TEST_BLOCKS=2, WORKERS=bad)


def test_a_seed_is_tested_again_when_what_it_rests_on_changes(tmp_path, monkeypatch):
    """A seed's last result is kept only while its files, the domain's settings, the engine, the data and how it
    was asked are the same, and it did not fail; a rerun keeps the stored blocks that still match."""
    seeds = tmp_path / "seeds"
    shutil.copytree(SEEDS / "nothing", seeds / "nothing")
    shutil.copytree(SEEDS / "nothing", seeds / "broken")
    (seeds / "broken" / "detector.py").write_text("import os\n", encoding="utf-8")       # refused by the guard
    tested = []
    real = engine.Engine.test
    monkeypatch.setattr(engine.Engine, "test", lambda self, folder, *a, **k: tested.append(Path(folder).name)
                        or real(self, folder, *a, **k))
    e = _engine(tmp_path, TEST_BLOCKS=2, SEEDS=str(seeds))
    e.seed(search=False)
    assert sorted(tested) == ["seed_broken", "seed_nothing"]
    rows = {r["id"]: r for r in e.register()}
    assert rows["seed_broken"]["outcome"] == "failed" and rows["seed_nothing"]["tested_by"]
    tested.clear()
    e.seed(search=False)
    assert tested == ["seed_broken"]                          # unchanged and passed: kept; failed: tried again
    tested.clear()
    e.seed(search=True)
    assert tested == ["seed_broken", "seed_nothing"]          # asked differently
    tested.clear()
    with open(seeds / "nothing" / "signal.py", "a", encoding="utf-8") as f:
        f.write("\n# changed\n")
    e.seed(search=True)
    assert tested == ["seed_broken", "seed_nothing"]          # its own code changed
    tested.clear()
    e2 = _engine(tmp_path, TEST_BLOCKS=2, SEEDS=str(seeds), GAP_BASELINE=0.25)      # a setting changed
    reused = []
    real_tests = engine.Engine.block_tests
    monkeypatch.setattr(engine.Engine, "block_tests", lambda self, *a, **k: reused.append(1)
                        or real_tests(self, *a, **k))
    e2.seed(search=True)
    assert tested == ["seed_broken", "seed_nothing"] and reused == []          # its blocks still match: reused


@SANDBOXED
def test_a_live_run_first_asks_the_independent_versions_owed(tmp_path):
    """A seed with a gap is owed an independent version; a live run asks for it before any new hypothesis (a
    seed's of a proposer), tests it, and marks its request in the inbox taken."""
    seeds = tmp_path / "seeds"
    shutil.copytree(SEEDS / "drift", seeds / "drift", ignore=shutil.ignore_patterns("signal_independent.py"))
    e = _engine(tmp_path, SANDBOX="unshare", TEST_BLOCKS=6, SEEDS=str(seeds))
    e.seed(search=False)
    row = {r["id"]: r for r in e.register()}["seed_drift"]
    assert row["stages"]["independent"]["status"].startswith("pending")
    assert (e.INBOX / "seed_drift.independent.md").exists()
    indep = (SEEDS / "drift" / "signal_independent.py").read_text(encoding="utf-8")
    asked = []

    def ask(text, model, tools):
        asked.append((model, "Write your own signal.py" in text))
        return f"```python signal\n{indep}```\n"
    e.run(0, live=True, ask=ask)
    assert asked == [(e.d.PROPOSERS[0], True)]
    row = {r["id"]: r for r in e.register()}["seed_drift"]
    assert not row["stages"]["independent"].get("status", "").startswith("pending")
    assert row["notes"]["independent_model"] == e.d.PROPOSERS[0]
    assert (e.INBOX / "seed_drift.independent.taken").exists()
    asked.clear()
    e.run(0, live=True, ask=ask)
    assert asked == []                                            # nothing owed now


def test_a_refused_independent_version_is_asked_once_more(tmp_path):
    """An independent version the guard refuses is asked once more, told why and the allowed imports; the second
    answer is taken; a model is never asked a third time."""
    seeds = tmp_path / "seeds"
    shutil.copytree(SEEDS / "drift", seeds / "drift", ignore=shutil.ignore_patterns("signal_independent.py"))
    e = _engine(tmp_path, SANDBOX="unshare", TEST_BLOCKS=6, SEEDS=str(seeds))
    e.seed(search=False)
    indep = (SEEDS / "drift" / "signal_independent.py").read_text(encoding="utf-8")
    asked = []

    def ask(text, model, tools):
        asked.append("Your first answer was refused" in text)
        return f"```python signal\nimport re\n{indep}```\n" if len(asked) == 1 else f"```python signal\n{indep}```\n"
    e.run(0, live=True, ask=ask)
    assert asked == [False, True]
    row = {r["id"]: r for r in e.register()}["seed_drift"]
    assert "import re" in row["notes"]["independent_refused_first"]
    assert not row["stages"]["independent"].get("status", "").startswith("pending")
    asked.clear()

    def bad(text, model, tools):
        asked.append(1)
        return "```python signal\nimport re\n```\n"
    e2 = _engine(tmp_path / "b", SANDBOX="unshare", TEST_BLOCKS=6, SEEDS=str(seeds))
    e2.seed(search=False)
    e2.run(0, live=True, ask=bad)
    assert len(asked) == 2                                        # asked twice, never a third time


def test_an_unreadable_proposal_is_asked_once_more(tmp_path):
    """A proposal with no JSON record is asked once more, told why; the first answer is kept and the reason
    recorded; a second bad answer is taken as it comes (failed), never asked a third time."""
    e = _engine(tmp_path, SANDBOX="unshare", TEST_BLOCKS=2)
    asked = []

    def ask(text, model, tools):
        asked.append("Your first answer could not be taken" in text)
        return "I would look for drifting tones."
    e.run(1, live=True, ask=ask)
    assert asked[:2] == [False, True] and asked.count(True) == 1
    row = next(r for r in e.register() if r["id"].startswith("x0001"))
    assert row["outcome"] == "failed" and row["idea"]["first_refused"]
    assert (Path(row["folder"]) / "answer_first.md").exists()


def test_an_observation_with_one_value_throughout_has_nothing_to_measure(tmp_path, monkeypatch):
    """Most blocks giving one value in every arrangement read "nothing to measure", not a tested null."""
    e = _engine(tmp_path)
    flat = [{"block": f"b{i}", "real": 0.0, "controls": [0.0] * 4} for i in range(9)]
    some = [{"block": "b9", "real": 1.0, "controls": [0.0, 0.5, 0.0, 0.0]}]
    monkeypatch.setattr(e, "_ledger", lambda *a, **k: None)
    monkeypatch.setattr(e, "_blocks_cached", lambda *a: (flat + some, 10))
    out = e.observation_stage("clean", tmp_path, "h", {}, [], 1)
    assert out["flat_blocks"] == 9 and out["nothing_to_measure"]
    monkeypatch.setattr(e, "_blocks_cached", lambda *a: (some * 6 + flat[:4], 10))
    assert not e.observation_stage("clean", tmp_path, "h", {}, [], 1)["nothing_to_measure"]


def test_an_observation_differs_only_when_every_required_class_does(tmp_path):
    """A difference in one of two required classes is "differs in X only", never "real differs from controls"."""
    def st(differs, flat=False):
        return {"differs": differs, "nothing_to_measure": flat}
    both = _engine(tmp_path, REQUIRED=("quiet", "noisy")).observation_outcome
    assert both({"quiet": st(True), "noisy": st(False)}) == "differs in quiet only"
    assert both({"quiet": st(False), "noisy": st(True)}) == "differs in noisy only"
    assert both({"quiet": st(True), "noisy": st(True)}) == "real differs from controls"
    assert both({"quiet": st(False), "noisy": st(False)}) == "no difference from controls"
    assert both({"quiet": st(False, True), "noisy": st(False, True)}) == "nothing to measure"
    assert both({"quiet": st(False, True), "noisy": st(True)}) == "differs in noisy only"
    with pytest.raises(engine.Failed, match="no noisy blocks"):
        both({"quiet": st(True)})
    one = _engine(tmp_path, REQUIRED=("quiet",)).observation_outcome      # a class not required doesn't count
    assert one({"quiet": st(True), "noisy": st(False)}) == "real differs from controls"
    assert one({"quiet": st(False), "noisy": st(True)}) == "no difference from controls"


def test_a_search_counts_every_block_beyond_the_leads_it_keeps(tmp_path, monkeypatch):
    """Past MAX_LEADS the search still gives each block's count and its best lead."""
    e = _engine(tmp_path)
    monkeypatch.setattr(engine, "MAX_LEADS", 3)

    class W:
        def __init__(self, b):
            self.b = b

        def ask(self, op):
            return {"detections": [{"score": 10.0 + i + (5 if self.b.endswith("1") else 0)} for i in range(4)]}

        def close(self):
            pass
    monkeypatch.setattr(e, "worker", lambda src, b: W(str(b)))
    monkeypatch.setattr(e, "_ledger", lambda *a, **k: None)
    monkeypatch.setattr(e, "ask_question", lambda *a, **k: None)
    c = e.d.CLASSES[0]
    monkeypatch.setattr(e.d, "blocks_of", lambda cls: ["blk0", "blk1"] if cls == c else [])
    out = e.search("h", {"detector": ""}, {c: 5.0}, workers=1)
    assert out["n_leads"] == 8 and len(out["leads"]) == 3
    assert out["by_block"]["blk0"]["count"] == 4 and out["by_block"]["blk0"]["best"]["score"] == 13.0
    assert out["by_block"]["blk1"]["best"]["score"] == 18.0


def test_copied_control_runs_are_counted_and_recorded(tmp_path):
    """A control run repeating an earlier one of its block (non-empty) is counted, for detector and baseline apart."""
    done = [{"controls": [3, 3, 1], "control_scores": [[3, 2], [3, 2], [1]],
             "baseline_controls": [1, 2], "baseline_control_scores": [[1], [2]]},
            {"controls": [0, 0], "control_scores": [[], []]}]
    kept, copies = engine.once_each(done)
    assert copies == {"detector": 1, "baseline": 0}
    assert kept[0]["control_scores"] == [[3, 2], [1]] and kept[0]["controls"] == [3, 1]
    r = _engine(tmp_path, TEST_BLOCKS=2).test(_hyp(tmp_path, "single"))
    assert "copied_control_runs" in r["stages"]["quiet"]


def test_every_viewpoint_and_assumption_pair_comes_round(tmp_path):
    """Every (viewpoint, assumption) pair is reached within V * A cells, lists sharing a factor included; below
    lcm(V, A) the assumption is cell % A, as it was."""
    for v, a in ((16, 12), (13, 9), (11, 8), (12, 12), (6, 4), (20, 15), (3, 1)):
        pairs = {(c % v, engine.assumption_index(c, v, a)) for c in range(v * a)}
        assert len(pairs) == v * a, (v, a)
        assert all(engine.assumption_index(c, v, a) == c % a for c in range(math.lcm(v, a)))
    e = _engine(tmp_path)
    p = e.plan_request(1, rows=[])
    assert p["assumption"] == e.d.ASSUMPTIONS[0] and p["viewpoint"] == e.d.VIEWPOINTS[0]


def test_an_answer_whose_fences_name_no_role_is_read_in_the_records_order():
    """Models often fence code as plain ```python: the blocks are then taken in the record's order (the guard
    still refuses a signal with no plant or a detector with no detect); a block naming its role wins; a count
    that does not match is refused, saying what was found."""
    head = '```json\n{"record": "recovery", "name": "n", "idea": "i"}\n```\n\n'
    sig, det = "def plant(view, strength, rng):\n    return view, []\n", "def detect(view):\n    return []\n"
    plain = head + f"```python\n{sig}```\n\n```python\n{det}```\n"
    _, files = engine.extract(plain, engine.RECORDS)
    assert files == {"signal": sig, "detector": det}
    named = head + f"```python detector\n{det}```\n\n```python\n{sig}```\n"
    assert engine.extract(named, engine.RECORDS)[1] == {"signal": sig, "detector": det}
    three = head + f"```python\n{sig}```\n```python\n{det}```\n```python\nx = 1\n```\n"
    assert "3 without a role named, for 2 roles" in engine.extract(three, engine.RECORDS)


def test_the_answer_format_shows_the_fence_and_calls_run_in_safe_mode(tmp_path, monkeypatch):
    """The request shows the fence line itself; every claude -p call runs with --safe-mode, so no CLAUDE.md,
    plugin, hook or output style of the machine reaches the answer."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    assert "```python signal\n...\n```\n\n```python detector\n...\n```" in e.answer_format()
    seen = []

    def fake(cmd, **k):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout='{"type": "result", "result": "ok"}\n', stderr="")
    monkeypatch.setattr(models.subprocess, "run", fake)
    monkeypatch.setattr(models, "BLANK", tmp_path / "blank")
    try:
        models._claude_once("hi", "p", "claude-haiku-5-5", "", None)
    except Exception:
        pass
    assert seen and "--safe-mode" in seen[0]


def test_a_saved_answer_is_taken_in_again_without_asking(tmp_path, monkeypatch):
    """retake: an answer the engine could not read is read again from its folder and tested, with the request
    and metadata it was given; one that was read and tested is not taken again."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    answer = _answer("nothing").replace("```python signal", "```python").replace("```python detector", "```python")
    real = engine.extract
    monkeypatch.setattr(engine, "extract", lambda *a: "a recovery needs a ```python signal block")
    meta = {"kind": "new", "proposer": "claude-opus-5-5", "cell": 0}
    first = e.take(answer, "x0001_new", meta, request="the request")
    assert first["outcome"] == "failed" and first["failed_stage"] == "answer"
    monkeypatch.setattr(engine, "extract", real)
    again = e.retake("x0001_new")
    assert again["outcome"] == "no gap" and again["idea"]["proposer"] == "claude-opus-5-5"
    assert again["idea"]["retaken"]
    assert {r["id"]: r for r in e.register()}["x0001_new"]["outcome"] == "no gap"
    with pytest.raises(engine.Failed, match="only an answer"):
        e.retake("x0001_new")
    with pytest.raises(engine.Failed, match="no saved answer"):
        e.retake("x0009_new")


@SANDBOXED
def test_a_retaken_answer_is_owed_its_lessons_and_a_live_run_asks_them(tmp_path, monkeypatch):
    """An answer taken in again by retake never had its lessons asked: the register says what is owed, and the
    next live run asks for it (the proposer's lessons; a critic only on a critic's turn) before anything new."""
    e = _engine(tmp_path, SANDBOX="unshare", TEST_BLOCKS=2)
    real = engine.extract
    monkeypatch.setattr(engine, "extract", lambda *a: "unreadable")
    e.take(_answer("nothing"), "x0001_new", {"kind": "new", "proposer": "claude-opus-5-5", "cell": 0},
           request="the request")
    monkeypatch.setattr(engine, "extract", real)
    e.retake("x0001_new")
    row = {r["id"]: r for r in e.register()}["x0001_new"]
    assert row["follow_up_owed"] == ["lessons"]
    assert "Follow-up not yet asked: lessons" in engine.register_text([row])
    asked = []

    def ask(text, model, tools):
        asked.append(model)
        r = {r["id"]: r for r in e.register()}["x0001_new"]
        return "```json\n" + json.dumps({"outcome": r["outcome"], "gap": r["measures"].get("gap", []),
                                         "lessons": "l"}) + "\n```"
    e.run(0, live=True, ask=ask)
    assert asked == ["claude-opus-5-5"]
    row = {r["id"]: r for r in e.register()}["x0001_new"]
    assert "follow_up_owed" not in row and row["notes"]["numbers_match"] is True
    assert engine.owed_follow_up({"id": "x0004_new", "outcome": "failed", "idea": {"proposer": "claude-opus-5-5"}}) \
        == ["critic"]
    assert engine.owed_follow_up({"id": "seed_x", "outcome": "no gap", "idea": {}}) == []
    told = {"id": "x0001_new", "outcome": "no gap", "idea": {"proposer": "claude-opus-5-5"}}
    unread = {"lessons": None, "numbers_match": False, "numbers_mismatch": "no JSON"}
    assert engine.owed_follow_up(dict(told, notes=unread)) == []
    assert engine.owed_follow_up(dict(told, notes=dict(unread, numbers_mismatch="withdrawn: cut off"))) == ["lessons"]


def test_each_trial_keeps_what_was_planted(tmp_path):
    """A stored trial keeps each item's truth as the adapter gave it, so where an idea planted can be checked
    afterwards without running its code."""
    e = _engine(tmp_path, TEST_BLOCKS=2)
    folder = _hyp(tmp_path, "drift")
    e.test(folder, search=False)
    stored = [json.loads(p.read_text(encoding="utf-8")) for p in (folder / "stages").rglob("*.json")]
    items = [it for s in stored for t in s["result"].get("trials_by", {}).values() for it in t["items"]]
    assert items and all("truth" in it and it["truth"] is not None for it in items)


def _children(pid):
    """The processes whose parent is pid, read from every process's stat (the kernel's own children lists are not
    built on every kernel)."""
    out = []
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                stat = (d / "stat").read_text()
            except OSError:
                continue
            if int(stat[stat.rindex(")") + 2:].split()[1]) == pid:
                out.append(int(d.name))
    return out


@SANDBOXED
def test_a_worker_dies_with_its_engine(tmp_path):
    """An engine stopped by SIGTERM (as cj stops a job) while its worker is busy in a call leaves no worker
    behind: the sandbox's first process, which ignores SIGTERM as a namespace's init does, is killed with it."""
    dom = _domain(tmp_path, SANDBOX="unshare", TEST_BLOCKS=2, CALL_S=600)
    script = tmp_path / "hold.py"
    busy = "def detect(view):\\n    x = 0\\n    while x >= 0:\\n        x += 1\\n    return []\\n"
    script.write_text(
        "import sys, threading, time\n"
        f"sys.path.insert(0, {str(HERE)!r})\n"
        "import engine\n"
        f"e = engine.Engine({str(dom)!r}, say=lambda *a, **k: None)\n"
        f"w = e.worker({{'detector': '{busy}'}}, e.d.blocks_of('quiet')[0])\n"
        "threading.Thread(target=lambda: w.ask({'op': 'detect'}), daemon=True).start()\n"
        "time.sleep(3)\n"
        "print(w.p.pid, flush=True)\n"
        "time.sleep(600)\n", encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, text=True)
    try:
        top = int(p.stdout.readline())
        tree, todo = [top], [top]
        while todo:
            got = _children(todo.pop())
            tree += got
            todo += got
        assert len(tree) >= 3                                    # setpriv's unshare, the worker, its judge
        p.send_signal(signal.SIGTERM)
        p.wait(timeout=30)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and any(Path(f"/proc/{x}").exists() for x in tree):
            time.sleep(0.2)
        left = [x for x in tree if Path(f"/proc/{x}").exists()
                and "zombie" not in Path(f"/proc/{x}/status").read_text().lower()]
        assert left == [], left
    finally:
        p.kill()


def test_a_raised_weekly_stop_lasts_until_the_week_resets(tmp_path, monkeypatch):
    """The operator can raise the stop for the rest of one week; at the reset WEEKLY_STOP holds again. A stop under the
    default or at 100% is refused, and so is one set before the week's reset is known."""
    monkeypatch.setattr(models, "STATE", tmp_path)
    monkeypatch.setattr(models, "STOP_FILE", tmp_path / "weekly-stop.json")
    monkeypatch.setattr(models, "CALLS", tmp_path / "calls.jsonl")
    with pytest.raises(models.Refused, match="no reading"):
        models.raise_stop(0.9)
    reset = time.time() + 3600
    (tmp_path / "calls.jsonl").write_text(json.dumps({"generator": "claude", "seven_day":
                                                      {"utilization": 0.8, "resetsAt": reset}}) + "\n")
    assert models.weekly_stop() == 0.75
    with pytest.raises(models.Refused, match="80% used"):
        models.weekly_ok()
    for bad in (0.5, 1.0):
        with pytest.raises(ValueError):
            models.raise_stop(bad)
    assert models.raise_stop(0.9) == reset
    assert models.weekly_stop() == 0.9
    models.weekly_ok()                                            # 80% is under 90%
    assert models.weekly_stop(now=reset + 1) == 0.75              # the week has reset


def test_the_threshold_in_use_is_the_stricter_half_under_block_and_crossed_splits():
    """With the blocks in a fixed order the even half alone set every hypothesis's threshold, leaving the same blocks
    out (28 Dec 2026). Under block and crossed the stricter of the two halves' is used; the arrangement split, whose
    halves both cover every block, keeps its own."""
    done = [{"controls": [1.0, 1.2]}, {"controls": [5.0, 6.0]}, {"controls": [1.1, 0.9]}, {"controls": [4.0, 7.0]}]
    t_even = stats.threshold([1.0, 1.2, 1.1, 0.9], 0.25)
    for split, want in (("crossed", stats.threshold([5.0, 6.0, 4.0, 7.0], 0.25)),
                        ("block", stats.threshold([5.0, 6.0, 4.0, 7.0], 0.25)), ("arrangement", t_even)):
        dom = types.SimpleNamespace(d=types.SimpleNamespace(CONTROL_SPLIT=split))
        assert engine.Engine.stricter_half(dom, done, "controls", t_even, 0.25) == want
    dom = types.SimpleNamespace(d=types.SimpleNamespace(CONTROL_SPLIT="crossed"))
    easy_odd = [{"controls": [5.0]}, {"controls": [1.0]}]
    assert engine.Engine.stricter_half(dom, easy_odd, "controls", 5.0, 0.25) == 5.0


def test_a_call_refused_before_any_work_does_not_stop_every_later_call(tmp_path, monkeypatch):
    """A claude call that failed with no reading and no cost (a sign-in that had expired, 27 Dec 2026) is skipped by
    the weekly check, old rows without the "failed" field included; a call that cost something and brought no reading
    still refuses, since then the stop cannot be kept."""
    monkeypatch.setattr(models, "STATE", tmp_path)
    monkeypatch.setattr(models, "STOP_FILE", tmp_path / "weekly-stop.json")
    monkeypatch.setattr(models, "CALLS", tmp_path / "calls.jsonl")
    reading = {"generator": "claude", "cost_usd": 0.05, "seven_day": {"utilization": 0.4, "resetsAt": time.time() + 3600}}
    old_failed = {"generator": "claude", "cost_usd": 0, "chars_out": 202, "seven_day": None, "windows": {}}
    new_failed = {"generator": "claude", "cost_usd": None, "seven_day": None, "windows": {}, "failed": True}
    unread = {"generator": "claude", "cost_usd": 0.3, "seven_day": None, "windows": {}, "failed": False}
    def log(*rows):
        (tmp_path / "calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    log(reading, old_failed, new_failed)
    models.weekly_ok()
    log(reading, unread, old_failed)
    with pytest.raises(models.Refused, match="cannot be kept"):
        models.weekly_ok()


def test_a_paused_project_makes_no_model_call_until_the_pause_is_lifted(tmp_path, monkeypatch):
    """The hub's pause stops a project's research calls, `claude -p` and API alike, before anything is sent; "*"
    pauses every project; names compare without case; lifting it lets calls go again."""
    monkeypatch.setattr(models, "STATE", tmp_path)
    monkeypatch.setattr(models, "LOCK", tmp_path / "lock.d")
    monkeypatch.setattr(models, "QUEUE", tmp_path / "queue.d")
    monkeypatch.setattr(models, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(models, "PAUSE_FILE", tmp_path / "pause.json")
    sent = []
    monkeypatch.setattr(models, "_claude_once", lambda text, *a: sent.append(text) or "answer")
    assert models.paused("alpha") is None
    assert models.call_claude("one", "alpha") == "answer"
    assert models.set_pause(["Alpha"], why="the week's share is spent", by="hub") == ["Alpha"]
    with pytest.raises(models.Refused, match="research is paused .the week's share is spent"):
        models.call_claude("two", "alpha")
    with pytest.raises(models.Refused, match="paused"):
        models.reserve("ALPHA", 0.01)
    assert models.call_claude("three", "beta") == "answer"        # another project is not paused
    models.set_pause(["*"], why="everything stops")
    with pytest.raises(models.Refused):
        models.call_claude("four", "beta")
    assert models.lift_pause(["*"]) == [] and not (tmp_path / "pause.json").exists()
    assert models.call_claude("five", "alpha") == "answer"
    assert sent == ["one", "three", "five"]
    models.set_pause(["alpha", "beta"])
    assert models.lift_pause(["BETA"]) == ["alpha"] and models.paused("beta") is None and models.paused("alpha")


# --- a project's feasibility check and its findings to replicate (Tradingbots docs/37, 14 Dec 2026) ----------

FEASIBLE_NO = '''
def feasible(engine, h):
    import json as _j
    with open(OUT / "feasible-asked.jsonl", "a", encoding="utf-8") as f:
        f.write(_j.dumps(sorted(h["sources"])) + "\\n")
    return "too few events a block to tell: about 3 expected, 200 needed"
'''


@SANDBOXED
def test_a_proposal_the_project_finds_infeasible_is_asked_again_and_not_counted(tmp_path):
    """feasible() refusing sends the proposal back once, told why; the second refusal is recorded at the stage
    "feasible", reaches no data, is not counted among tried, and may be retaken. The check is asked once per
    version of the code."""
    e = _engine(tmp_path, FEASIBLE_NO, SANDBOX="unshare", TEST_BLOCKS=2)
    asked = []

    def ask(text, model, tools):
        asked.append("not feasible: too few events" in text)
        return _answer("drift")
    e.run(1, live=True, ask=ask)
    assert asked[:2] == [False, True]
    row = next(r for r in e.register() if r["id"].startswith("x0001"))
    assert row["outcome"] == "failed" and row["failed_stage"] == "feasible" and "200 needed" in row["error"]
    assert "stages" not in row and row["idea"]["first_refused"].startswith("not feasible")
    assert e.tried(row["record"], "x9999")["kind"] == 1        # the refused one is not a try
    seen = (tmp_path / "out" / "feasible-asked.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(seen) == 1                                       # same code twice: asked once
    again = e.retake(row["id"])
    assert again["failed_stage"] == "feasible"


@SANDBOXED
def test_a_feasible_proposal_is_tested_as_before(tmp_path):
    e = _engine(tmp_path, "def feasible(engine, h):\n    return None\n", SANDBOX="unshare", TEST_BLOCKS=2)
    e.run(1, live=True, ask=lambda text, model, tools: _answer("drift"))
    row = next(r for r in e.register() if r["id"].startswith("x0001"))
    assert row.get("failed_stage") != "feasible" and row.get("stages")


REPLICATIONS = '''
def replications():
    return [{"rid": f"p{i}", "text": f"finding {i} as published.", "source": f"Author {i} (2020)"} for i in range(5)]
'''


def test_replication_cells_give_each_request_its_own_finding(tmp_path):
    """Each request of a replication cell gets a different finding, a later cell the ones left; the finding and its
    source are in the request. A project asking only for replications stops when none is left; one whose cycle has
    other kinds too gets an ordinary new request instead."""
    e = _engine(tmp_path, REPLICATIONS, KINDS=("replicate",))
    e.queue_domain_questions()
    p2 = 2 * len(e.d.PROPOSERS)
    got = [e.request(n) for n in range(1, 6)]
    reps = [m.get("question") for _, m in got]
    assert len(set(reps)) == 5 and all(m["kind"] == "replicate" for _, m in got)
    for text, m in got:
        i = m["question"].removeprefix("rep:p")
        assert f"finding {i} as published." in text and f"Author {i} (2020)" in text
    with pytest.raises(engine.Failed, match="no finding left"):
        e.request(6)
    mixed = _engine(tmp_path / "m", REPLICATIONS + "\ndef replications():\n    return [{'rid': 'only', 'text': 'x.'}]\n",
                    KINDS=("replicate", "new"))
    mixed.queue_domain_questions()
    kinds = [mixed.request(n)[1]["kind"] for n in range(1, p2 + 1)]
    assert kinds.count("replicate") == 1 and kinds.count("new") == p2 - 1


def test_a_project_may_show_every_request_the_register(tmp_path):
    e = _engine(tmp_path, MEMORY="register")
    assert all(e.request(n)[1]["saw_register"] for n in range(1, 2 * len(e.d.PROPOSERS) + 1))
    with pytest.raises(engine.Failed, match="MEMORY"):
        _engine(tmp_path / "b", MEMORY="sometimes")


def test_a_cycle_of_kinds_must_name_the_engines_kinds(tmp_path):
    with pytest.raises(engine.Failed, match="KINDS"):
        _engine(tmp_path, KINDS=("replicate", "guess"))


@SANDBOXED
def test_feasible_sees_which_finding_a_replication_answers(tmp_path):
    """The idea given to feasible() carries the request's kind and question (rep:RID), on the first ask too."""
    code = REPLICATIONS + """
def feasible(engine, h):
    import json as _j
    with open(OUT / "seen.jsonl", "a", encoding="utf-8") as f:
        f.write(_j.dumps([h["idea"].get("kind"), h["idea"].get("question")]) + "\\n")
    return None
"""
    e = _engine(tmp_path, code, SANDBOX="unshare", TEST_BLOCKS=2, KINDS=("replicate",))
    e.run(1, live=True, ask=lambda text, model, tools: _answer("drift"))
    seen = [json.loads(x) for x in (tmp_path / "out" / "seen.jsonl").read_text(encoding="utf-8").splitlines()]
    assert seen and all(k == "replicate" and q.startswith("rep:p") for k, q in seen)


def test_a_block_that_fails_to_load_is_tried_once_more(tmp_path, monkeypatch):
    """A read that fails in passing (SignalSearchYoke, 17 and 20 Dec 2026: a whole file read short under load) costs
    a few more starts of the worker, not the stage; a block that never loads still stops it."""
    flag = tmp_path / "failed_once"
    code = (f"FLAG = {str(flag)!r}\n")
    e = _engine(tmp_path, code, TEST_BLOCKS=2)
    monkeypatch.setattr(engine, "LOAD_RETRY_S", (0, 0, 0))
    adapter = Path(e.d.ADAPTER).read_text(encoding="utf-8")
    flaky = tmp_path / "flaky_adapter.py"
    flaky.write_text(adapter.replace("def load(block):", "def load(block):\n    import os\n"
                                     f"    if not os.path.exists({str(flag)!r}):\n"
                                     f"        open({str(flag)!r}, 'w').close()\n"
                                     "        raise ValueError('could only read 992 elements')\n"
                                     "    return _load(block)\n\n\ndef _load(block):", 1), encoding="utf-8")
    e.d.mod.ADAPTER = flaky
    r = e.test(_hyp(tmp_path, "drift"))
    assert flag.exists() and "quiet" in r["stages"], r.get("outcome")
    always = tmp_path / "broken_adapter.py"
    always.write_text(adapter.replace("def load(block):", "def load(block):\n    raise ValueError('short read')\n\n\n"
                                      "def _unused(block):", 1), encoding="utf-8")
    e.d.mod.ADAPTER = always
    with pytest.raises(engine.LoadFailed, match="short read"):
        e.worker({"detector": ""}, e.d.blocks_of("quiet")[0])


def test_a_timeout_on_a_busy_computer_runs_the_block_once_more(tmp_path, monkeypatch):
    """Over its wall time on under half its CPU time is the computer's load, not the code (SungrazerYoke, 20 Dec
    2026): the block is run once more; over its time on its full CPU time stays a failure."""
    w = engine.Worker.__new__(engine.Worker)
    w.op_s, w.call_s = 10, 300
    w._send = lambda req: None
    w._read = lambda t: {"error": "detect: over its time (300 s)", "cost": {"detect": {"cpu_s": 40.0}}}
    with pytest.raises(engine.Contended):
        w.ask({"op": "detect"})
    w._read = lambda t: {"error": "detect: over its time (300 s)", "cost": {"detect": {"cpu_s": 299.0}}}
    with pytest.raises(engine.Failed) as got:
        w.ask({"op": "detect"})
    assert not isinstance(got.value, engine.Contended)
    e = _engine(tmp_path, TEST_BLOCKS=2)
    monkeypatch.setattr(engine, "CONTENDED_WAIT_S", 0)
    real, tries = e.block_tests, []

    def busy_once(src, hid, b, idxs=None, have=None):
        tries.append(b)
        if len(tries) == 1:
            raise engine.Contended("detect: over its time (300 s), using 40.0 s of CPU")
        return real(src, hid, b, idxs, have)
    e.block_tests = busy_once
    r = e.test(_hyp(tmp_path, "drift"))
    # blocks run in parallel (WORKERS), so another block's first try may come between the busy block's two
    assert "quiet" in r["stages"] and tries.count(tries[0]) == 2, (r.get("outcome"), tries)


def test_a_block_read_that_fails_in_passing_is_hashed_again(tmp_path, monkeypatch):
    """SignalSearchYoke, 21 Dec 2026: ENOMEM hashing a block on WSL's C: mount under memory pressure. The read is
    tried again and gives the same fingerprint; any other error still stops it."""
    import builtins, errno
    f = tmp_path / "block.bin"
    f.write_bytes(b"x" * 3_000_000)
    want = engine.file_fingerprint(f)
    engine._HASHED.clear()
    monkeypatch.setattr(engine, "LOAD_RETRY_S", (0, 0, 0))
    real, fails = builtins.open, []

    def flaky(path, *a, **k):
        if str(path) == str(f) and len(fails) < 2:
            fails.append(1)
            raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return real(path, *a, **k)
    monkeypatch.setattr(builtins, "open", flaky)
    assert engine.file_fingerprint(f) == want and len(fails) == 2
    engine._HASHED.clear()
    monkeypatch.setattr(builtins, "open", lambda *a, **k: (_ for _ in ()).throw(PermissionError(errno.EACCES, "no")))
    with pytest.raises(PermissionError):
        engine.file_fingerprint(f)


def test_the_example_adapter_gives_every_arrangement_the_same_kind_of_array():
    """A detector must not tell the true arrangement from a control by anything but the data: the worker makes the
    plain arrays read-only, so a view that hands back the original for the true arrangement alone leaks it through
    `flags.writeable` (and through identity). The example gives a fresh array to every arrangement."""
    import importlib.util
    import numpy as np
    spec = importlib.util.spec_from_file_location("example_adapter", HERE / "example" / "adapter.py")
    ad = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ad)
    plain = np.arange(12.0).reshape(4, 3)
    plain.setflags(write=False)
    true = ad.view(None, [plain], None)["readings"]
    control = ad.view(None, [plain], (1, 0, 3, 2))["readings"]
    assert true is not plain
    assert true.flags.writeable == control.flags.writeable
    assert true.dtype == control.dtype and true.shape == control.shape
