import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
# the shared logs are never touched by the tests, and they may run trusted code unsandboxed
os.environ["RESEARCH_STATE"] = str(HERE.parent / ".cache" / "pytest-research-state")
os.environ["RESEARCH_UNSANDBOXED"] = "1"

import engine  # noqa: E402

# A worker that fails to load fails the test at once: the live waits before a retry (60, 300 and 900 s, for
# reads that fail in passing) would turn one load error into a 21-minute stall (GitHub, Python 3.14, 23 Dec 2026).
# Tests of the retry itself set their own.
engine.LOAD_RETRY_S = ()
