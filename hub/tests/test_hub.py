"""The hub, offline: no session is listed, no model asked, no message sent. claude-link is replaced by a stub."""
import json
import sys
import time
from pathlib import Path

import pytest

HUB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUB))
import hub      # noqa: E402
import report   # noqa: E402

models = hub.models


@pytest.fixture
def setup(tmp_path, monkeypatch):
    for name, value in (("STATE", tmp_path), ("LOCK", tmp_path / "lock.d"), ("CALLS", tmp_path / "calls.jsonl"),
                        ("PAUSE_FILE", tmp_path / "pause.json"), ("STOP_FILE", tmp_path / "stop.json")):
        monkeypatch.setattr(models, name, value)
    proj = tmp_path / "alpha"
    (proj / "out").mkdir(parents=True)
    now = time.time()
    utc = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))     # noqa: E731
    rows = [{"utc": utc(now - 3 * 86400), "id": "x0001_new", "outcome": "no gap", "idea": {"name": "first"}},
            {"utc": utc(now - 3600), "id": "x0002_new", "outcome": "gap, leads (exploratory)", "idea": {"name": "b"}},
            {"utc": utc(now - 60), "update_of": "x0001_new"},                      # an update row has no id
            {"utc": utc(now - 30), "id": "x0001_new", "outcome": "gap, but its false rate failed in quiet"}]
    (proj / "out" / "register.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "calls.jsonl").write_text(json.dumps(
        {"utc": utc(now - 600), "project": "Alpha", "generator": "claude", "chars_in": 10, "cost_usd": 0.5,
         "seven_day": {"utilization": 0.4, "resetsAt": now + 3 * 86400}}) + "\n")
    sent = []
    stub = tmp_path / "link"
    (tmp_path / "found.json").write_text(json.dumps([{"pid": 7, "name": "alpha-research", "cwd": str(proj),
                                                       "status": "idle"}]))
    stub.write_text(f'#!/bin/sh\nif [ "$1" = list ]; then cat {tmp_path}/found.json; '
                    f'else echo "$@" >> {tmp_path}/sent; fi\n')
    stub.chmod(0o755)
    cfg = tmp_path / "hub.json"
    cfg.write_text(json.dumps({"title": "Test hub", "operator": "Alex", "link": str(stub),
                               "projects": [{"name": "alpha", "checkout": str(proj), "where": "wsl",
                                             "register": "out/register.jsonl"}]}))
    monkeypatch.setattr(hub, "jobs_of", lambda p: [{"name": "cell-1", "phase": "running", "last_line": "block 3"}])
    return tmp_path, cfg, sent


def test_stop_pauses_model_calls_and_tells_the_session_and_go_lifts_it(setup):
    tmp, cfg, _ = setup
    hub.main(["--hub", str(cfg), "stop", "alpha", "--why", "the week's share is spent", "--says", "stop for today"])
    assert "the week's share is spent" in models.paused("ALPHA")
    with pytest.raises(models.Refused, match="paused"):
        models.reserve("alpha", 0.01)
    msg = (tmp / "sent").read_text()
    assert msg.startswith("send wsl 7 ") and 'Alex says: "stop for today"' in msg and "stop live research" in msg
    hub.main(["--hub", str(cfg), "go", "alpha"])
    assert models.paused("alpha") is None
    assert "go for live research on alpha" in (tmp / "sent").read_text()


def test_stop_all_pauses_every_project_and_go_for_one_cannot_lift_it(setup, capsys):
    tmp, cfg, _ = setup
    hub.main(["--hub", str(cfg), "stop", "all"])
    assert models.paused("anything")
    models_names = json.loads(models.PAUSE_FILE.read_text())["projects"]
    assert models_names == ["*"]


def test_a_project_with_two_sessions_and_no_session_name_gets_no_message(setup, capsys):
    tmp, cfg, _ = setup
    proj = tmp / "alpha"
    two = [{"pid": 1, "name": "a", "cwd": str(proj)}, {"pid": 2, "name": "b", "cwd": str(proj)}]
    p = json.loads(cfg.read_text())["projects"][0]
    assert hub.session_of(p, two) is None and "2 sessions" in capsys.readouterr().out
    assert hub.session_of({**p, "session": "b"}, two)["pid"] == 2


def test_the_report_and_digest_come_from_the_records(setup):
    tmp, cfg, _ = setup
    h = hub.load(cfg)
    data = hub.collect(h)
    (alpha,) = data["projects"]
    assert {r["id"]: r["outcome"] for r in alpha["rows"]} == {
        "x0001_new": "gap, but its false rate failed in quiet", "x0002_new": "gap, leads (exploratory)"}
    assert data["week"]["used"] == 0.4 and data["week_calls_total"] == 1
    page = report.page(data)
    assert page.startswith("<!DOCTYPE html>") and "Test hub" in page and "x0002_new" in page
    assert "http" not in page.split("<body>")[1].replace("http-equiv", "")      # nothing fetched from outside
    text = hub.digest(h, data, time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 7200)))
    assert "2 results since the last alert" in text and "x0001_new" in text and "alpha: 1 running" in text


def test_an_alert_is_sent_only_with_send_and_marks_what_it_covered(setup, capsys):
    tmp, cfg, _ = setup
    h = json.loads(cfg.read_text())
    h["notify"] = ["sh", "-c", f"cat > {tmp}/notified"]
    cfg.write_text(json.dumps(h))
    hub.main(["--hub", str(cfg), "alert"])
    assert not (tmp / "notified").exists() and "not sent" in capsys.readouterr().out
    hub.main(["--hub", str(cfg), "alert", "--send"])
    assert "results since the last alert" in (tmp / "notified").read_text()
    assert (tmp / ".hub-alerted").exists()
    hub.main(["--hub", str(cfg), "alert"])
    assert "no new results since the last alert" in capsys.readouterr().out


def test_outcomes_fall_into_the_groups_the_report_shows():
    cases = {"failed: its code raised": "failed", "screened out: too few": "screened",
             "gap, leads (exploratory)": "leads", "gap, awaiting an independent version": "open",
             "gap, but no gap on the project's reference signal": "later", "no gap": "nogap"}
    assert {k: report.group(k) for k in cases} == cases


def test_the_digest_counts_stalled_and_blocked_jobs_first(setup, monkeypatch):
    tmp, cfg, _ = setup
    monkeypatch.setattr(hub, "jobs_of", lambda p: [{"name": "a", "phase": "running"}, {"name": "b", "phase": "stalled"},
                                                    {"name": "c", "phase": "blocked"}, {"name": "d", "phase": "stalled"}])
    h = hub.load(cfg)
    assert "alpha: 2 stalled (no output lately: may still be working), 1 blocked, 1 running" in hub.digest(h, hub.collect(h), "")


def test_an_unreadable_pause_file_stops_calls_rather_than_letting_them_go(setup):
    models.PAUSE_FILE.write_text("{half a file")
    assert "cannot be read" in models.paused("alpha")
    with pytest.raises(models.Refused):
        models.reserve("alpha", 0.01)


def test_a_session_name_chooses_only_among_sessions_in_the_projects_folder(setup):
    tmp, cfg, _ = setup
    p = {**json.loads(cfg.read_text())["projects"][0], "session": "alpha-"}
    elsewhere = [{"pid": 9, "name": "alpha-research", "cwd": "/somewhere/else"}]
    assert hub.sessions_of(p, elsewhere) == []
