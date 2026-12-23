"""Copies the pictures into the public docs, smaller: python3 publish.py DOCS/FOLDER"""
import sys
from pathlib import Path

from build import title
from PIL import Image

NAMES = {"too-early": "too-early-to-say", "steer": "hub-steers-a-project",
         "sg14": "nine-days-of-research", "sg04": "agents-challenge-a-method", "op04": "agent-as-customer",
         "sg07": "a-long-run-recovers", "mr01": "a-radio-lead-closed", "op02": "an-agent-repairs-a-fault",
         "sg06": "a-wrong-benchmark", "sg08": "checking-delegated-authority", "sg09": "debugging-inside-the-sandbox",
         "sg11": "a-review-judged", "cl105": "a-fault-fixed-across-platforms", "cl089": "a-test-that-cannot-be-retried",
         "cl080": "a-negative-result-and-its-power"}   # picture id: its published file name
if __name__ == "__main__":
    assert set(NAMES) == set(title)
    out = Path(sys.argv[1]).expanduser()
    out.mkdir(exist_ok=True)
    for i, name in NAMES.items():
        im = Image.open(Path(__file__).parent / "pictures" / f"{i}.png").convert("RGBA")
        im = im.resize((1700, round(im.height * 1700 / im.width)), Image.LANCZOS)
        im.quantize(96, method=Image.Quantize.FASTOCTREE).save(out / f"{name}.png", optimize=True)
