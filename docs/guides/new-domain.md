# Guide: building a domain for your own data

This guide builds a domain from nothing, for a dataset unlike the engine's example: continuous recordings
from a small array of seismometers. It covers the questions to answer first, the folder layout, the full
adapter and domain, three seeds (one that should find a gap, two controls), how to run them, how to read
the result, and the mistakes that most often make a domain's results mean nothing.

The project here is made up, but every line of code is written against the engine's real interfaces. The
reference pages give every detail: [domain.md](../reference/domain.md),
[adapter.md](../reference/adapter.md), [hypotheses.md](../reference/hypotheses.md). After this guide,
[live-runs.md](live-runs.md) covers asking models, and [final-test.md](final-test.md) the test on held-out
data that a lead needs before it means anything.

## Contents

1. [The project](#1-the-project)
2. [Four questions to answer before writing code](#2-four-questions-to-answer-before-writing-code)
3. [Preparing the data](#3-preparing-the-data)
4. [The folder layout](#4-the-folder-layout)
5. [The adapter](#5-the-adapter)
6. [Checking the adapter on its own](#6-checking-the-adapter-on-its-own)
7. [The domain](#7-the-domain)
8. [Three seeds](#8-three-seeds)
9. [Running the seeds](#9-running-the-seeds)
10. [Reading the result](#10-reading-the-result)
11. [The independent version](#11-the-independent-version)
12. [Mistakes to check for](#12-mistakes-to-check-for)
13. [Going live](#13-going-live)

## 1. The project

Eight broadband seismometers sit within 2 km of each other. Each records the vertical ground motion at 20
samples a second. The network finds earthquakes with a classic **STA/LTA trigger** on each station alone:
the energy in the last 1 second over the energy in the 30 seconds before it; an event is declared when
the ratio is high. That is the project's own method, its **baseline**.

What the engine is asked: is there anything real that this trigger misses, and a way to find it? The
obvious candidate is small local events that reach every station within a couple of seconds but are too
weak to trigger any one station. Stacking the stations should find them. That is the seed we expect to
show a gap. The engine's job is to check it properly, then let models propose other ideas and test them
the same way.

## 2. Four questions to answer before writing code

**What is a block?** The unit the worker loads, and the unit every statistic counts. Here: one hour of all
eight stations. An hour is long enough to hold several events and to set a 30 s LTA, and short enough to
load quickly. There will be thousands, which matters (question 4).

**What are the classes?** Kinds of data you want results for separately. Here: `night` (00:00 to 05:00
local time, little cultural noise) and `day` (09:00 to 17:00, traffic and machinery). A method that works
at night and fails by day should be recorded as exactly that. `night` is the main class, and a gap must
show there.

**What is a control arrangement?** The block's own data rearranged so the thing being sought cannot be
there, while everything else stays as it is. The sought thing here is coincidence across stations. If each
station is shifted in time by a different amount (tens of seconds or more), every single-station
statistic is unchanged, but nothing arrives at all stations together any more. The baseline, which looks at
one station at a time, sees the same kind of data in every arrangement. A detector that stacks stations
sees coincident energy only in the true arrangement.

A shift must not leave a seam: a circular shift would join the end of the hour to its start, and a
detector could learn to spot the seam and so tell controls from the real data. So each block holds 70
minutes (5 minutes either side of the hour), and each arrangement takes a 60-minute window of each
station from it.

**Will there be enough blocks?** The false rate is measured on held-out control runs, and showing a rate
of 0.1 a run takes at least 30 held-out runs with none over the threshold (see the table in
[domain.md](../reference/domain.md#rate)). With the `"crossed"` split, every test block gives one
held-out run, so 40 test blocks a class is a reasonable start. Some months are also held out for a final
test the engine never sees, so the dataset needs several hundred hours a class.

## 3. Preparing the data

Convert the recordings outside the engine, with your usual tools, into one folder per block:

```
/data/seismic-array/
  night/
    2026-03-14T02/
      traces.npy       float32, shape (8, 84000): 8 stations, 70 minutes at 20 Hz, from 5 minutes before the hour
      meta.json        {"rate_hz": 20, "margin_s": 300, "stations": ["ST01", ..., "ST08"], "start": "2026-03-14T01:55:00Z"}
  day/
    2026-03-14T10/
      ...
```

Rules for the conversion:

- every block has the same stations in the same order, the same rate and the same length;
- drop an hour with a gap in any station rather than filling it (a filled gap is a flat stretch that
  every detector would notice);
- remove each station's mean; leave the gains as they are (the detector and baseline normalise each
  station themselves);
- keep the adapter free of the conversion library. The adapter runs in the sandbox, which needs a
  single-threaded process, and should depend on numpy and the standard library only.

## 4. The folder layout

The project's own files can live anywhere. The engine is run from its own `research/` folder and given the
domain's absolute path.

```
quake-array/
  research/
    domain.py
    adapter.py
    check_adapter.py          the check from adapter.md, with the stack seed's plant pasted in
    seeds/
      stack/                  should show a gap
        idea.json
        signal.py
        detector.py
      single/                 control: what the baseline already finds
        idea.json
        signal.py
        detector.py
      nothing/                control: plants nothing
        idea.json
        signal.py
        detector.py
    out/                      made by the engine: register, ledger, stored runs
```

## 5. The adapter

`quake-array/research/adapter.py`. Every function is described in [adapter.md](../reference/adapter.md);
the comments here say why each is written the way it is.

```python
"""The seismometer array's adapter: runs inside the engine's sandbox. A block is a folder holding 70
minutes of 8 stations (traces.npy) and its meta.json. The true arrangement is the middle hour, all stations
aligned; each control arrangement takes each station's hour from a different offset within the 70 minutes,
so nothing is aligned across stations and no station has a seam."""
import json
import math
from pathlib import Path

import numpy as np

IMPORTS = ()
RATE_HZ = 20
MARGIN_S = 300                  # 5 minutes either side of the hour
NEAR_S = 3.0                    # a detection within 3 s of a planted onset lies on it
N_CONTROLS = 4
STA_S, LTA_S = 1, 30            # the project's own trigger


def load(block):
    # Everything is read here: after load returns, the files are hidden.
    folder = Path(block)
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    if meta["rate_hz"] != RATE_HZ or meta["margin_s"] != MARGIN_S:
        raise ValueError(f"{block}: rate {meta['rate_hz']} Hz, margin {meta['margin_s']} s; "
                         f"expected {RATE_HZ}, {MARGIN_S}")
    full = np.load(folder / "traces.npy")
    m = MARGIN_S * RATE_HZ
    return {"full": full, "m": m, "n": full.shape[1] - 2 * m}


def arrays(state):
    # Only the hour itself can be planted in. The margins stay in state, for the controls.
    m, n = state["m"], state["n"]
    return [state["full"][:, m:m + n]]


def controls(state):
    # Fixed keys, the same for every block: station k of control c is shifted by ((k * (c + 1)) % 11 - 5)
    # steps of 50 s. For up to 11 stations these offsets differ between any two stations by at least 50 s,
    # far more than an event takes to cross the array, and never reach past the 300 s margins.
    stations = state["full"].shape[0]
    if stations > 11:
        raise ValueError("the control shifts give distinct offsets for at most 11 stations")
    step = 50 * RATE_HZ
    return [[((k * (c + 1)) % 11 - 5) * step for k in range(stations)] for c in range(N_CONTROLS)]


def view(state, arrays_, key):
    # A fresh float32 copy in every arrangement: the same dtype, shape and flags, so nothing but the content
    # tells a control from the true arrangement. The true arrangement is built from arrays_ (planted data in
    # a trial), never from state.
    if key is None:
        traces = np.array(arrays_[0], dtype=np.float32, copy=True)
    else:
        m, n, full = state["m"], state["n"], state["full"]
        traces = np.stack([full[k, m + s:m + s + n] for k, s in enumerate(key)]).astype(np.float32)
    return {"traces": traces, "rate_hz": float(RATE_HZ)}


def planted(obj):
    # plant changed the view's copy in place; it has the plain array's shape.
    return [obj["traces"]]


def truth(value):
    # What plant returned, after JSON: normalised to exactly what hit and verify read.
    if not isinstance(value, list):
        return "plant must return a list of {'t': seconds}"
    out = []
    for item in value:
        try:
            t = float(item["t"])
        except (TypeError, KeyError, ValueError):
            return "each item needs a number t, seconds from the start of the hour"
        if not math.isfinite(t):
            return "t must be finite"
        out.append({"t": t})
    return out


def hit(item, d):
    # Detections from the detector and from the baseline both carry "t".
    return "t" in d and abs(d["t"] - item["t"]) <= NEAR_S


def verify(state, plain, planted_, items):
    # At least 90% of the change lies from 1 s before to 6 s after the onsets named (2 s of moveout, a
    # wavelet of 2 s and some slack). A planting that names one time and changes another is refused.
    diff = np.abs(planted_[0].astype(np.float64) - plain[0].astype(np.float64))
    total = diff.sum()
    if total == 0:
        return None                 # a control seed that plants nothing
    near = np.zeros(diff.shape[1], bool)
    for it in items:
        lo, hi = int((it["t"] - 1) * RATE_HZ), int((it["t"] + 6) * RATE_HZ)
        near[max(0, lo):max(0, hi)] = True
    share = diff[:, near].sum() / total
    return None if share >= 0.9 else f"only {share:.0%} of the change lies within 1 s before to 6 s after the times named"


def _peaks(score, k, apart):
    """The k highest entries of score at least `apart` entries from each other."""
    out = []
    for i in np.argsort(score)[::-1]:
        if all(abs(int(i) - j) >= apart for j in out):
            out.append(int(i))
            if len(out) == k:
                break
    return out


def baseline(state, arrays_, key, changed):
    # The project's trigger: STA/LTA on each station alone. It returns scored candidates (the 20 highest
    # ratios a station, 10 s apart), not only those over the production threshold: the engine sets its cut
    # at the same target false rate as the detector's threshold.
    x = view(state, arrays_, key)["traces"].astype(np.float64)
    ns, nl = STA_S * RATE_HZ, LTA_S * RATE_HZ
    out = []
    for k, trace in enumerate(x):
        c = np.concatenate([[0.0], np.cumsum(trace ** 2)])
        i = np.arange(ns + nl, len(trace) + 1)
        sta = (c[i] - c[i - ns]) / ns                  # the last second
        lta = (c[i - ns] - c[i - ns - nl]) / nl        # the 30 s before it
        ratio = sta / np.maximum(lta, 1e-12)
        secs = len(ratio) // RATE_HZ
        per_s = ratio[:secs * RATE_HZ].reshape(secs, RATE_HZ).max(axis=1)
        first = (ns + nl) / RATE_HZ                    # the time of per_s[0]
        for j in _peaks(per_s, 20, 10):
            out.append({"t": first + j, "station": float(k), "score": float(per_s[j])})
    return out
```

Points worth seeing in it:

- `controls` gives four fixed arrangements. The relative offsets of any two stations differ in every
  control, so a coincidence detector loses its events there, while the baseline sees each station's own,
  untouched hour.
- `view` copies in every arrangement. Returning `arrays_[0]` itself for the true arrangement would hand
  the detector a read-only array there and a writeable one in controls: a difference it can read
  (see [adapter.md](../reference/adapter.md#what-must-not-reach-a-detector)).
- `baseline` goes through `view`, so it sees exactly the arrangement a detector sees, and its detections
  carry the same `t` field that `hit` reads.
- `station` in a baseline detection is a number: a string would be dropped before `hit` saw it.

## 6. Checking the adapter on its own

Before the engine runs anything, run the adapter check from
[adapter.md](../reference/adapter.md#checking-an-adapter-before-the-engine-runs-it) on one block, with the
stack seed's `plant` (below) pasted in as its `plant`:

```bash
python check_adapter.py /abs/path/quake-array/research/adapter.py /data/seismic-array/night/2026-03-14T02
```

It should print `ok: 4 controls, 4 planted, ...`. It catches, in seconds, what the engine would report
one stage at a time (and a failing `load` only after about 21 minutes of retries).

## 7. The domain

`quake-array/research/domain.py`:

```python
"""Domain: a small seismometer array, one hour of eight stations a block."""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path("/data/seismic-array")      # DATA/CLASS/YYYY-MM-DDTHH/{traces.npy, meta.json}
FINAL_FROM = "2026-06-01"               # every hour from this date on is kept for a final test

NAME = "quake-array"
OUT = HERE / "out"
ADAPTER = HERE / "adapter.py"
SEEDS = HERE / "seeds"
CLASSES = ("night", "day")              # the main class first
REQUIRED = ("night",)                   # a gap must show at night; day is tested and recorded

TEST_BLOCKS = 40                        # 40 held-out control runs a class under the crossed split
CONTROL_SPLIT = "crossed"               # every block held out once, every arrangement tested
CAL_RATE = 0.05                         # thresholds set at 5%, judged against RATE (0.1)
STRENGTHS = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0)
CALL_S, MEM_GB = 60, 2                  # an hour of 8 stations is 2.3 MB; 60 s is ample for numpy
WORKERS = 4


def block_key(block):
    p = Path(block)
    return f"{p.parent.name}/{p.name}"  # "night/2026-03-14T02": unique, and independent of where DATA is


def held_out(block):
    return Path(block).name >= FINAL_FROM


def blocks(cls):
    found = [str(p) for p in (DATA / cls).iterdir() if (p / "traces.npy").is_file()]
    kept = [b for b in found if not held_out(b)]
    # A stable order spread over the whole dataset: the first TEST_BLOCKS are not all from one week.
    return sorted(kept, key=lambda b: hashlib.sha256(block_key(b).encode()).hexdigest())


BASELINE = "the network's STA/LTA trigger (1 s over the 30 s before it, on each station alone)"
VIEWPOINTS = ("seismology", "array signal processing", "statistics", "an engineer asked 'what would I build?'")
ASSUMPTIONS = ("an event shows at one station on its own", "an event begins sharply",
               "the noise is the same all hour", "an event's energy arrives within a second")

BRIEF_INTRO = """# Proposing what a seismic network's trigger misses

You are one of the proposers of this project's research engine. Eight seismometers within 2 km of each
other record ground motion. The network finds earthquakes with an STA/LTA trigger on each station alone.
Propose something real that it would miss, and how to find it."""

BRIEF_DATA = """A block is one hour from the 8 stations, vertical component, 20 samples a second, in counts with
each station's own gain (scale each station yourself). The noise includes the ocean microseism (0.1 to 0.3
Hz) and wind; in the day class also traffic and machinery. Real earthquakes are in the data: a local one
reaches all stations within about 2 s."""

BRIEF_CODE = """signal.py defines `plant(view, rng, strength)`. `view` is {"traces": numpy float32 array
(8, 72000), one hour of the 8 stations aligned in time, "rate_hz": 20.0}. Change view["traces"] in place.
Return a list of 1 to 50 dicts {"t": seconds from the start of the hour}, one for each thing planted, t its
onset. Everything planted must lie from 1 s before to 6 s after a t you return.

detector.py defines `detect(view)`: the same view, possibly in a control arrangement (each station shifted
in time by a different amount, so nothing is aligned across stations). Do not change the arrays in place.
Return up to 1000 dicts {"t": seconds, "score": s}, numbers only, higher more confident; you may add other
numeric fields. A detection lies on a planted thing when its t is within 3 s of the thing's t.

Use numpy.fft, not scipy.fft (threads are not allowed). Each call starts afresh: nothing is kept between
calls."""

BRIEF_GOOD = """Not a better single-station trigger. Something the trigger misses for a reason you can state,
with a reason it might be in real data."""
```

What it leaves at the defaults: `RATE` 0.1, `GAP_DETECTOR` 0.5, `GAP_BASELINE` 0.2, `FALSE_RATE_GATE`
`"stop_failed"`, `REPLICATE` (the required class), `SEARCH` `"where_gap"`, `IMPORTS` (numpy and the
standard modules), `SANDBOX` `"unshare"`, `PROPOSERS`, `MEMORY` `"balanced"`, `PUBLISH` off.

Two things to notice:

- `STRENGTHS` is narrower than the default (0.3 to 300). The stack seed's units are the stack's
  signal-to-noise, so a few times 1 is where the stack should find events and a single station should not.
  Start wider if you do not know your scale, and narrow once a seed shows where the gap is.
- `BRIEF_CODE` is written from the adapter: the view's keys and shapes, what `plant` returns, the window
  `verify` allows, the fields `hit` reads and its tolerance. If the adapter changes, change this too.

## 8. Three seeds

### `seeds/stack/` (should show a gap)

`idea.json`:

```json
{"record": "recovery", "name": "weak events coherent across the array", "kind": "seed",
 "viewpoint": "array signal processing", "assumption_key": "an event shows at one station on its own",
 "idea": "Four small local events in the hour, in four separate quarters of it, each a 5 Hz sine wavelet lasting 2 s with an exponential decay of 0.6 s, reaching every station within 2 s of its onset (each station's delay uniform from 0 to 2 s). At each station the wavelet's RMS over its 2 s is strength / sqrt(number of stations) times that station's noise RMS (1.4826 times its median absolute deviation), so the stack of all stations has a signal-to-noise of about strength while each station alone has about a third of it. The detector sums each station's energy over 3 s windows, divides by that station's median, averages over stations, and reports the highest peaks of that stack at least 10 s apart.",
 "assumption_broken": "an event shows at one station on its own",
 "why_real": "small local earthquakes and induced events below each station's trigger level are common, and reach every station of a small array within seconds",
 "prior_art": "array stacking, beamforming, network coincidence triggers",
 "strength_unit": "the stack's signal-to-noise: each station's wavelet RMS is strength / sqrt(stations) times its noise RMS"}
```

`signal.py`:

```python
import numpy as np


def plant(view, rng, strength):
    x = view["traces"]
    rate = float(view["rate_hz"])
    stations, n = x.shape
    hour = n / rate
    t = np.arange(int(2 * rate)) / rate
    wavelet = np.sin(2 * np.pi * 5.0 * t) * np.exp(-t / 0.6)
    wavelet /= np.sqrt(np.mean(wavelet ** 2))                   # unit RMS over its 2 s
    sigma = [1.4826 * float(np.median(np.abs(x[k] - np.median(x[k])))) for k in range(stations)]
    each = strength / np.sqrt(stations)
    out = []
    width = (hour - 120) / 4
    for slot in range(4):                                       # one event in each quarter
        t0 = float(rng.uniform(60 + slot * width, 60 + (slot + 1) * width - 10))
        for k in range(stations):
            i0 = int(round((t0 + rng.uniform(0.0, 2.0)) * rate))
            x[k, i0:i0 + len(wavelet)] += (each * sigma[k] * wavelet).astype(x.dtype)
        out.append({"t": t0})
    return out
```

`detector.py`:

```python
import numpy as np


def detect(view):
    x = view["traces"].astype(np.float64)
    rate = int(view["rate_hz"])
    stations, n = x.shape
    secs = n // rate
    e1 = (x[:, :secs * rate] ** 2).reshape(stations, secs, rate).mean(axis=2)   # energy a second
    e3 = e1[:, :-2] + e1[:, 1:-1] + e1[:, 2:]                                  # 3 s windows: room for moveout
    med = np.median(e3, axis=1, keepdims=True)
    stack = (e3 / np.where(med > 0, med, 1.0)).mean(axis=0)                   # each station against its own hour
    centre = np.median(stack)
    spread = 1.4826 * np.median(np.abs(stack - centre)) or 1.0
    z = (stack - centre) / spread
    out, taken = [], []
    for j in np.argsort(z)[::-1]:
        if all(abs(int(j) - i) >= 10 for i in taken):
            taken.append(int(j))
            out.append({"t": float(j + 1), "score": float(z[j])})
            if len(out) == 30:
                break
    return out
```

### `seeds/single/` (control: what the baseline already does)

One event at one station, found by the baseline's own method. The detector and the baseline are the same
algorithm, so their thresholds and shares are the same, and no gap is possible. If this seed shows a gap,
the comparison itself is broken (most often, the baseline's detections do not carry what `hit` reads).

`idea.json`:

```json
{"record": "recovery", "name": "one event at one station (a control)", "kind": "seed",
 "viewpoint": "seismology", "assumption_key": "an event shows at one station on its own",
 "idea": "One 5 Hz wavelet of 2 s at one random station, RMS strength times that station's noise RMS, found by the network's own STA/LTA trigger: what the method already does, so no gap may show.",
 "assumption_broken": "none: a control", "why_real": "it checks the engine and the adapter",
 "prior_art": "the project's own method", "strength_unit": "the wavelet's RMS over the station's noise RMS"}
```

`signal.py`:

```python
import numpy as np


def plant(view, rng, strength):
    x = view["traces"]
    rate = float(view["rate_hz"])
    stations, n = x.shape
    t = np.arange(int(2 * rate)) / rate
    wavelet = np.sin(2 * np.pi * 5.0 * t) * np.exp(-t / 0.6)
    wavelet /= np.sqrt(np.mean(wavelet ** 2))
    k = int(rng.integers(stations))
    sigma = 1.4826 * float(np.median(np.abs(x[k] - np.median(x[k]))))
    t0 = float(rng.uniform(60, n / rate - 60))
    i0 = int(round(t0 * rate))
    x[k, i0:i0 + len(wavelet)] += (strength * sigma * wavelet).astype(x.dtype)
    return [{"t": t0}]
```

`detector.py` (the baseline's algorithm, written as a hypothesis):

```python
import numpy as np


def detect(view):
    x = view["traces"].astype(np.float64)
    rate = int(view["rate_hz"])
    ns, nl = rate, 30 * rate
    out = []
    for k, trace in enumerate(x):
        c = np.concatenate([[0.0], np.cumsum(trace ** 2)])
        i = np.arange(ns + nl, len(trace) + 1)
        ratio = (c[i] - c[i - ns]) / ns / np.maximum((c[i - ns] - c[i - ns - nl]) / nl, 1e-12)
        secs = len(ratio) // rate
        per_s = ratio[:secs * rate].reshape(secs, rate).max(axis=1)
        taken = []
        for j in np.argsort(per_s)[::-1]:
            if all(abs(int(j) - i0) >= 10 for i0 in taken):
                taken.append(int(j))
                out.append({"t": float(31 + j), "station": float(k), "score": float(per_s[j])})
                if len(taken) == 20:
                    break
    return out
```

### `seeds/nothing/` (control: plants nothing)

Plants nothing and names a random time. The stack detector should find no more than chance there: a
share near zero at every strength, and no gap. If it shows a gap, a detector can find "planted" items with
nothing planted, which means the threshold, the controls or `hit` are wrong.

`idea.json`:

```json
{"record": "recovery", "name": "nothing planted (a control)", "kind": "seed", "viewpoint": "statistics",
 "assumption_key": "an event shows at one station on its own",
 "idea": "Nothing is planted; plant only names a time. No detector should find it, so no gap may show.",
 "assumption_broken": "none: a control", "why_real": "it is not: it checks the engine",
 "prior_art": "none", "strength_unit": "none"}
```

`signal.py`:

```python
def plant(view, rng, strength):
    hour = view["traces"].shape[1] / view["rate_hz"]
    return [{"t": float(rng.uniform(60, hour - 60))}]
```

`detector.py`: the same file as the stack seed's.

## 9. Running the seeds

From the engine's `research/` folder, with the domain's absolute path. First a quick pass on 4 blocks a
class without the search, to find errors and time it:

```bash
cd /path/to/AIResearchYoke/research
python engine.py --domain /abs/path/quake-array/research/domain.py seed --blocks 4 --no-search
python engine.py --domain /abs/path/quake-array/research/domain.py register
```

Then the full run:

```bash
python engine.py --domain /abs/path/quake-array/research/domain.py seed
python engine.py --domain /abs/path/quake-array/research/domain.py register
```

The full run reuses every block the quick pass stored (each block's runs are kept by a key of the code,
the data and the settings that change them), so only the new blocks run. Its time scales with
`TEST_BLOCKS`, the number of classes, controls and strengths, and the detector's speed; time the quick
pass and multiply. `WORKERS` runs several blocks at once.

The engine needs Linux with unprivileged user namespaces for its sandbox. Model code is never run
unsandboxed in a live run.

## 10. Reading the result

`register` prints one line per hypothesis. Its form (the numbers depend on your data):

```
- seed_nothing [recovery, seed, statistics] nothing planted (a control): breaks 'none: a control'. no gap; gap []; false_rate {'night': 'insufficient'}. By strength: 1.0: baseline 0.0, detector 0.0, ...
- seed_single [recovery, seed, seismology] one event at one station (a control): breaks 'none: a control'. no gap; gap []; ...
- seed_stack [recovery, seed, array signal processing] weak events coherent across the array: breaks 'an event shows at one station on its own'. gap, awaiting an independent version; gap [...]; day_gap [...]; false_rate {'night': ..., 'day': ...}. By strength: ...
```

What to expect:

- `seed_stack`: a gap at the low strengths, where each station's wavelet is too weak for its trigger and
  the stack still finds it; at higher strengths both find it, so the gap closes. The outcome stops at
  "gap, awaiting an independent version" until section 11.
- `seed_single`: no gap; detector and baseline shares equal at every strength.
- `seed_nothing`: no gap; shares near zero at every strength.

For the details, read the hypothesis's `result.json`. A short script to print what matters:

```python
"""Usage: python show.py OUT/hypotheses/seed_stack/result.json"""
import json
import sys

row = json.loads(open(sys.argv[1], encoding="utf-8").read())
print(row["id"], "->", row["outcome"], row.get("error", ""))
for name, st in row.get("stages", {}).items():
    if not isinstance(st, dict) or "by_strength" not in st:
        continue
    fr, runs = st["false_rate"], st["false_rate"]["runs_over"]
    print(f"\n{name}: threshold {st['threshold']}, baseline cut {st['baseline_cut']}, gap {st['gap']}")
    print(f"  false rate: {runs['count']} of {runs['runs']} held-out runs over "
          f"(95% {runs['lower95']} to {runs['upper95']}), verdict {fr['verdict']} against {fr['target']}; "
          f"{fr['runs_needed_to_show']} runs needed to show it")
    print(f"  over by arrangement: {st['over_by_arrangement']}; silent: {st['silent']}")
    for s, v in st["by_strength"].items():
        print(f"  strength {s}: detector {v['detector']}, baseline {v['baseline']} ({v['items']} items)")
```

How to read each part:

- **`by_strength`**: the share of planted items each found, each at its threshold for the same target false rate. The gap is where the
  detector reaches 0.5 and the baseline stays at or under 0.2 (and the detector holds 0.5 pooled over that
  strength and every stronger one).
- **`false_rate.verdict`**: whether the threshold holds on runs it was not set on. With 40 held-out runs
  and thresholds set at 5%, expect about 2 runs over and the verdict `insufficient`: the data cannot yet
  show a rate of 0.1. That passes the default gate (`"stop_failed"`); it would stop everything under
  `"must_show"`. `failed` means the threshold does not carry to other blocks.
- **`over_by_arrangement`**: for each of the four controls, how many blocks' runs were over the threshold.
  They should be similar. One far above the others means that arrangement differs from the real data in
  something the detector sees.
- **`silent: true`**: the detector reported nothing on any run. That is a bug in the detector, not a weak
  idea.
- **`baseline_false_rate`**: the same for the project's trigger at its cut.

The ledger (`OUT/ledger.jsonl`) has one row per stage with the same figures and the provenance of the runs.

## 11. The independent version

A gap counts only if the detector also finds another version of the planting, written from the idea's
words alone, by someone (or some model) who has not seen `signal.py`. This tests whether the gap comes
from the idea or from details of how one planting was written. After `seed`, the request for it is in
`OUT/inbox/seed_stack.independent.md`. There are three ways to answer it:

1. A live run asks a model for it first, before any new hypothesis (section 13).
2. Answer it by hand: save `OUT/inbox/seed_stack.independent.answer.md` containing one ` ```python signal `
   block, then run `collect`.
3. For a seed, put `signal_independent.py` in the seed's folder, written by someone working from
   `idea.json` alone, and run `seed` again.

Written from the stack seed's idea alone, one might look like this:

```python
import math

import numpy as np


def plant(view, rng, strength):
    traces = view["traces"]
    rate = float(view["rate_hz"])
    stations, samples = traces.shape
    n = int(2 * rate)
    t = np.arange(n) / rate
    shape = np.sin(2 * math.pi * 5.0 * t) * np.exp(-t / 0.6)
    shape = shape / math.sqrt(float(np.mean(shape ** 2)))
    noise = []
    for k in range(stations):
        d = traces[k].astype(np.float64)
        noise.append(1.4826 * float(np.median(np.abs(d - np.median(d)))))
    grid = np.arange(90, int(samples / rate) - 90, 60)
    said = []
    for onset in np.sort(rng.choice(grid, size=4, replace=False)):
        onset = float(onset + rng.uniform(0, 20))
        for k in range(stations):
            i = int((onset + rng.uniform(0, 2)) * rate)
            traces[k, i:i + n] += (strength / math.sqrt(stations) * noise[k] * shape).astype(traces.dtype)
        said.append({"t": onset})
    return said
```

It places its events differently (a 60 s grid, not quarters), which is the point: the detector should
not depend on where or how exactly the events were placed. Once it is in place, the hypothesis is tested
again. Every stored block is reused; only the independent stage, the cross-tests and the search run. The
outcome becomes "gap, leads (exploratory)" or "gap, nothing over the threshold" if the detector finds the
independent version at the same strengths, or "gap not confirmed by the independent version in night" if
not.

Leads from the stack's search are hours of real data where the stack passed its threshold. Some will be
catalogued earthquakes, some may not. They are exploratory: one hypothesis's threshold, set on these
data. A result worth reporting needs a final test on the held-out months.

## 12. Mistakes to check for

### Controls that leak

A detector that can tell a control from the true arrangement by anything other than the property sought
will look excellent and mean nothing. Check, for every arrangement:

- **Array flags and types.** The same dtype, shape, writeable flag and contiguity. Copy in every
  arrangement. The adapter check in section 6 compares them after pickling.
- **Seams.** A circular shift or a reversal can leave a join a detector can find. Take windows from a
  longer recording, as above.
- **Metadata.** Nothing in the view that differs by arrangement: no start time, no list of station
  offsets, no arrangement number.
- **What else the rearrangement changes.** Shifting stations here changes only the alignment. Shuffling
  the seconds of each trace would also destroy the 30 s LTA's context, the microseism's phase and every
  event's shape: the threshold set on such controls would be wrong for real data. Look at
  `over_by_arrangement` and at the `nothing` seed.

### Test blocks that do not represent the class

A test uses the first `TEST_BLOCKS` blocks `blocks()` returns. Sorted by date, those would be the first
40 hours of the dataset, perhaps one quiet week. Thresholds set there would not carry to stormy weeks,
and the false rate would be measured on more of the same. The hash order in the domain spreads them over
the whole dataset. With the `"block"` or `"crossed"` split, a threshold that does not carry across blocks
shows up as a `failed` verdict; with `"arrangement"`, it does not.

### Too few blocks to show a false rate

| Split | Held-out runs from 40 test blocks, 4 controls | Can it show 0.1? |
|---|---|---|
| `"arrangement"` | 80 (2 a block), but from the same blocks the threshold was set on | yes, but only as screening |
| `"block"` | 20 | never: 30 are needed even with none over |
| `"crossed"` | 40 | only with none over (48 runs are needed with 1 over, 63 with 2) |

Thresholds set at `CAL_RATE` 0.05 put about 2 of 40 runs over, so the verdict is usually `insufficient`.
Decide what that means for the project before the first live run: `"stop_failed"` lets it through
(nothing has shown the rate is too high); `"must_show"` stops everything until there are enough blocks.
Raising `TEST_BLOCKS` costs time on every hypothesis.

### Threads in the adapter

The sandbox can only be entered by a single-threaded process. If the adapter imports a library that
starts a thread on import (pandas does; check any seismology library before using it), every worker stops
with "the worker has N threads before the sandbox". Convert the data beforehand and keep the adapter to
numpy and the standard library. Hypothesis code may start no thread at all: say `numpy.fft`, not
`scipy.fft`, in `BRIEF_CODE`.

### Other mistakes

- **Relative paths.** The worker starts in `/`. `ADAPTER`, `OUT` and every block must be absolute.
- **A `block_key` that is not unique.** Two blocks with one key share stored results and seeds.
- **A baseline that returns only triggers over its production threshold.** Its cut cannot then be set at
  the false rate; return scored candidates.
- **`BRIEF_CODE` out of step with the adapter.** Every model proposal then fails on the first block.
  Write it from the adapter, and run the seeds after every change to either.
- **A planting near a real earthquake.** An item already found on the plain data is not counted for that
  method. That is correct, but with many real events a strength's share is measured on fewer items: look
  at `items` in `by_strength`.
- **Held-out data in `blocks()`.** The engine refuses the whole list rather than filtering it.

## 13. Going live

Once the seeds behave (the stack shows a gap that its independent version confirms; the controls show
none), models can propose. A dry run writes the next request to the inbox without sending anything, so
you can read exactly what a model will be told:

```bash
python engine.py --domain /abs/path/quake-array/research/domain.py run
```

Read `OUT/inbox/x0001_new.md` from top to bottom. It is the brief, the register of what has been tried, the
task and the answer format. If anything in it is wrong or unclear, fix the domain's words now.

Then, with `claude` (the Claude Code CLI) on the path, or the `anthropic` package and an API key for
`--generator api`:

```bash
python engine.py --domain /abs/path/quake-array/research/domain.py run --live --hypotheses 4
```

A cell is `2 x len(PROPOSERS)` requests (4 with the default two models), and each request may cost
several calls (the proposal, an independent version for a gap, lessons, and a critic every fourth). Live
runs count against the usage limits in `research/models.py`, shared by every project on the computer.
`--generator manual` writes the requests to the inbox for answering by hand, and `collect` takes the
answers in.
