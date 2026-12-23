# Reference: the adapter

The adapter is the one file of a project's code that runs inside the sandbox. It turns a block of the
project's data into arrays, makes the control arrangements, builds what a hypothesis's code is shown,
checks what a planting says it planted, decides whether a detection lies on a planted item, and runs the
project's own method (the baseline). The engine knows nothing of the data beyond what these functions
return.

The domain module names the adapter in `ADAPTER` (see [domain.md](domain.md#adapter)). The running
example on this page is `research/example/adapter.py`: a row of 512 sensors read 16 times, where the
control arrangements are the readings in four fixed wrong orders.

File and function references are to `research/worker.py` unless another file is named. The sandbox's
layers, and what each protects against, are set out in [sandbox.md](sandbox.md).

## Contents

- [The functions at a glance](#the-functions-at-a-glance)
- [How a worker runs](#how-a-worker-runs)
- [Each function](#each-function)
- [What goes back to the engine](#what-goes-back-to-the-engine)
- [What must not reach a detector](#what-must-not-reach-a-detector)
- [Threads, imports and files in the sandbox](#threads-imports-and-files-in-the-sandbox)
- [Checking an adapter before the engine runs it](#checking-an-adapter-before-the-engine-runs-it)
- [Common mistakes](#common-mistakes)

## The functions at a glance

| Function | Signature | Returns | Needed for |
|---|---|---|---|
| `load` | `load(block: str)` | any object (the state) | everything |
| `arrays` | `arrays(state)` | list of numpy arrays | everything |
| `controls` | `controls(state)` | list of at least 2 keys (JSON values) | everything |
| `view` | `view(state, arrays, key)` or `view(state, arrays, key, at=None)` | any picklable object | everything |
| `planted` | `planted(obj)` | list of numpy arrays | recovery |
| `truth` | `truth(value)` | list of 1 to 50 items, or a str (what is wrong) | recovery |
| `hit` | `hit(item, detection: dict)` | bool | recovery |
| `baseline` | `baseline(state, arrays, key, changed: list[int])` | list of dicts, each with a numeric `"score"` | recovery |
| `verify` | `verify(state, plain, planted, items)` | `None`, or a str (what is wrong) | optional |
| `IMPORTS` | module-level sequence of module names | | optional |

An adapter for a project that offers only observations or its own kinds (see `OFFERED` in
[domain.md](domain.md#offered)) needs only `load`, `arrays`, `controls` and `view`.

## How a worker runs

The engine starts one worker per block (`engine.py: Worker`), sandboxed in its own user, mount, network
and process namespaces when `SANDBOX` is `"unshare"`. One worker serves one hypothesis on one block: the
detector on the plain data and every control, and a trial at every strength. In order:

1. The worker starts in `/` with only `PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TZ` and a `HOME` under `OUT`
   in its environment (`engine.py: worker_env`). It has no network from the start.
2. It reads its first orders, puts `PROJECT` on `sys.path`, imports numpy and its lazily loaded parts,
   imports every module in the domain's `IMPORTS`, then loads the adapter module and imports every module
   in the adapter's own `IMPORTS`.
3. It forks the **judge**: a process holding the adapter module and nothing of the block. The judge hides
   the file system and locks itself in. Every piece of code whose answer is scored (the detector, a
   measure, a project's roles) runs in a child of the judge.
4. Only now is the worker told the block. It calls `load(block)`, then `arrays(state)` (each array is made
   read-only), then `controls(state)`.
5. When sandboxed, it hides the file system (empty file systems over `/mnt`, `/home`, `/root`, `/run`,
   `/tmp`, `/srv`, `/opt`, `/var/tmp`, `/dev/shm`), clears its environment but `PATH` and `LANG`, and locks
   that in (a nested user and mount namespace, no capabilities, no new privileges).
6. It receives the hypothesis's code and answers the engine's requests until the engine closes it.

So `load`, `arrays` and `controls` run before the files are hidden; everything else runs after.

### Where each function runs, and when

| Function | Process | When |
|---|---|---|
| `load`, `arrays`, `controls` | the worker, before hiding | once per worker (once per block per stage) |
| `view(state, plain, key)` for detection | the worker; the result is pickled to a judge's child | the plain run, each control run, and each trial (on the planted arrays) |
| `view(state, copies, None)` for planting | the planting's own child (shut in, under the limits) | each trial |
| `planted(obj)` | the planting's own child, right after `plant` | each trial |
| `truth(value)` | the worker | each trial, on what `plant` returned |
| `verify(state, plain, planted, items)` | the worker | each trial, after `truth` |
| `baseline(state, arrays, key, changed)` | the worker | the plain run and each control run (unless kept from an earlier hypothesis), and each trial |
| `hit(item, detection)` | the worker | each trial: every item against every detection, four times (detector and baseline, planted and plain) |
| `view(state, plain, key, at)` | the worker | a project kind's `call_blocks(..., at=...)`, once per place |

### One trial, step by step

For a request `{"op": "trial", "strength": s, "seed": n}`:

1. The detector's answer on the plain data in the true arrangement (asked once per worker and cached).
2. In a child forked for the planting: copies of the plain arrays, `obj = view(state, copies, None)`,
   `plant(obj, numpy.random.default_rng(n), s)`, then `planted(obj)`. Each returned array is cast to the
   plain array's dtype, checked for shape, and compared with the plain array; only the arrays that changed
   go back, as raw bytes, with what `plant` returned (as JSON).
3. In the worker: the changed arrays are checked (same size; for float arrays, finite exactly where the
   plain data were finite), `items = truth(returned)` (1 to 50 items), and `verify(...)` if the adapter has
   it.
4. `baseline(state, planted_arrays, None, changed)`.
5. The detector on `view(state, planted_arrays, None)`, in a child of the judge.
6. For each item: the best detector score and the best baseline score among detections that `hit` it,
   on the planted data and on the plain data. These four numbers per item are what the engine counts.

The engine then sets the threshold and cut from the control runs and counts an item as found when its
planted score is over and its plain score is not (see [hypotheses.md](hypotheses.md#the-life-of-a-recovery)).

## Each function

### `load(block)`

```python
def load(block):
    return {"readings": np.load(Path(block) / "readings.npy")}
```

- **Argument**: the block as a string, exactly as the domain's `blocks()` gave it (after `str()`).
- **Returns**: any object; the engine never sees it. Everything later receives it as `state`.
- **Runs**: in the worker, once per worker, before the files are hidden, with no network.

Read everything the other functions will need here: after this returns, the project's files are hidden
and cannot be opened. A failure here is retried: the engine starts the worker again after 60, 300 and 900
seconds (`engine.py: LOAD_RETRY_S`), since a read can fail in passing on a busy file system. A `load` that
always fails therefore costs about 21 minutes before the stage fails. Check it outside the engine first
(see [below](#checking-an-adapter-before-the-engine-runs-it)).

### `arrays(state)`

```python
def arrays(state):
    return [state["readings"]]
```

- **Returns**: a list of numpy arrays (anything `numpy.asarray` accepts): the plain data, the arrays a
  planting may change. Their count, shapes and dtypes are fixed for the block.
- The worker makes each read-only. A planting gets copies.

Put here only what a planting changes. Data that are context (a catalogue, a calibration table, margins
of a longer recording) stay in `state` and are reached through `view`.

### `controls(state)`

```python
ORDERS = tuple(tuple(int(i) for i in np.random.default_rng(k).permutation(16)) for k in range(4))

def controls(state):
    return list(ORDERS)
```

- **Returns**: a list of keys, one per control arrangement. At least two (the worker is refused with "the
  adapter gives N control arrangements: at least two are needed"). Each key is passed to `view` and
  `baseline`; use JSON values (numbers, strings, lists), since the docstring and future versions assume it.
- **Runs**: once per worker, before hiding.

A control arrangement is the block's own data rearranged so that the thing hypotheses look for cannot be
there, while everything else (noise, the instrument's quirks, the level of activity) stays as it is. The
threshold is set on control runs and the false rate is measured on them, so a control that differs from
real data in any other way gives a wrong threshold.

Good controls for common data:

| Data | A control arrangement |
|---|---|
| a sequence of readings where order matters | the readings in a fixed wrong order |
| several channels where coincidence matters | each channel shifted in time by a different fixed amount (from a longer recording, so no seam) |
| ON and OFF looks at a source | the ON and OFF labels swapped or reassigned |
| images taken over time | the frames' times shuffled |
| a time series where an event's shape matters | the series reversed, or turned upside down |

Make the keys **fixed**: the same for every block, and the same every run. The arrangement index is
treated as meaning the same thing across blocks: `over_by_arrangement` counts blocks by index, and the
crossed split rotates through indices. Two arrangements that give identical runs (because the detector
cannot tell them apart, or because they are the same) are counted as `copied_control_runs`; they still
count in the statistics, which then test a threshold on a copy of a run that set it.

### `view(state, arrays, key)`

```python
def view(state, arrays_, key):
    r = arrays_[0]
    return {"readings": r if key is None else r[list(key)]}
```

- **Arguments**: `state`; a list of arrays in the same order as `arrays(state)` (the plain arrays, copies
  for planting, or the planted arrays); `key`, `None` for the true arrangement or one of the keys from
  `controls`.
- **Returns**: what the hypothesis's code is given, as its only argument. Usually a dict of arrays plus
  any scalars the code needs.
- **Must pickle**: for detection, measures and project roles, it is pickled and sent to a child of the
  judge.
- **Must use `arrays_`, not `state`, for the data in the true arrangement**: in a trial, `arrays_` holds the
  planted data, and a view built from `state` would show the detector the unplanted block.

When a project kind calls `call_blocks(..., at=f)`, `view` is called with a fourth argument, `at`: one
JSON value from `f(block)` (a moment in a stream, say). The view should then hold nothing later than that
place. An adapter that never serves `at` calls can keep the three-argument form; one that does should
declare `at=None` so the three-argument calls still work:

```python
def view(state, arrays_, key, at=None):
    r = arrays_[0] if key is None else arrays_[0][list(key)]
    return {"readings": np.array(r if at is None else r[:, :int(at) + 1], copy=True)}
```

For planting, `view(state, copies, None)` is called and `plant` changes the result in place. That works if
the view's arrays **are** the copies or slices of them, or if `planted(obj)` reads the changed arrays back
from the view (the example does the latter). Either way, `planted(obj)` must return arrays of the plain
arrays' shapes.

See [What must not reach a detector](#what-must-not-reach-a-detector) before writing `view`: the
example's has a leak, explained there.

### `planted(obj)`

```python
def planted(obj):
    return [obj["readings"]]
```

- **Argument**: the view object after `plant` changed it.
- **Returns**: the arrays, in the order and count of `arrays(state)`, with the same shapes. Each is cast to
  the plain array's dtype (`astype(..., copy=False)`), so a float64 working copy of float32 data comes back
  as float32.
- **Runs**: in the planting's child, under its limits.

Float arrays must stay finite exactly where the plain data were finite: a no-data value (NaN) must stay
one, and a planting may not create one. A planting that breaks this is refused ("not finite where the
data were").

### `truth(value)`

```python
def truth(value):
    if not isinstance(value, list):
        return "plant must return a list"
    out = []
    for t in value:
        try:
            x, v = float(t["x"]), float(t["v"])
        except (TypeError, KeyError, ValueError):
            return "each item needs a number x and a number v"
        if not (math.isfinite(x) and math.isfinite(v)):
            return "x and v must be finite"
        out.append({"x": x, "v": v})
    return out
```

- **Argument**: what `plant` returned, after a round trip through JSON (`json.dumps(..., default=float)`
  then `json.loads`). So tuples arrive as lists, numpy scalars as floats, and anything JSON cannot hold
  (an array of more than one element, an object) makes the planting fail before `truth` is called.
- **Returns**: a list of 1 to 50 items, or a string saying what is wrong. An empty list, more than 50
  items, or a string fails the trial with "plant said nothing usable about what it planted".
- Each item is passed to `hit` and `verify`, and kept with the trial's result (as JSON, or as text if it
  is not JSON), so where a hypothesis planted can be read later without running it.

Normalise here: turn every item into exactly the fields `hit` reads, as plain numbers. `truth` is the
adapter's guard against a planting that says something `hit` cannot use.

### `hit(item, detection)`

```python
NEAR = 2

def hit(item, d):
    if "x" not in d:
        return False
    e = d.get("epoch", 0.0)
    return abs(d["x"] - (item["x"] + item["v"] * e)) <= NEAR
```

- **Arguments**: one item from `truth`, and one detection (from the detector or from the baseline) as
  kept: a dict with string keys and finite float values only (see
  [What goes back to the engine](#what-goes-back-to-the-engine)).
- **Returns**: whether the detection lies on the item.

The tolerance decides how precisely a detector must locate what it finds. Too wide, and a detector that
fires everywhere "hits" by chance; too narrow, and a good detector that reports a nearby place misses.
Detections from a detector may lack fields: return `False` rather than raising. The baseline's
detections go through the same function, so the baseline must report the same fields.

`hit` is called for every item against every detection, four times per trial. Keep it cheap.

### `baseline(state, arrays, key, changed)`

```python
def baseline(state, arrays_, key, changed):
    r = view(state, arrays_, key)["readings"].astype(np.float64)
    out = []
    for e, row in enumerate(r):
        med = np.median(row)
        sig = 1.4826 * np.median(np.abs(row - med)) or 1.0
        z = (row - med) / sig
        for x in np.argsort(z)[::-1][:20]:
            out.append({"x": float(x), "epoch": float(e), "score": float(z[x])})
    return out
```

- **Arguments**: `state`; the arrays (plain, or planted in a trial); `key` (`None` or a control key);
  `changed`, the indices of the arrays a planting changed (`[]` for plain and control runs).
- **Returns**: the project's own method's candidates, as a list of dicts with a numeric `"score"` and the
  fields `hit` reads. At most 1000 are kept.
- **Runs**: in the worker, trusted, outside any child: it is not under `CALL_S` or `MEM_GB`, only the
  engine's overall `OP_S` wait.

The baseline is scored the same way as a detector: its cut is set on its own control runs at the same
rate, so the comparison is at the same target false rate. So return **scored candidates**, not just the ones over
your production threshold: the engine sets the cut. A method that returns only a yes or no cannot be
compared at a false rate.

Build the arrangement through `view` (as above), so the baseline sees exactly what a detector sees. Use
`changed` to skip work: an unchanged array's intermediate results can be cached in `state` on the first
plain run.

The baseline on the plain data and every control is kept once per block in `OUT/baseline/` and reused by
every hypothesis (`engine.py: Engine.stored_baseline`). Its key covers the adapter, `DEPENDS`, the
worker, the limits, the imports, the interpreter, the sandbox and the block's data. So the baseline must
be deterministic: a random element without a fixed seed would be kept from one run and compared with
another's trials.

### `verify(state, plain, planted, items)` (optional)

```python
def verify(state, plain, planted_, items):
    diff = np.abs(planted_[0].astype(np.float64) - plain[0].astype(np.float64))
    total = diff.sum()
    if total == 0:
        return None
    near = np.zeros(diff.shape, bool)
    for it in items:
        for e in range(diff.shape[0]):
            x = int(round(it["x"] + it["v"] * e))
            near[e, max(0, x - NEAR):x + NEAR + 1] = True
    share = diff[near].sum() / total
    return None if share >= 0.9 else f"only {share:.0%} of the change lies on the items it named"
```

- **Arguments**: `state`; the plain arrays; the planted arrays (all of them, unchanged ones included);
  the items from `truth`.
- **Returns**: `None` if the change is what the planting said it was, or a string saying what is wrong;
  the trial then fails with "plant: what it changed is not what it said".

Without it, a planting could say it planted at one place and change another, or change the whole block,
and recovery would mean nothing. Allow a planting that changes nothing (the example returns `None` when
`total == 0`): a control seed that plants nothing must pass.

### `IMPORTS` (optional)

A module-level sequence of module names the worker imports after loading the adapter and before hiding
the files. Use it for modules the adapter imports lazily inside its functions. It does **not** widen what
hypothesis code may import: that is the domain's `IMPORTS`, which the guard reads (see
[domain.md](domain.md#imports)).

## What goes back to the engine

What leaves the worker is numbers and small JSON, never arrays or the code's own objects.

| Source | Kept as |
|---|---|
| a detector's or baseline's detections | `detections_of`: the answer must be a list or tuple; only its **first 1000** items are looked at; each kept item is a dict with a finite numeric `"score"`, and of its fields only those whose values convert to finite floats are kept (strings, lists and NaN are dropped). Then sorted by score. |
| a measure | one finite float, or the call fails ("measure must return one finite number") |
| a project role | `plain_value`: JSON of finite numbers, strings (up to 10,000 characters), lists (up to 100,000 items) and dicts (up to 10,000 keys), nested at most 6 deep, at most 1,000,000 characters in all; `None` allowed; a non-finite number fails the call |
| a planting | the changed arrays as raw bytes (checked), and its return value as JSON |

So a detector that returns more than 1000 detections should sort them by score first, or its best may be
cut. And `hit` can only use numeric fields: an identifier given as a string (`"station": "ABC"`) is
dropped; use its index instead.

## What must not reach a detector

The detector's threshold is set on control runs and its false rate measured on others. If the detector can
tell a control from the true arrangement by anything other than the content the hypothesis is about, it
can stay quiet on controls and fire on the real data, and the engine will report a gap and leads that mean
nothing. The worker already keeps the request, the seed, the truth and the plain data away from the
detector. The adapter's `view` must keep the arrangement itself from showing.

Check that, in every arrangement, the view has:

- the same structure, keys, array shapes and dtypes;
- the same array flags: **writeable**, contiguity, ownership;
- no metadata that differs (timestamps, the order of labels, an index list, the key itself);
- no seams or edges that occur only in controls (a circular shift joins the end of a recording to its
  start: take windows from a longer recording instead);
- the same no-data pattern, unless the arrangement truly moves it.

### The writeable leak in the example adapter

The worker makes the plain arrays read-only. In the example's `view`, the true arrangement returns the
plain array itself (read-only), while a control returns `r[list(key)]`, a new array (writeable). Pickling
keeps the flag, so the detector receives a read-only array in the true arrangement and a writeable one in
every control, and `view["readings"].flags.writeable` tells them apart. The guard does not forbid reading
`.flags`. (In trials, the planted arrays are also read-only, so the flag would also be consistent with
"this is the true arrangement" there.) No seed in the example uses it, so its results are unaffected, but a
model's detector could.

The fix is to give every arrangement a fresh copy:

```python
def view(state, arrays_, key):
    r = arrays_[0] if key is None else arrays_[0][list(key)]
    return {"readings": np.array(r, copy=True)}       # writeable and contiguous in every arrangement
```

This still works for planting, since `planted(obj)` reads the changed copy back from the view. The check
in the next section finds leaks of this kind.

## Threads, imports and files in the sandbox

### Threads

The sandbox locks itself in with a new user namespace, and Linux lets only a single-threaded process enter
one. The worker sets `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to 1 for numpy, and
checks the thread count before locking. If the adapter, or anything in either `IMPORTS`, starts a thread
on import, the worker stops with "the worker has N threads before the sandbox ... something the adapter or
its IMPORTS loads started a thread". pandas does this. Keep the adapter to numpy and the standard library.

Hypothesis code runs with no threads or processes allowed at all (`RLIMIT_NPROC` 0, which counts threads),
so a call that starts one fails with "Resource temporarily unavailable". `scipy.fft` starts threads;
`numpy.fft`, `scipy.ndimage` filters and matrix products do not.

### Imports

After hiding, the worker cannot import anything from a hidden folder (`/home`, `/opt`, `/srv` and the
others above), which usually includes the virtual environment. So:

- import at the top of the adapter, or list a lazily imported module in the adapter's `IMPORTS`;
- a module hypotheses may import goes in the domain's `IMPORTS` (with its submodules, see
  [domain.md](domain.md#imports));
- `PROJECT` puts the project's folder on the path, for the adapter's own modules; list them in `DEPENDS`
  so a change reruns what it touches.

### Files and the network

There is no network in the worker at any time, `load` included: data must be on local disk. After `load`,
the project's files are hidden and no file can be written. Read everything in `load`.

### Module-level state

The judge is forked after the adapter module is loaded, and every detector runs in a child of the judge.
So anything the adapter computes at import time is in the memory those children start from. Load nothing
of the data, and nothing a detector should not know (a list of real events, say), at import time: do it
in `load`, which only the worker runs.

## Checking an adapter before the engine runs it

The engine's errors arrive late (a failing `load` is retried for about 21 minutes) and one stage at a
time. This script runs every adapter function the way the worker does, on one block, and checks what the
engine needs: at least two controls, views that look the same in every arrangement (after pickling), a
baseline in the right form, and a planting that round-trips through `planted`, `truth`, `verify` and `hit`.
It runs outside the sandbox, so it is for your own trusted code only.

```python
"""Usage: python check_adapter.py ADAPTER.py BLOCK"""
import importlib.util
import json
import pickle
import sys

import numpy as np


def plant(view, rng, strength):
    """A planting for the check only: replace it with one of your seeds' plant functions."""
    raise NotImplementedError


def shape_of(x):
    """What a detector could see of a view apart from its values."""
    if isinstance(x, np.ndarray):
        return ("array", x.shape, str(x.dtype), x.flags.writeable, x.flags.c_contiguous)
    if isinstance(x, dict):
        return {k: shape_of(v) for k, v in sorted(x.items())}
    if isinstance(x, (list, tuple)):
        return [shape_of(v) for v in x]
    return type(x).__name__


def main(adapter_path, block):
    spec = importlib.util.spec_from_file_location("adapter_under_test", adapter_path)
    ad = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ad)

    state = ad.load(str(block))
    plain = [np.asarray(a) for a in ad.arrays(state)]
    for a in plain:
        a.setflags(write=False)                     # as the worker does
    keys = list(ad.controls(state))
    assert len(keys) >= 2, "at least two control arrangements"
    json.dumps(keys)

    views = [pickle.loads(pickle.dumps(ad.view(state, plain, k), protocol=pickle.HIGHEST_PROTOCOL))
             for k in [None] + keys]
    first = shape_of(views[0])
    for k, v in zip(keys, views[1:]):
        assert shape_of(v) == first, f"control {k!r} differs from the true arrangement: {shape_of(v)} vs {first}"

    for k in [None] + keys:
        dets = ad.baseline(state, plain, k, [])
        assert isinstance(dets, (list, tuple)) and len(dets) <= 1000, "baseline: a list of at most 1000"
        assert all(isinstance(d.get("score"), (int, float)) for d in dets), "baseline: each needs a numeric score"

    arrays = [a.copy() for a in plain]
    obj = ad.view(state, arrays, None)
    said = json.loads(json.dumps(plant(obj, np.random.default_rng(0), 10.0), default=float))
    after = [np.asarray(a) for a in ad.planted(obj)]
    assert len(after) == len(plain) and all(a.shape == p.shape for a, p in zip(after, plain))
    assert any(not np.array_equal(a.astype(p.dtype), p) for a, p in zip(after, plain)), "the planting changed nothing"
    items = ad.truth(said)
    assert not isinstance(items, str), items
    assert 1 <= len(items) <= 50
    wrong = ad.verify(state, plain, after, items) if hasattr(ad, "verify") else None
    assert not wrong, wrong
    changed = [j for j, (a, p) in enumerate(zip(after, plain)) if not np.array_equal(a, p)]
    base = ad.baseline(state, after, None, changed)
    found = sum(any(ad.hit(it, d) for d in base) for it in items)
    print(f"ok: {len(keys)} controls, {len(items)} planted, the baseline has {found} of them at strength 10")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

Run on the example adapter as it stands, it stops at the writeable leak described above:

```
AssertionError: control (2, 11, 3, ...) differs from the true arrangement:
{'readings': ('array', (16, 512), 'float32', True, True)} vs {'readings': ('array', (16, 512), 'float32', False, True)}
```

## Common mistakes

| Mistake | What happens | Fix |
|---|---|---|
| The view differs between arrangements other than in content (flags, dtype, metadata) | detectors can tell controls apart; gaps and leads that mean nothing | copy into identical arrays in every arrangement; run the check above |
| `view` builds the true arrangement from `state` instead of `arrays_` | the detector never sees the planting; every trial finds nothing | build from `arrays_` |
| A relative path in `ADAPTER` or in the blocks | the worker (started in `/`) cannot find them | absolute paths |
| `load` leaves files to be read later | `FileNotFoundError` after hiding, as "adapter: ..." | read everything in `load` |
| Data fetched over the network in `load` | fails: no network in the worker | copy the data to local disk |
| pandas (or another threaded library) imported by the adapter | "the worker has N threads before the sandbox" | numpy and the standard library on the worker side |
| `controls` returns one arrangement, or a random set each time | refused; or thresholds that change from run to run | two or more fixed keys |
| Controls that change more than the property sought | the threshold is wrong for real data: too low (false leads) or too high (no gaps) | rearrange so only the sought property is destroyed; look at `over_by_arrangement` |
| The baseline returns only candidates over its production threshold | its cut cannot be set at the false rate; it looks weaker or stronger than it is | return scored candidates, as many as useful (up to 1000) |
| The baseline reports fields `hit` does not read | it never hits; every hypothesis shows a "gap" | the same fields as detections |
| A random baseline without a fixed seed | the kept baseline differs from a rerun | fix its seed |
| `truth` accepts anything | `hit` raises on a malformed item, failing the stage as "adapter: KeyError" | normalise in `truth`; return a string for what is wrong |
| `hit` raises on a detection without a field | the stage fails | return `False` |
| No `verify` | a planting can say one place and change another | write one |
| A string identifier in detections | dropped before `hit` sees it | use a number |
| Data or real-event lists loaded at import time | held in the judge's memory, where detectors start | load in `load` |
