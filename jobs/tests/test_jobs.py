"""cj's core promises, each test named for what it proves.

Run: python -m pytest jobs/tests   (or python3 -m pytest)
Every job runs in a throwaway project with a throwaway register (conftest.py); no network.
"""
import json
import os
import signal
import subprocess
import sys
import time

import pytest

from conftest import JOBS_DIR, JOBS_PY

PY = sys.executable


def script(cj, name, body, track=True):
    """A Python script in the test project, committed to git unless track is False."""
    path = cj.project / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    if track:
        subprocess.run(["git", "-C", str(cj.project), "add", name], check=True, env=cj.env)
        subprocess.run(["git", "-C", str(cj.project), "commit", "-q", "-m", name], check=True, env=cj.env)
    return path


# ---------------------------------------------------------------- isolation itself

def test_the_tests_use_a_throwaway_register_and_project_never_the_real_ones(cj):
    got = subprocess.run([PY, "-c", "import jobs; print(jobs.machine()); print(jobs.home()); print(jobs.machine_cores())"],
                         env=cj.env, cwd=cj.project, capture_output=True, text=True, check=True)
    machine, home, cores = got.stdout.split()
    assert machine == str(cj.machine)
    assert home == str(cj.project / ".jobs")
    if jobs_in_wsl():
        assert cores == "8"           # the cached count in the test's own HOME, so cmd.exe was never asked


def jobs_in_wsl():
    import jobs
    return jobs.in_wsl()


def test_the_cj_wrapper_runs_jobs_py(cj):
    got = subprocess.run([str(JOBS_DIR / "cj"), "--version"], env=cj.env, capture_output=True, text=True, check=True)
    assert got.stdout.startswith("common jobs core")


# ---------------------------------------------------------------- run, log, exit status, status --json

def test_run_starts_a_finite_job_in_the_background_and_records_its_log_and_success(cj):
    job = cj.run("hello", "sh", "-c", "echo first line; sleep 3; echo all done")
    assert cj.phase(job) in ("queued", "running")   # cj run returned while the command was still going
    cj.wait_for(job, "running")
    running = [j for j in cj.status()["jobs"] if j["id"] == job]
    assert running and running[0]["phase"] == "running"
    assert cj.wait_for(job, ("done", "failed")) == "done"
    assert cj.record(job)["exit_code"] == 0
    assert (cj.project / ".jobs" / job / "log.txt").read_text() == "first line\nall done\n"
    recent = {j["id"]: j for j in cj.status()["recent"]}
    assert recent[job]["phase"] == "done"
    assert recent[job]["last_line"] == "all done"
    assert "all done" in cj("tail", "hello").stdout


def test_a_command_that_exits_non_zero_is_recorded_as_failed_with_its_exit_code(cj):
    job = cj.run("broken", "sh", "-c", "echo trying; exit 3")
    assert cj.wait_for(job, ("done", "failed")) == "failed"
    assert cj.record(job)["exit_code"] == 3
    recent = {j["id"]: j for j in cj.status()["recent"]}
    assert recent[job]["phase"] == "failed"


def test_the_jobs_folder_is_kept_out_of_git(cj):
    cj.run("quiet", "true")
    exclude = (cj.project / ".git" / "info" / "exclude").read_text().splitlines()
    assert ".jobs/" in exclude


# ---------------------------------------------------------------- events and ack

def test_finished_and_failed_jobs_raise_events_that_ack_marks_dealt_with(cj):
    good = cj.run("good", "true")
    bad = cj.run("bad", "sh", "-c", "echo it broke; exit 2")
    cj.wait_for(good, "done")
    cj.wait_for(bad, "failed")
    events = {e["id"]: e for e in cj.status()["open_events"]}
    assert events[f"{good}:end"]["kind"] == "done"
    assert events[f"{bad}:end"]["kind"] == "failed"
    assert "exit 2" in events[f"{bad}:end"]["words"] and "it broke" in events[f"{bad}:end"]["words"]

    assert "1 event marked" in cj("ack", f"{bad}:end", "looked at the log").stdout
    still = {e["id"] for e in cj.status()["open_events"]}
    assert f"{bad}:end" not in still and f"{good}:end" in still
    acks = [json.loads(line) for line in (cj.project / ".jobs" / "acks.jsonl").read_text().splitlines()]
    assert acks[-1]["event"] == f"{bad}:end" and acks[-1]["words"] == "looked at the log"

    cj("ack", "all", "both seen")
    assert cj.status()["open_events"] == []


def test_ack_refuses_an_event_that_is_not_open_and_one_without_words(cj):
    assert cj("ack", "no-such-job:end", "words", check=False).returncode != 0
    job = cj.run("one", "true")
    cj.wait_for(job, "done")
    assert cj("ack", f"{job}:end", "", check=False).returncode != 0


# ---------------------------------------------------------------- --after

def test_after_a_job_waits_for_it_to_succeed_then_starts_by_itself(cj):
    first = cj.run("first", "sleep", "2")
    second = cj.run("second", "echo", "went", options=("--after", "first"))
    assert cj.phase(second) == "queued"
    assert cj.wait_for(second, ("done", "failed", "blocked"), timeout=30) == "done"
    a, b = cj.record(first), cj.record(second)
    assert b["started"] >= a["ended"]
    assert b["after"] == ["first"]


def test_after_a_job_that_fails_blocks_the_queued_job_but_after_ended_still_starts(cj):
    cj.run("flaky", "sh", "-c", "sleep 1; exit 1")
    on_success = cj.run("needs-success", "echo", "should not run", options=("--after", "flaky"))
    on_end = cj.run("either-way", "echo", "ran anyway", options=("--after", "flaky:ended"))
    assert cj.wait_for(on_success, ("blocked", "done", "failed"), timeout=30) == "blocked"
    assert cj.wait_for(on_end, ("blocked", "done", "failed"), timeout=30) == "done"
    assert cj.record(on_success)["started"] is None
    assert "flaky failed before flaky" in cj.record(on_success)["blocked"]
    events = {e["id"]: e for e in cj.status()["open_events"]}
    assert events[f"{on_success}:end"]["kind"] == "blocked"


def test_after_a_job_that_does_not_exist_blocks_at_once(cj):
    job = cj.run("orphan", "true", options=("--after", "nobody"))
    assert cj.wait_for(job, ("blocked", "done"), timeout=10) == "blocked"
    assert cj.record(job)["blocked"] == "no job nobody"


# ---------------------------------------------------------------- stop

def test_stop_ends_a_running_job_and_its_ending_is_recorded(cj):
    job = cj.run("long", "sleep", "60")
    cj.wait_for(job, "running")
    assert "told to stop" in cj("stop", "long").stdout
    assert cj.wait_for(job, ("failed", "done"), timeout=15) == "failed"
    assert cj.record(job)["exit_code"] == -15          # SIGTERM to its process group
    assert "nothing to stop" in cj("stop", "long").stdout


def test_stop_takes_a_queued_job_off_the_queue_as_cancelled(cj):
    cj.run("blocker", "sleep", "30")
    queued = cj.run("behind", "true", options=("--after", "blocker"))
    assert cj.phase(queued) == "queued"
    assert "taken off the queue" in cj("stop", queued).stdout
    assert cj.phase(queued) == "cancelled"
    assert not any(e["id"].startswith(queued) for e in cj.status()["open_events"])   # cancelled raises none


def test_stop_refuses_another_sessions_job_from_an_agent_without_force(cj):
    job = cj.run("theirs", "sleep", "30", session="session-a")
    cj.wait_for(job, "running")
    refused = cj("stop", job, session="session-b", claudecode=True, check=False)
    assert refused.returncode != 0 and "another session's job" in refused.stderr
    assert cj.phase(job) == "running"
    assert "told to stop" in cj("stop", job, "--force", session="session-b", claudecode=True).stdout


# ---------------------------------------------------------------- sessions, busy-until and --standing

def test_a_sessions_report_shows_its_own_jobs_and_only_counts_another_sessions(cj):
    mine = cj.run("mine", "sleep", "20", session="session-a")
    theirs = cj.run("theirs", "sleep", "20", session="session-b")
    cj.wait_for(mine, "running")
    cj.wait_for(theirs, "running")
    a = cj.status(session="session-a")
    assert [j["id"] for j in a["jobs"]] == [mine]
    assert a["other_sessions"] == 1
    everyone = cj.status(session="session-a", everyone=True)
    assert {j["id"] for j in everyone["jobs"]} == {mine, theirs}


def test_close_lists_what_the_session_still_holds_and_is_empty_once_it_is_dealt_with(cj):
    job = cj.run("keeper", "sleep", "30", session="session-a")
    cj.wait_for(job, "running")
    held = cj("close", session="session-a", check=False)
    assert held.returncode == 1 and "keeper" in held.stdout and "not tidy" in held.stdout
    cj("stop", job, session="session-a")
    cj.wait_for(job, ("failed", "done"))
    owed = cj("close", session="session-a", check=False)
    assert owed.returncode == 1 and f"{job}:end" in owed.stdout
    cj("ack", f"{job}:end", "stopped it myself", session="session-a")
    done = cj("close", session="session-a", check=False)
    assert done.returncode == 0 and "Nothing left" in done.stdout


def test_close_lists_the_projects_uncommitted_files(cj):
    script(cj, "notes.md", "draft", track=False)
    got = cj("close", session="session-a", check=False)
    assert got.returncode == 1 and "notes.md" in got.stdout


def test_handover_gives_a_running_job_to_the_session_that_adopts_it(cj):
    job = cj.run("mount", "sleep", "30", session="session-a")
    cj.wait_for(job, "running")
    refused = cj("adopt", job, session="session-b", claudecode=True, check=False)
    assert refused.returncode != 0 and "still running" in refused.stderr
    cj("handover", "all", session="session-a", claudecode=True)
    assert "mount" not in cj("close", session="session-a", check=False).stdout.split("Handed over")[0]
    assert "mount" in cj("adopt", "all", session="session-b", claudecode=True).stdout
    assert [j["id"] for j in cj.status(session="session-b")["jobs"]] == [job]
    assert cj.phase(job) == "running"                 # nothing was stopped by the handover
    assert "told to stop" in cj("stop", job, session="session-b", claudecode=True).stdout


def test_adopt_all_from_a_session_takes_only_what_that_session_handed_over(cj):
    """27 Dec 2026: two sessions of one project resumed at once, and each adopt all took the other's jobs."""
    mine = cj.run("mine", "sleep", "30", session="session-a")
    theirs = cj.run("theirs", "sleep", "30", session="session-c")
    cj.wait_for(mine, "running")
    cj.wait_for(theirs, "running")
    said = cj("handover", "all", session="session-a", claudecode=True).stdout
    assert "cj adopt all --from session-a" in said
    cj("handover", "all", session="session-c", claudecode=True)
    took = cj("adopt", "all", "--from", "session-a", session="session-b", claudecode=True).stdout
    assert "mine" in took and "theirs" not in took
    held = cj("close", session="session-b", check=False).stdout.split("Handed over")
    assert "mine" in held[0] and "theirs" not in held[0] and "theirs" in held[1]   # still handed over, nobody's
    assert "theirs" in cj("adopt", "all", "--from", "session-c", session="session-d", claudecode=True).stdout


def test_handover_all_is_refused_without_a_known_session_and_another_sessions_job_without_force(cj):
    job = cj.run("theirs", "sleep", "30", session="session-a")
    cj.wait_for(job, "running")
    assert cj("handover", "all", claudecode=True, check=False).returncode != 0
    refused = cj("handover", job, session="session-b", claudecode=True, check=False)
    assert refused.returncode != 0 and "another session's job" in refused.stderr
    still = cj("close", session="session-a", check=False).stdout
    assert still.startswith("Still this session's") and "Handed over" not in still


def test_another_sessions_ended_job_with_an_unanswered_event_is_listed_and_can_be_adopted(cj):
    job = cj.run("capture", "sh", "-c", "exit 3", session="session-a")
    cj.wait_for(job, "failed")
    left = cj("close", session="session-b", check=False)
    assert left.returncode == 1 and "capture" in left.stdout and "nobody answered" in left.stdout
    assert "capture" in cj("adopt", "all", session="session-b", claudecode=True).stdout
    cj("ack", f"{job}:end", "looked: a test capture, nothing owed", session="session-b")
    assert cj("close", session="session-b", check=False).returncode == 0


def test_busy_until_records_the_ask_and_off_clears_it(cj):
    before = time.time()
    assert "busy until" in cj("busy-until", "2", "finish the batch", session="session-a").stdout
    b = cj.status(session="session-a")["busy_until"]
    assert b["why"] == "finish the batch" and b["session"] == "session-a"
    assert before + 7190 < b["until"] < time.time() + 7210
    assert cj.status(session="session-b")["busy_until"] is None     # one session's ask is its own
    cj("busy-until", "off", "batch finished", session="session-a")
    assert cj.status(session="session-a")["busy_until"] is None


def test_busy_until_done_standing_is_shown_to_another_session_of_the_project(cj):
    cj("busy-until", "done", "run the research all week", "--standing", session="session-a")
    seen = cj.status(session="session-b")["busy_until"]
    assert seen["session"] == "standing" and seen["done"] is True
    assert seen["why"] == "run the research all week"
    assert "standing ask" in cj("status", session="session-b").stdout
    # The session that took it holds its own copy too.
    assert cj.status(session="session-a")["busy_until"]["session"] == "session-a"

    cj("busy-until", "off", "the week is over", "--standing", session="session-a")
    assert cj.status(session="session-b")["busy_until"] is None
    # Known limit (docs/cj.md, Limits): off --standing leaves the taking session's own copy.
    assert cj.status(session="session-a")["busy_until"]["session"] == "session-a"


# ---------------------------------------------------------------- the scratch-code guard

def test_an_agent_cannot_run_python_given_as_text(cj):
    refused = cj("run", "inline", "--", PY, "-c", "print(1)", session="s", claudecode=True, check=False)
    assert refused.returncode != 0 and "code the project does not keep" in refused.stderr
    assert not (cj.project / ".jobs").exists() or not list((cj.project / ".jobs").glob("*/process.json"))


def test_an_agent_cannot_run_a_git_ignored_scratch_script(cj):
    script(cj, ".cache/scratch.py", "print('scratch')\n", track=False)
    refused = cj("run", "scratch", "--", PY, ".cache/scratch.py", session="s", claudecode=True, check=False)
    assert refused.returncode != 0 and "git-ignored scratch" in refused.stderr


def test_an_agent_cannot_run_a_script_from_outside_the_project_even_inside_bash_c(cj):
    outside = cj.root / "elsewhere"
    outside.mkdir()
    (outside / "loose.py").write_text("print('loose')\n")
    refused = cj("run", "loose", "--", "bash", "-c", f"{PY} {outside / 'loose.py'}", session="s",
                 claudecode=True, check=False)
    assert refused.returncode != 0 and "code the project does not keep" in refused.stderr


def test_an_agent_may_run_a_tracked_script_of_the_project(cj):
    script(cj, "tools/work.py", "print('tracked work')\n")
    job = cj.run("tracked", PY, "tools/work.py", session="s", claudecode=True)
    assert cj.wait_for(job, ("done", "failed")) == "done"


def test_an_untracked_script_that_git_does_not_ignore_is_allowed(cj):
    # What the code does (docs/cj.md, Kept code): only ignored or outside files are refused.
    script(cj, "draft.py", "print('draft')\n", track=False)
    job = cj.run("draft", PY, "draft.py", session="s", claudecode=True)
    assert cj.wait_for(job, ("done", "failed")) == "done"


def test_a_person_at_a_terminal_is_not_checked_for_scratch_code(cj):
    job = cj.run("inline", PY, "-c", "print('by hand')")
    assert cj.wait_for(job, ("done", "failed")) == "done"


def test_an_agent_may_run_a_tracked_script_of_the_toolkit_checkout_itself(cj):
    job = cj.run("toolkit", PY, str(JOBS_PY), "--version", session="s", claudecode=True)
    assert cj.wait_for(job, ("done", "failed")) == "done"


def test_cj_kept_roots_is_read_from_the_environment(cj):
    other = cj.root / "second-kept"
    other.mkdir()
    env = dict(cj.env, CJ_KEPT_ROOTS=os.pathsep.join([str(cj.kept), str(other), str(cj.root / "missing")]))
    got = subprocess.run([PY, "-c", "import jobs; print('\\n'.join(map(str, jobs.KEPT_ROOTS)))"], env=env,
                         capture_output=True, text=True, check=True).stdout.split("\n")
    assert str(cj.kept.resolve()) in got and str(other.resolve()) in got
    assert str(cj.root / "missing") not in got       # a folder that does not exist is left out


def test_a_script_in_a_kept_root_counts_as_kept_code(jobs_here, cj, monkeypatch):
    # In this process, with KEPT_ROOTS set to the test's own kept folder alone: the test folders lie inside
    # this checkout's ignored .cache/, which the toolkit's own root would otherwise claim first.
    # A kept root is a checkout of its own; git would otherwise answer for the checkout around it.
    subprocess.run(["git", "init", "-q", str(cj.kept)], check=True, env=cj.env)
    (cj.kept / "shared.py").write_text("print('shared')\n")
    monkeypatch.setattr(jobs_here, "KEPT_ROOTS", (cj.kept.resolve(),))
    assert jobs_here.scratch_code([PY, str(cj.kept / "shared.py")]) is None
    (cj.root / "stray.py").write_text("print('stray')\n")
    assert "outside" in jobs_here.scratch_code([PY, str(cj.root / "stray.py")])


# ---------------------------------------------------------------- --needs cpu:N

def fake_reservation(jobs_mod, cpus, name="hog"):
    """A reservation in the register held by this test process, so it counts as alive."""
    pid = os.getpid()
    jobs_mod.records.write(jobs_mod.machine() / "held" / f"fake-{name}.json",
                           {"register": 1, "job": f"fake-{name}", "name": name, "project": "elsewhere",
                            "resources": [], "cpus": cpus, "mem": 0, "system": jobs_mod._system(),
                            "host": jobs_mod._hostname(), "pid": pid, "pid_start": jobs_mod.started_at(pid),
                            "boot": jobs_mod.boot_id(), "session": None, "at": time.time(), "beat": time.time()},
                           indent=None)


def test_cpu_room_refuses_threads_beyond_what_other_reservations_leave(jobs_here, monkeypatch):
    monkeypatch.setattr(jobs_here, "machine_cores", lambda: 8)       # budget 8 - CPU_SPARE = 6
    monkeypatch.setattr(jobs_here, "busy_cores", lambda fresh=False: 0.0)
    monkeypatch.setattr(jobs_here.os, "cpu_count", lambda: 8)
    assert jobs_here.cpu_room(4) is True
    fake_reservation(jobs_here, 4)
    assert jobs_here.machine_cpu()["reserved"] == 4
    assert "4 of the computer's 6 threads reserved" == jobs_here.cpu_room(4)
    assert jobs_here.cpu_room(2) is True


def test_cpu_room_staggers_two_cpu_jobs_starting_together(jobs_here, monkeypatch):
    monkeypatch.setattr(jobs_here, "machine_cores", lambda: 8)
    monkeypatch.setattr(jobs_here, "busy_cores", lambda fresh=False: 0.0)
    (jobs_here.machine()).mkdir(parents=True, exist_ok=True)
    (jobs_here.machine() / "cpu_last_start").touch()
    assert "another cpu job started" in jobs_here.cpu_room(1)


def test_a_cpu_job_stays_queued_while_the_register_has_no_threads_to_spare(cj, jobs_here):
    # A reservation taking every thread there could be, held by this test process: the queued job must not
    # start, whatever the machine's load. (Whether it then starts depends on the real CPU's load, so that
    # half is not tested here.)
    fake_reservation(jobs_here, 10_000)
    job = cj.run("wants-cpu", "true", options=("--needs", "cpu:2"))
    time.sleep(1.5)                                 # its first look at the register is made at once
    assert cj.phase(job) == "queued"
    assert cj.record(job)["needs"] == ["cpu:2"]
    held = list((cj.machine / "held").glob("*.json"))
    assert [f.name for f in held] == ["fake-hog.json"]  # it reserved nothing while queued
    cj("stop", job)
    assert cj.phase(job) == "cancelled"


def test_cpu_threads_reads_cpu_and_cpu_n(jobs_here):
    assert jobs_here.cpu_threads(["cpu"]) == jobs_here.CPU_DEFAULT
    assert jobs_here.cpu_threads(["gpu", "cpu:6"]) == 6
    assert jobs_here.cpu_threads(["gpu"]) == 0


def test_run_rejects_needs_it_does_not_know(cj):
    refused = cj("run", "x", "--needs", "teleporter", "--", "true", check=False)
    assert refused.returncode != 0 and "unknown needs" in refused.stderr


# ---------------------------------------------------------------- jobs.job() from Python

WORKER = '''
import sys, time
import jobs
with jobs.job("worker", steps=["load", "crunch"]) as job:
    job.step(1, "loading")
    job.step(2, "crunching")
    job.milestone("half the work is done", name="half")
    time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 0)
    job.result("42 widgets")
'''


def test_a_python_job_under_cj_run_adopts_the_job_and_reports_steps_milestones_and_result(cj):
    script(cj, "worker.py", WORKER)
    job = cj.run("worker", PY, "worker.py")
    assert cj.wait_for(job, ("done", "failed")) == "done"
    folders = [d.name for d in (cj.project / ".jobs").iterdir() if d.is_dir()]
    assert folders == [job]                         # adopted: no second record
    g = cj.progress(job)
    assert (g["step"], g["of"], g["text"], g["result"]) == (2, 2, "crunching", "42 widgets")
    events = [json.loads(line) for line in (cj.project / ".jobs" / job / "events.jsonl").read_text().splitlines()]
    assert [(e["kind"], e["name"]) for e in events] == [("milestone", "half")]
    recent = {j["id"]: j for j in cj.status()["recent"]}
    assert recent[job]["result"] == "42 widgets"
    open_ids = {e["id"] for e in cj.status()["open_events"]}
    assert {f"{job}:1", f"{job}:end"} <= open_ids   # the milestone wakes the agent, and so does the end


def test_after_a_milestone_starts_before_the_job_that_named_it_has_ended(cj):
    script(cj, "worker.py", WORKER)
    worker = cj.run("worker", PY, "worker.py", "15")
    follower = cj.run("follower", "true", options=("--after", "worker:half"))
    assert cj.wait_for(follower, ("done", "failed", "blocked"), timeout=20) == "done"
    assert cj.phase(worker) == "running"


def test_a_python_job_run_by_hand_keeps_its_own_record(cj):
    script(cj, "worker.py", WORKER)
    subprocess.run([PY, "worker.py"], cwd=cj.project, env=cj.env, check=True, timeout=30)
    [folder] = [d for d in (cj.project / ".jobs").iterdir() if d.is_dir()]
    p = json.loads((folder / "process.json").read_text())
    assert p["own"] is True and p["exit_code"] == 0 and p["name"] == "worker"
    assert cj.phase(folder.name) == "done"


def test_a_python_job_that_raises_is_recorded_as_failed_with_the_error(cj):
    script(cj, "crash.py", 'import jobs\nwith jobs.job("crash"):\n    raise ValueError("bad input")\n')
    job = cj.run("crash", PY, "crash.py")
    assert cj.wait_for(job, ("done", "failed")) == "failed"
    assert cj.progress(job)["result"] == "failed: ValueError: bad input"


def test_a_quick_run_as_leaves_no_record(cj):
    script(cj, "quick.py", 'import jobs\nprint(jobs.run_as("quick", lambda: 7))\n')
    got = subprocess.run([PY, "quick.py"], cwd=cj.project, env=cj.env, capture_output=True, text=True,
                         check=True, timeout=30)
    assert got.stdout.strip() == "7"
    jobs_home = cj.project / ".jobs"
    assert not jobs_home.exists() or not [d for d in jobs_home.iterdir() if d.is_dir()]


def test_jobs_current_does_nothing_when_no_job_is_open(jobs_here):
    assert jobs_here.current().step(1, "nothing") is None


def test_shell_progress_words_report_into_the_job_they_run_in(cj):
    cj_cmd = f"{PY} {JOBS_PY}"
    job = cj.run("shell", "sh", "-c", f"{cj_cmd} step 1 warming --of 3 && {cj_cmd} result warmed")
    assert cj.wait_for(job, ("done", "failed")) == "done"
    g = cj.progress(job)
    assert (g["step"], g["of"], g["text"], g["result"]) == (1, 3, "warming", "warmed")
    outside = cj("step", "1", check=False)
    assert outside.returncode != 0 and "not inside a job" in outside.stderr


def test_a_jobs_folder_in_a_subfolder_of_the_checkout_is_kept_out_of_git_too(jobs_here, cj):
    (cj.project / "sub").mkdir()
    jobs_here.keep_out_of_git(cj.project / "sub" / ".jobs")
    stray = cj.root / ".git"                       # where the misjoined path lands in this layout
    assert not stray.exists(), f"wrote {stray}"
    assert "sub/.jobs/" in (cj.project / ".git" / "info" / "exclude").read_text().splitlines()


# ---------------------------------------------------------------- a restart: lost jobs and requeue

def _kill_everything_of(cj, job):
    """What a restart does to a job: its command and its supervisor gone at once, with no ending written."""
    rec = cj.record(job)
    for pid in (rec.get("supervisor"), rec.get("pid")):
        for kill in (lambda p: os.killpg(p, signal.SIGKILL), lambda p: os.kill(p, signal.SIGKILL)):
            try:
                kill(int(pid))
            except (OSError, TypeError, ValueError):
                pass


def test_a_job_whose_supervisor_dies_is_vanished_and_requeue_runs_it_again(cj):
    job = cj.run("long", "sh", "-c", "echo started; sleep 300")
    cj.wait_for(job, "running")
    _kill_everything_of(cj, job)
    assert cj.wait_for(job, "vanished") == "vanished"
    events = {e["id"]: e for e in cj.status()["open_events"]}
    assert events[f"{job}:end"]["kind"] == "vanished" and "cj requeue" in events[f"{job}:end"]["words"]

    out = cj("requeue", job).stdout
    again = out.split("queued again as ")[1].split()[0]
    assert again != job
    assert cj.wait_for(again, "running") == "running"
    assert cj.record(again)["replaces"] == job


def test_an_acked_event_stays_dealt_with_across_later_reports_and_new_jobs(cj):
    first = cj.run("first", "sh", "-c", "exit 1")
    cj.wait_for(first, "failed")
    cj("ack", f"{first}:end", "seen")
    second = cj.run("second", "true")
    cj.wait_for(second, "done")
    for _ in range(3):
        still = {e["id"] for e in cj.status()["open_events"]}
        assert f"{first}:end" not in still and f"{second}:end" in still
