import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
# Each run has its own folder, so two suites can run at once: pytest empties its temporary folder when it
# starts, and the state folder holds the call log. Folders of runs that have ended are removed.
RUNS = HERE.parent / ".cache" / "pytest-research"
RUN = RUNS / f"run-{os.getpid()}"


def _ended(folder):
    try:
        os.kill(int(folder.name.removeprefix("run-")), 0)
        return False
    except ProcessLookupError:
        return True
    except (ValueError, PermissionError):
        return False


if RUNS.is_dir():
    for old in RUNS.iterdir():
        if old.name.startswith("run-") and old != RUN and _ended(old):
            shutil.rmtree(old, ignore_errors=True)
# the shared logs are never touched by the tests, and they may run trusted code unsandboxed
os.environ["RESEARCH_STATE"] = str(RUN / "state")
os.environ["RESEARCH_UNSANDBOXED"] = "1"

import engine  # noqa: E402

# A worker that fails to load fails the test at once: the live waits before a retry (60, 300 and 900 s, for
# reads that fail in passing) would turn one load error into a 21-minute stall (GitHub, Python 3.14, 23 Dec 2026).
# Tests of the retry itself set their own.
engine.LOAD_RETRY_S = ()


def pytest_configure(config):
    if not config.option.basetemp:
        RUN.mkdir(parents=True, exist_ok=True)       # pytest makes only the last folder of the path
        config.option.basetemp = str(RUN / "tmp")
