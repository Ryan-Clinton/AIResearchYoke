"""Fixtures for cj's tests: a throwaway project and register for every test.

Isolation, and why each piece is needed (see jobs.py):
- JOBS_PROJECT names the project, so neither Claude Code's CLAUDE_PROJECT_DIR nor the git checkout
  the tests run from is taken for it; its jobs folder is PROJECT/.jobs.
- JOBS_MACHINE names the computer's register (reservations, locks, the list of jobs folders), so
  machine() never looks for the Windows user's folder through cmd.exe and never uses
  ~/.local/state/common-jobs.
- HOME is a folder of the test's own: machine_cores() keeps the Windows core count in
  ~/.local/state/common-jobs-windows-cores in WSL. A count is written there first, so cmd.exe is
  never asked and the real file is never read or written.
- PATH leaves out WSL's Windows folders, so cmd.exe and powershell are out of reach.
- Every CLAUDE_* and JOBS_* variable of the session running the tests is dropped, so the jobs
  belong to no real session and no real job.
- The project is a git repository of its own, so the kept-code checks have tracked and ignored files.

Nothing is written to /tmp: pytest's basetemp defaults to the repository's ignored .cache/ folder.
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

JOBS_DIR = Path(__file__).resolve().parents[1]
REPO = JOBS_DIR.parent
JOBS_PY = JOBS_DIR / "jobs.py"
sys.path.insert(0, str(JOBS_DIR))

import jobs  # noqa: E402


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    # Temporary folders in the repository's .cache/ (ignored by git), never /tmp.
    if not config.option.basetemp:
        config.option.basetemp = str(REPO / ".cache" / "jobtests")


def git(cwd, *args, env=None):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=env)


def linux_path():
    """PATH without WSL's Windows folders (/mnt/...) or its GPU tools (/usr/lib/wsl): cmd.exe and
    powershell cannot be reached from a test at all, nvidia-smi is not run, and the report does not
    stat every Windows folder on PATH looking for it (most of a second for each cj status)."""
    keep = [d for d in os.environ.get("PATH", "/usr/bin:/bin").split(os.pathsep)
            if d and not d.startswith("/mnt/") and not d.startswith("/usr/lib/wsl")]
    return os.pathsep.join(keep)


class Cj:
    """cj run as a command, in a throwaway project with a throwaway register."""

    def __init__(self, root):
        self.root = root
        self.project = root / "project"
        self.machine = root / "machine"
        self.home = root / "home"
        self.kept = root / "kept"
        for d in (self.project, self.machine, self.home, self.kept):
            d.mkdir(parents=True)
        state = self.home / ".local" / "state"
        state.mkdir(parents=True)
        (state / "common-jobs-windows-cores").write_text("8")
        self.env = {
            "PATH": linux_path(),
            "LANG": "C.UTF-8",
            "HOME": str(self.home),
            "XDG_STATE_HOME": str(state),
            "JOBS_MACHINE": str(self.machine),
            "JOBS_PROJECT": str(self.project),
            "CJ_KEPT_ROOTS": str(self.kept),
            "PYTHONPATH": str(JOBS_DIR),
            "PYTHONDONTWRITEBYTECODE": "1",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "cj tests", "GIT_AUTHOR_EMAIL": "tests@example.invalid",
            "GIT_COMMITTER_NAME": "cj tests", "GIT_COMMITTER_EMAIL": "tests@example.invalid",
        }
        git(self.project, "init", "-q", env=self.env)
        (self.project / ".gitignore").write_text(".cache/\n")
        git(self.project, "add", ".gitignore", env=self.env)
        git(self.project, "commit", "-q", "-m", "start", env=self.env)

    def environ(self, session=None, claudecode=False, **extra):
        env = dict(self.env, **extra)
        if session:
            env["CLAUDE_CODE_SESSION_ID"] = session
        if claudecode:
            env["CLAUDECODE"] = "1"
        return env

    def __call__(self, *args, session=None, claudecode=False, check=True, timeout=60, **extra):
        # -S: jobs.py needs only the standard library, and skipping site-packages takes a venv with many
        # .pth files from 0.4 s a call to under 0.1 s. The jobs it starts run with the full interpreter.
        got = subprocess.run([sys.executable, "-S", str(JOBS_PY), *map(str, args)], cwd=self.project,
                             env=self.environ(session, claudecode, **extra), capture_output=True, text=True,
                             timeout=timeout)
        if check and got.returncode != 0:
            raise AssertionError(f"cj {' '.join(map(str, args))} exited {got.returncode}:\n{got.stdout}\n{got.stderr}")
        return got

    def run(self, name, *command, options=(), session=None, claudecode=False):
        """cj run NAME [OPTIONS] -- COMMAND; returns the job's ID."""
        got = self("run", name, *options, "--", *command, session=session, claudecode=claudecode)
        return got.stdout.split()[0]

    def status(self, session=None, everyone=False):
        args = ["status", "--json"] + (["--all"] if everyone else [])
        return json.loads(self(*args, session=session).stdout)["data"]

    def phase(self, job):
        return json.loads(self("state", job).stdout)["phase"]

    def wait_for(self, job, phases, timeout=30):
        phases = (phases,) if isinstance(phases, str) else tuple(phases)
        until = time.time() + timeout
        seen = None
        while time.time() < until:
            seen = self.phase(job)
            if seen in phases:
                return seen
            time.sleep(0.25)
        raise AssertionError(f"{job} still {seen} after {timeout} s, not {phases}")

    def record(self, job):
        return json.loads((self.project / ".jobs" / job / "process.json").read_text())

    def progress(self, job):
        return json.loads((self.project / ".jobs" / job / "progress.json").read_text())

    def cleanup(self):
        """End whatever this test's jobs left running: only processes named in this test's records."""
        jobs_home = self.project / ".jobs"
        if not jobs_home.is_dir():
            return
        for f in jobs_home.glob("*/process.json"):
            try:
                p = json.loads(f.read_text())
            except ValueError:
                continue
            for pid, start in ((p.get("pid"), p.get("pid_start")), (p.get("supervisor"), p.get("supervisor_start"))):
                if pid and start and jobs.running(pid, start, p.get("boot")):
                    try:
                        os.killpg(int(pid), signal.SIGKILL)
                    except OSError:
                        try:
                            os.kill(int(pid), signal.SIGKILL)
                        except OSError:
                            pass


@pytest.fixture
def cj(tmp_path):
    c = Cj(tmp_path)
    yield c
    c.cleanup()


@pytest.fixture
def jobs_here(cj, monkeypatch):
    """The jobs module in this process, pointed at the throwaway project and register."""
    for var in list(os.environ):
        if var.startswith(("CLAUDE", "JOBS_")):
            monkeypatch.delenv(var)
    for var, value in cj.env.items():
        monkeypatch.setenv(var, value)
    monkeypatch.chdir(cj.project)
    monkeypatch.setattr(jobs, "_HOME", None)
    monkeypatch.setattr(jobs, "_ADAPTER", False)
    monkeypatch.setattr(jobs, "CURRENT", None)
    jobs._CPU_SAMPLE.clear()
    jobs._MEM_SAMPLE.clear()
    yield jobs
    jobs._CPU_SAMPLE.clear()
    jobs._MEM_SAMPLE.clear()
