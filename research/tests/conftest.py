import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
# the shared logs are never touched by the tests
os.environ["RESEARCH_CALLS_LOG"] = str(HERE.parent / ".cache" / "pytest-research-logs" / "calls.jsonl")
