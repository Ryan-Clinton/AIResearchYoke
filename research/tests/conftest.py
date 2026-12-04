import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
# the shared logs are never touched by the tests, and they may run trusted code unsandboxed
os.environ["RESEARCH_STATE"] = str(HERE.parent / ".cache" / "pytest-research-state")
os.environ["RESEARCH_UNSANDBOXED"] = "1"
