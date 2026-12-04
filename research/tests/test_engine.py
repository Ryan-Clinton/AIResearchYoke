"""The engine's tests: its statistics, guard and bookkeeping alone, then the example domain end to end in a real
worker (no network, no model; the sandboxed run is skipped where user namespaces are not allowed)."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
EXAMPLE = HERE / "example" / "domain.py"

import engine  # noqa: E402
import guard  # noqa: E402
import stats  # noqa: E402


# --- statistics -------------------------------------------------------------------

def test_poisson_upper_and_runs_needed():
    assert stats.poisson_upper(0) == pytest.approx(2.9957, abs=1e-3)
    assert stats.poisson_upper(1) == pytest.approx(4.7439, abs=1e-3)
    assert stats.runs_needed(0.1) == 30         # zero in ten runs bounds the rate at 0.30, not 0.1


def test_threshold_allows_the_rate_and_no_more():
    scores = [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
    t = stats.threshold(scores, 0.1)
    assert t == 8 and stats.over(scores, t) == 1
    assert stats.threshold([None, None], 0.1) == -math.inf
    assert stats.threshold([1.0, None], 0.0) == 1.0


def test_false_rate_is_measured_on_runs_that_did_not_set_it():
    fr = stats.false_rate(held_out=[0.0] * 30, calibration=[5.0, 1.0], thr=1.0, rate=0.1)
    assert fr["held_out_over"] == 0 and fr["calibration_over"] == 1
    assert fr["per_run_upper95"] <= 0.1 and fr["shown"]
    assert not stats.false_rate([0.0] * 10, [], 1.0, 0.1)["shown"]


def test_interval():
    mean, ci = stats.interval([1.0, 2.0, 3.0])
    assert mean == 2.0 and ci[0] <= 2.0 <= ci[1]
    assert stats.interval([1.0]) == (1.0, None)


# --- the guard ------------------------------------------------------------------------

def test_guard():
    ok = "import numpy as np\n\ndef detect(view):\n    return []\n"
    assert guard.guard(ok, "detect") == []
    assert "import os" in guard.guard("import os\ndef detect(v): pass", "detect")
    assert "uses open" in guard.guard("def detect(v): open('x')", "detect")
    assert "defines no plant" in guard.guard("def detect(v): pass", "plant")
    assert any("reaches" in p for p in guard.guard("def detect(v): return v.__class__", "detect"))
    assert any("file access" in p for p in guard.guard("import numpy as np\ndef detect(v): np.load('x')", "detect"))
    assert guard.guard("import mymod\ndef detect(v): pass", "detect", {"mymod"}) == []
    assert "reaches ctypes" in guard.guard("import numpy as np\ndef detect(v): np.ctypeslib.ctypes", "detect")


# --- bookkeeping ----------------------------------------------------------------------

def test_wsl_path():
    assert engine.wsl_path(r"D:\Projects\SSY\tools") == "/mnt/d/Projects/SSY/tools"
    assert engine.wsl_path(r"\\wsl.localhost\Ubuntu-26.04\home\facepipe\common") == "/home/facepipe/common"
    assert engine.wsl_path("/home/x") == "/home/x"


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
    assert not engine.check_lessons(row, '```json\n{"outcome": "no gap", "gap": ["a"], "lessons": "x"}\n```')[1]
    assert engine.parse_critic('```json\n{"plausibility": 4, "prior_art": "close"}\n```')["plausibility"] == 4
    assert engine.parse_critic('```json\n{"plausibility": 9}\n```') == {}


def _domain(tmp_path, **over):
    """A copy of the example domain with its OUT in tmp_path and any settings replaced."""
    text = EXAMPLE.read_text(encoding="utf-8")
    text = text.replace('HERE = Path(__file__).resolve().parent', f'HERE = Path({str(EXAMPLE.parent)!r})')
    text = text.replace('OUT = Path(os.environ.get("RESEARCH_EXAMPLE_OUT", HERE.parents[1] / ".cache" / "research-example"))',
                        f'OUT = Path({str(tmp_path / "out")!r})')
    for k, v in over.items():
        text += f"\n{k} = {v!r}\n"
    p = tmp_path / "domain.py"
    p.write_text(text, encoding="utf-8")
    return p


def test_domain_checks(tmp_path):
    with pytest.raises(engine.Failed, match="REQUIRED names classes"):
        engine.Domain(_domain(tmp_path, REQUIRED=("busy",)))
    with pytest.raises(engine.Failed, match="SEARCH"):
        engine.Domain(_domain(tmp_path, SEARCH="everything"))
    d = engine.Domain(_domain(tmp_path))
    assert d.required == ("quiet",) and d.RATE == 0.1           # its own setting, and the engine's default
    assert not any(d.held_out(b) for b in d.blocks_of("quiet"))


def test_held_out_blocks_are_refused(tmp_path):
    p = _domain(tmp_path)
    p.write_text(p.read_text(encoding="utf-8").replace("if k not in HELD_OUT.get(cls, ())", "if True"),
                 encoding="utf-8")
    with pytest.raises(engine.Failed, match="held-out"):
        engine.Domain(p).blocks_of("quiet")


def test_rotation_alternates_memory(tmp_path):
    e = engine.Engine(_domain(tmp_path), say=lambda *a, **k: None)
    plans = [e.plan_request(n, rows=[]) for n in range(8)]
    assert [p[4] for p in plans] == [True, False] * 4            # with and without the register, in turn
    assert {p[0] for p in plans} == {"new"}                       # nothing to mutate, combine, revisit or explain yet
    text, meta = e.request(2, rows=[])
    assert "From other projects" in text and meta["saw_register"]
    assert "From other projects" not in e.request(3, rows=[])[0]


def test_shared_findings_are_words_only(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "FINDINGS", tmp_path / "findings.jsonl")
    e = engine.Engine(_domain(tmp_path, SHARE=True), say=lambda *a, **k: None)
    row = {"id": "h1", "record": "recovery", "outcome": "gap, leads (exploratory)", "idea": {"name": "n", "idea": "i"},
           "measures": {"gap": [5.0]}, "stages": {"search": {"leads": [{"block": "secret/00", "score": 9}]}}}
    e.share(row)
    got = json.loads((tmp_path / "findings.jsonl").read_text(encoding="utf-8"))
    assert "stages" not in got and "secret" not in json.dumps(got)
    assert e.others_text() == "(none yet)"                        # its own project's are not offered back to it
    other = engine.Engine(_domain(tmp_path, SHARE=True, NAME="other"), say=lambda *a, **k: None)
    assert "example h1" in other.others_text()


# --- the example end to end ---------------------------------------------------------------

def _unshare_ok():
    try:
        return subprocess.run(["unshare", "--user", "--map-root-user", "--net", "--mount", "--pid", "--fork",
                               "--mount-proc", "true"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@pytest.fixture(scope="module", params=["none", "unshare"])
def seeded(request, tmp_path_factory):
    if request.param == "unshare" and not _unshare_ok():
        pytest.skip("user namespaces are not allowed here")
    tmp = tmp_path_factory.mktemp(f"example-{request.param}")
    e = engine.Engine(_domain(tmp, SANDBOX=request.param), say=lambda *a, **k: None)
    e.seed()
    return e, {r["id"]: r for r in e.register()}


def test_example_controls_show_no_gap(seeded):
    _, rows = seeded
    assert rows["seed_nothing"]["outcome"] == "no gap"
    assert rows["seed_single"]["outcome"] == "no gap"             # what the method already finds


def test_example_mover_found_and_confirmed(seeded):
    e, rows = seeded
    r = rows["seed_drift"]
    assert r["measures"]["gap"] and r["measures"]["independent_gap"], r["outcome"]
    assert r["outcome"].startswith("gap, ")
    assert r["stages"]["quiet"]["false_rate"]["held_out_runs"] == 12
    assert "held_out" not in json.dumps(r["stages"]["search"]["thresholds"])
    ledger = (e.LEDGER).read_text(encoding="utf-8")
    assert "quiet/07" not in ledger                                   # the held-out block never used
    first = json.loads(ledger.splitlines()[0])
    assert first["code"]["adapter"] and "common" in first


def test_stages_are_reused(seeded, tmp_path):
    e, rows = seeded
    folder = Path(rows["seed_single"]["folder"])
    again = e.test(folder)                                            # same code and blocks: stored stages reused
    assert again["stages"]["quiet"]["by_strength"] == rows["seed_single"]["stages"]["quiet"]["by_strength"]


def test_required_noisy_gate(tmp_path):
    """A project can require the noisy class too: the control that shows no gap anywhere stops at the first."""
    e = engine.Engine(_domain(tmp_path, SANDBOX="none", REQUIRED=("quiet", "noisy"), TEST_BLOCKS=3),
                      say=lambda *a, **k: None)
    folder = tmp_path / "h"
    shutil.copytree(EXAMPLE.parent / "seeds" / "single", folder)
    r = e.test(folder)
    assert r["outcome"] == "no gap" and "noisy" not in r["stages"]


def test_bad_code_fails_at_its_stage(tmp_path):
    e = engine.Engine(_domain(tmp_path, SANDBOX="none", TEST_BLOCKS=2), say=lambda *a, **k: None)
    folder = tmp_path / "bad"
    shutil.copytree(EXAMPLE.parent / "seeds" / "single", folder)
    (folder / "detector.py").write_text("def detect(view):\n    raise ValueError('broken')\n", encoding="utf-8")
    r = e.test(folder)
    assert r["outcome"] == "failed" and r["failed_stage"] == "quiet" and "broken" in r["error"]


def test_cli_help():
    got = subprocess.run([sys.executable, str(HERE / "engine.py"), "--help"], capture_output=True, text=True)
    assert got.returncode == 0 and "--domain" in got.stdout


def test_sandbox_hides_files(tmp_path):
    """Code that gets past the guard still sees no home folders, no drives and no environment in the sandbox (a
    new module cannot even be imported there)."""
    if not _unshare_ok():
        pytest.skip("user namespaces are not allowed here")
    e = engine.Engine(_domain(tmp_path, SANDBOX="unshare"), say=lambda *a, **k: None)
    snoop = ("import os\n\ndef detect(view):\n"
             "    return [{'score': float(len(os.listdir('/home')) + len(os.listdir('/mnt'))), 'env': float(len(os.environ))}]\n")
    w = e.worker({"detector": snoop}, e.d.blocks_of("quiet")[0])
    try:
        got = w.ask({"op": "detect"})["detections"][0]
    finally:
        w.close()
    assert got["score"] == 0.0 and got["env"] <= 2


def test_sandbox_mounts_cannot_be_undone(tmp_path):
    """Code that reaches libc (the guard bypassed: the sandbox must hold alone) cannot unmount what hides the files."""
    if not _unshare_ok():
        pytest.skip("user namespaces are not allowed here")
    e = engine.Engine(_domain(tmp_path, SANDBOX="unshare"), say=lambda *a, **k: None)
    escape = ("import os\nimport ctypes\n\ndef detect(view):\n    libc = ctypes.CDLL(None)\n"
              "    rc = libc.umount2(b'/home', 2)\n"
              "    return [{'score': float(len(os.listdir('/home'))), 'rc': float(rc)}]\n")
    w = e.worker({"detector": escape}, e.d.blocks_of("quiet")[0])
    try:
        got = w.ask({"op": "detect"})["detections"][0]
    finally:
        w.close()
    assert got["rc"] != 0 and got["score"] == 0.0
