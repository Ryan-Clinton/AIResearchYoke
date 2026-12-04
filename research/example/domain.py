"""A domain with nothing of astronomy in it, to show the engine needs nothing of a project's subject, and to test
it: a row of 512 sensors read 16 times, noise everywhere, interference spikes in the "noisy" class. The project's
own method (its baseline) looks at one reading at a time for a sensor far above the rest. Everything is made
from a fixed seed on first use, in OUT (the repo's ignored .cache unless RESEARCH_EXAMPLE_OUT names another)."""
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NAME = "example"
OUT = Path(os.environ.get("RESEARCH_EXAMPLE_OUT", HERE.parents[1] / ".cache" / "research-example"))
ADAPTER = HERE / "adapter.py"
SEEDS = HERE / "seeds"
SANDBOX = os.environ.get("RESEARCH_EXAMPLE_SANDBOX", "unshare")
CLASSES = ("quiet", "noisy")
REQUIRED = ("quiet",)           # a gap must show in quiet data; noisy data are tested and searched only where it shows
SEARCH = "where_gap"
STRENGTHS = (1.0, 3.0, 5.0, 8.0, 16.0)
TEST_BLOCKS = 6
N_BLOCKS = {"quiet": 8, "noisy": 6}
HELD_OUT = {"quiet": (7,)}      # block 7 of the quiet class is kept for a final test: the engine never sees it
CALL_S, MEM_GB = 30, 1
PUBLISH = False                 # the example's findings are never offered to real projects' proposers
BASELINE = "this project's method (a sensor far above the rest in any one reading)"
EPOCHS, SENSORS = 16, 512


def _make(cls, k):
    folder = OUT / "blocks" / cls / f"{k:02d}"
    path = folder / "readings.npy"
    if not path.exists():
        rng = np.random.default_rng(1000 * CLASSES.index(cls) + k)
        r = rng.normal(0.0, 1.0, (EPOCHS, SENSORS)).astype(np.float32)
        if cls == "noisy":
            for _ in range(6):
                r[rng.integers(EPOCHS), rng.integers(SENSORS)] += rng.uniform(4, 9)
        folder.mkdir(parents=True, exist_ok=True)
        np.save(path, r)
    return str(folder)


def held_out(block):
    p = Path(block)
    return int(p.name) in HELD_OUT.get(p.parent.name, ())


def block_key(block):
    p = Path(block)
    return f"{p.parent.name}/{p.name}"


def blocks(cls):
    return [_make(cls, k) for k in range(N_BLOCKS[cls]) if k not in HELD_OUT.get(cls, ())]


VIEWPOINTS = ("signal processing", "statistics", "an engineer asked 'what would I build?'")
ASSUMPTIONS = ("a thing shows in one reading", "it stays at one sensor", "each reading stands alone")
BRIEF_INTRO = """# Proposing something the sensor row's method misses

You are one of the proposers of this project's research engine. The project's method flags a sensor that reads
far above the rest in any one reading. Propose something real that it would miss, and how to find it."""
BRIEF_DATA = """A block is one row of 512 sensors read 16 times in order, noise of unit scatter. In the noisy class
there are also interference spikes, one reading at one sensor each."""
BRIEF_CODE = """signal.py defines `plant(view, rng, strength)`. `view` is {"readings": numpy float32 (16, 512), the
readings in time order}. Change view["readings"] in place. Return a list of 1-50 dicts {"x": sensor at reading 0,
"v": sensors moved a reading}.

detector.py defines `detect(view)`: the same view (readings read-only, perhaps in a wrong order), returning up to
1000 {"x": sensor, "epoch": reading, "score": s}, higher more confident. A detection lies on a planted thing when
its sensor is within 2 of where the thing was at that reading."""
BRIEF_GOOD = """Not a better single-reading detector. Something the method would not see, with a reason it might
be real."""
