# Reference: the domain module

A domain module is the Python file that tells the engine about one project: where its data and results
live, how its data divide into classes and blocks, what models are told about it, how strict the test is,
and how the sandbox is reached. The engine loads it by path (`python engine.py --domain PATH seed`), so it
need not be importable as a package.

This page lists every name a domain can define, with its default as the code has it. Two companion pages
cover the rest of a project: [adapter.md](adapter.md) (the file that runs inside the sandbox) and
[hypotheses.md](hypotheses.md) (what a model writes, and what happens to it). For a worked example from
nothing, see [../guides/new-domain.md](../guides/new-domain.md). The statistics behind the test settings
are in [statistics.md](statistics.md), the sandbox in [sandbox.md](sandbox.md), the files under `OUT` in
[records.md](records.md), and the commands in [cli.md](cli.md).

All code references are to `research/engine.py` unless another file is named.

## Contents

- [How the engine reads a domain](#how-the-engine-reads-a-domain)
- [Identity and data](#identity-and-data)
- [The brief](#the-brief)
- [The test](#the-test)
- [Gates](#gates)
- [Project-defined kinds and hooks](#project-defined-kinds-and-hooks)
- [Models](#models)
- [Limits and sandbox](#limits-and-sandbox)
- [Checks made on load](#checks-made-on-load)
- [What changes rerun stored results](#what-changes-rerun-stored-results)
- [A minimal domain](#a-minimal-domain)
- [A fuller domain, commented](#a-fuller-domain-commented)

## How the engine reads a domain

`Domain(path)` executes the file as a module, then answers every attribute lookup from the module first and
from the `DEFAULTS` dictionary second (`Domain.__getattr__`). A name that is in neither raises
`AttributeError`. So:

- a setting you leave out takes the default in the tables below;
- a function you leave out (`held_out`, `accept`, `feasible` and the others) is treated as absent, and the
  engine does what the table says it does without one;
- the module is executed once per engine process, so anything it does at import time (reading a catalogue,
  making folders) happens once.

The module runs in the engine's own process, not in the sandbox. It can read anything the engine can.
Only the adapter, and the hypotheses' code, run inside the sandbox.

**Use absolute paths.** The worker is started with its working directory set to `/`
(`Worker.__init__`), so a relative `ADAPTER` path, or a block given as a relative path, will not be found
there. The usual pattern is `HERE = Path(__file__).resolve().parent` and every path built from it.

## Identity and data

### Summary

| Name | Type | Required | Default |
|---|---|---|---|
| `NAME` | str | yes | |
| `OUT` | path (str or `Path`) | yes | |
| `ADAPTER` | path | yes | |
| `CLASSES` | sequence of str | yes | |
| `blocks(cls)` | function | yes | |
| `TEST_BLOCKS` | int | no | `10` |
| `held_out(block)` | function | no | nothing held out |
| `block_key(block)` | function | no | `str(block)` |
| `fingerprint(block)` | function | no | names and SHA-256 of the block's files |
| `DEPENDS` | sequence of paths | no | `()` |
| `PROJECT` | path or None | no | `None` |
| `PYTHON` | path | no | the engine's own interpreter (`sys.executable`) |
| `SEEDS` | path or None | no | `None` |

### `NAME`

A short name for the project. It goes into every ledger and register row (`"project"`), names the
project's calls to models (for the shared usage accounting in `models.py`), and labels published findings.
Keep it stable: published findings from other projects are told apart by it (`Engine.others_text` skips
rows whose `project` equals this project's `NAME`).

### `OUT`

The folder where all of the project's research state goes. The engine creates it. What it holds:

| Path under `OUT` | What it is |
|---|---|
| `register.jsonl` | one row per test of a hypothesis, plus note rows (`update_of`) added later |
| `ledger.jsonl` | one row per stage run (each class, screen, independent, reference, cross, search) |
| `hypotheses/ID/` | each hypothesis: `idea.json`, its code, `result.json`, `stages/`, the request and answer |
| `baseline/` | the project's baseline on each block, kept once and reused by every hypothesis |
| `cells/` | the frozen plan of each cell of requests |
| `inbox/` | requests written for a person or a model to answer by hand, and their answers |
| `notes/` | critics' notes (`critic_NNNN.md`) |
| `questions.jsonl` | open questions queued for "explain" and "replicate" requests |
| `cross.json` | which detectors found which other hypotheses' plantings |
| `home/` | the worker's `HOME` (libraries read settings from it at import) |
| `worker.err` | the workers' standard error, appended |
| `run.lock.d/` | the lock held while `run`, `seed`, `test` or `collect` works |

Nothing in `OUT` is needed by another project. Delete it to start again; keep it to keep every result.

### `ADAPTER`

The path of the adapter file (see [adapter.md](adapter.md)). Sent to the worker as a string and loaded
there with `importlib`, so it must be absolute. Its SHA-256 is part of every stored result's key: editing
the adapter reruns everything (see [What changes rerun stored results](#what-changes-rerun-stored-results)).

### `CLASSES`

The classes of block, as a tuple of strings, **the main class first**. A class is a kind of data you want
results reported for separately: quiet and busy periods, one instrument and another, one market regime and
another. The first class has special roles:

- it is the default `REQUIRED` class;
- the screen (`SCREEN`) runs only on it;
- cross-tests (`Engine.cross_tests`) run on its first three blocks only;
- an observation's outcome is read from it, and the register's headline `gap` measure is its gap
  (`measures()`); other classes appear as `CLASS_gap`.

A class with no blocks is skipped unless it is required, in which case the hypothesis fails with "no CLASS
blocks, and the project requires a gap there".

### `blocks(cls)`

Returns the blocks of a class, as a list. A block is the unit the worker loads and the unit every
statistic counts: usually a folder or a file, given as its absolute path. The engine turns each item into
a string (`Domain.blocks_of`), and that string is what the adapter's `load(block)` receives.

Order matters. A test uses the **first** `TEST_BLOCKS` blocks of each class (`Engine._test`:
`self.d.blocks_of(c)[:n_blocks]`); the search stage uses all of them. So the first `TEST_BLOCKS` must stand
for the whole class: interleave sources, sites, dates or instruments rather than sorting by name. Sorting
by a hash of each block's key gives an order that is stable, spread out, and in which a new block slots in
without moving the others:

```python
def blocks(cls):
    found = [str(p) for p in sorted((DATA / cls).iterdir()) if p.is_dir()]
    kept = [b for b in found if not held_out(b)]
    return sorted(kept, key=lambda b: hashlib.sha256(block_key(b).encode()).hexdigest())
```

In practice: one production project listed its blocks in name order, and every test block came from one
source; thresholds set there did not carry to the rest of the class.

`blocks()` must not return a held-out block. The engine does not filter them out: it refuses the whole
list (`Failed: the domain lists held-out blocks for CLS: [...]`).

### `TEST_BLOCKS`

How many blocks of each class a test runs on. Default `10`. The command line's `--blocks N` overrides it
for one `test` or `seed`. It bounds how many held-out control runs there are, and so whether a false rate
can be shown at all (see [`RATE`](#rate) and [`CONTROL_SPLIT`](#control_split)); it also bounds the
number of planted items behind each share. Raising it costs time linearly.

### `held_out(block)`

Returns true for a block kept back for a final test, which the engine must never touch. Called with the
block as a string. It is checked twice: `Domain.blocks_of` refuses a list containing one, and
`Worker.__init__` refuses to start a worker on one, which also covers a project's own kinds passing blocks
to `call_blocks` directly. Without it, nothing is held out.

Held-out data are protected only as well as this function names them. Make it a rule on something the
block's name carries (a date, an identifier), not a list you must remember to update.

### `block_key(block)`

A block's stable name, as a string. Default: the block string itself (usually its absolute path). It is
used for:

- the planting seed: `Engine._seed_of` hashes the hypothesis id, `block_key` and the strength index, so
  the same hypothesis plants the same way on the same block wherever the data sit;
- the file names of stored results (`stages/STAGE/SHA.json`, `baseline/SHA.json`);
- scrubbing block names out of published text.

Define it when the data might move (another machine, another mount), or results will rerun with new
seeds. It **must be unique** across all classes: two blocks with one key share stored files and seeds.
`class/name` is a good form.

### `fingerprint(block)`

A string that changes when the block's data change. Default: `file_fingerprint`, the names and SHA-256 of
every file under the block's path (or of the file, if the block is a file), computed once per process per
file state. A block that is not an existing path is fingerprinted by its name only, so its data could
change unseen: define `fingerprint` for blocks that are database queries, URLs or date ranges.

Hashing reads every byte of every block once per process. For very large data a cheaper fingerprint (a
manifest's checksum, say) is allowed, as long as it changes whenever the data do.

### `DEPENDS`

Paths of project files the adapter uses that are not the adapter itself: the module holding the
project's own method, say. Their SHA-256 goes into every stored result's key, so editing one reruns what it
touches. Each path must exist (it is read on every key computation). Code the adapter imports and
`DEPENDS` does not name is invisible to the engine: a change there will not rerun anything.

### `PROJECT`

A folder put at the front of the worker's `sys.path` before anything is imported, so the adapter (and
`IMPORTS`) can import the project's own modules. Default `None` (nothing added).

### `PYTHON`

The interpreter that runs the worker. Default: the interpreter running the engine. It needs numpy, and
anything the adapter imports. The engine asks it for its Python and numpy versions once
(`Engine.runtime`), and those versions are part of every stored result's key.

### `SEEDS`

A folder of hand-written hypotheses, one subfolder each, in the same layout a model's hypothesis has (see
[hypotheses.md](hypotheses.md#seeds)). `seed` tests each one. Default `None`: `seed` then stops with "the
domain names no SEEDS folder".

## The brief

The brief is the text every model request starts with (`Engine.brief`). The engine writes its middle part
itself (the kinds of record, the strengths, the false-rate rule, what must show where, the limits and the
allowed imports) from the settings below; the project supplies the words around it.

### Summary

| Name | Type | Required | Default |
|---|---|---|---|
| `BRIEF_INTRO` | str (markdown) | yes | |
| `BRIEF_DATA` | str | yes | |
| `BRIEF_CODE` | str | yes | |
| `BRIEF_GOOD` | str | yes | |
| `BASELINE` | str | yes | |
| `VIEWPOINTS` | sequence of str | yes | |
| `ASSUMPTIONS` | sequence of str | yes | |
| `KINDS` | sequence of str, or None | no | `None` (the engine's cycle) |
| `OFFERED` | sequence of str, or None | no | `None` (every kind) |
| `replications()` | function | no | none |
| `questions()` | function | no | none |

### `BRIEF_INTRO`

The opening of every request, including its top heading. Say what the project is after and what its own
method does, in two or three sentences.

### `BRIEF_DATA`

What one block is, in terms a model can write code against: what was measured, the sizes, the units, the
noise, and what differs between classes. Appears under "## The data".

### `BRIEF_CODE`

The exact interface the hypothesis code works on. This is the only description a model gets of the
adapter's `view` and of what counts as a hit, so it must say:

- the structure of `view` (keys, array shapes and dtypes, what the axes are), and that it may be in a
  control arrangement;
- for `signal.py`: `plant(view, rng, strength)`, which arrays to change in place, and the exact form of
  what it returns (the fields the adapter's `truth()` reads, and 1 to 50 items);
- for `detector.py`: `detect(view)`, the fields each detection must carry (numbers only, with `score`),
  at most 1000 of them, and the rule by which a detection lies on a planted item (the adapter's `hit`);
- for `measure.py`, if observations are offered: `measure(view)` returning one finite number;
- for a project's own kinds: each role's function and what it returns.

If `BRIEF_CODE` and the adapter disagree, every proposal will fail. Write it from the adapter, and check
it again whenever the adapter changes.

### `BRIEF_GOOD`

What a good proposal looks like for this project: usually "not a better version of what the method
already does, but something it cannot see, with a reason it might be real".

### `BASELINE`

The project's own method, in words: "the network's STA/LTA trigger on each station alone", say. It appears
in the brief (the method a gap is measured against), in every register row (`gap_against`) and in every
ledger row of a recovery stage. It is words only: the method itself is the adapter's `baseline()`.

### `VIEWPOINTS`

Angles a "new" request asks the model to think from ("signal processing", "an engineer asked what would I
build"). Each cell of requests takes one: `VIEWPOINTS[cell % len(VIEWPOINTS)]`. At least one is needed.

### `ASSUMPTIONS`

Assumptions of the project's method that a request asks the model to break ("an event shows at one
station on its own"). Each cell takes one, by `assumption_index(cell, len(VIEWPOINTS), len(ASSUMPTIONS))`,
which walks every pairing of viewpoint and assumption within `len(VIEWPOINTS) * len(ASSUMPTIONS)` cells. A
good list is specific to the method, since breaking a named assumption is how proposals are steered away
from what the baseline already does.

### `KINDS`

The cycle of request kinds, one per cell (`Engine._freeze_cell`: `kinds[cell % len(kinds)]`). Default
`None`, which uses the engine's cycle:

```
("new", "mutate", "explain-observation", "new", "combine", "explain", "new", "revisit")
```

| Kind | What the request asks | Falls back to |
|---|---|---|
| `new` | a new hypothesis from the cell's viewpoint, breaking the cell's assumption | |
| `mutate` | a variant of a hypothesis that showed a gap | `new` if none has a gap |
| `combine` | one hypothesis joining two with gaps | `mutate` with only one, `new` with none |
| `revisit` | why a failed or no-gap hypothesis failed, and what it should have been | `new` if none failed |
| `explain` | why one detector finds another's planting (a queued cross-test question) | `new` if none is open |
| `explain-observation` | what leads, or a project's own question, could be | `new` if none is open |
| `replicate` | a published finding written as one hypothesis, unimproved | `new` (or stop, see below) |

A domain may give its own cycle using these names (and `replicate`). It is checked on load: an empty
cycle or an unknown name stops the engine. `KINDS = ("replicate",)` makes a replication-only campaign:
when no finding is left, the run stops with "no finding left to replicate".

### `OFFERED`

Which kinds of record models may write here: some of `recovery`, `observation`, `reasoning` and the
project's own `EXPERIMENTS` kinds. Default `None`: all of them. The answer format lists only these
(`Engine.answer_format`), and a hypothesis of any other kind fails at its test with "unknown record kind".
A project whose adapter has no planting (no `planted`, `truth`, `hit` or `baseline`) offers only its own
kinds, and usually `reasoning`. Checked on load: an empty `OFFERED`, or a name the project does not have,
stops the engine.

### `replications()`

Returns published findings the project wants written as hypotheses and tested on its data, as
`[{"rid": str, "text": str, "source": str}, ...]`. Each is queued as a question of kind `replicate` (id
`rep:RID`) at every `run` and `seed`. A cell of kind `replicate` gives each of its requests its own finding,
and tells the model not to improve, vary or combine it. A replication counts as a try like any other.

### `questions()`

Returns the project's own unexplained observations, as `[{"qid": str, "text": str, "trigger": {...}},
...]` (`trigger` optional, any JSON). Each is queued once as an `explain-observation` question, and an
`explain-observation` cell asks a model to propose hypotheses that would tell what it is.

## The test

These settings decide how a recovery is measured: at what strengths things are planted, how the
threshold is set, how the false rate is measured, and what counts as a gap. How the pieces fit is set
out in [hypotheses.md](hypotheses.md#the-life-of-a-recovery); this section gives each setting.

### Summary

| Name | Type | Default |
|---|---|---|
| `STRENGTHS` | tuple of float | `(0.3, 1.2, 4.8, 19.0, 75.0, 300.0)` |
| `RATE` | float | `0.1` |
| `CAL_RATE` | float or None | `None` (uses `RATE`) |
| `GAP_DETECTOR` | float | `0.5` |
| `GAP_BASELINE` | float | `0.2` |
| `CONTROL_SPLIT` | `"arrangement"`, `"block"` or `"crossed"` | `"arrangement"` |
| `SCREEN` | dict or None | `None` (off) |
| `REFERENCE` | path or None | `None` |

### `STRENGTHS`

The strengths at which every recovery's `plant` is run, on every test block. Units are whatever the
hypothesis defines (its `strength_unit`); the brief tells models to "make 10 roughly just detectable to a
good detector" and quotes the first and last strength. Give them in increasing order: the gap rule pools
"this strength and every higher one", and the brief quotes `STRENGTHS[0]` to `STRENGTHS[-1]`.

Each trial is stored under its index and value (`"I:STRENGTH"`), and its seed comes from the index. So
adding a strength at the end runs only the new one; inserting one in the middle moves the indices after
it and reruns those.

When to change: the default spans three orders of magnitude in factors of four, for a project that does
not yet know its scale. Once the gap of a known-good seed is seen, narrow the range around it so more of
the trials fall where detectors and the baseline differ.

### `RATE`

The false rate the project accepts, as a share of **control runs**. One control run is one control
arrangement of one block, searched as a real block would be. It is used three ways:

- unless `CAL_RATE` is set, the threshold is the score over which at most `RATE` of the calibration runs go
  (`stats.threshold`: `floor(RATE * runs)` runs are allowed strictly over it);
- the false-rate verdict compares the held-out runs' rate with `RATE` (`stats.verdict`);
- the brief quotes it.

A run counts as "over" if any of its detections scores over the threshold, so `RATE` is a rate per run (per
block-sized search), not per detection. The false-candidate count (all detections over, summed) is
recorded beside it.

Showing a rate takes many held-out runs. The verdict is "shown" when the 95% Poisson upper bound on the
held-out rate is at or under `RATE`, "failed" when the lower bound is over it, and "insufficient"
otherwise. With none over, the runs needed are `ceil(-ln(0.05) / RATE)` (`stats.runs_needed`):

| `RATE` | Held-out runs needed with none over | With 1 over | With 2 over |
|---|---|---|---|
| 0.1 | 30 | 48 | 63 |
| 0.05 | 60 | 95 | 126 |
| 0.01 | 300 | 475 | 630 |

How many held-out runs a test has depends on `CONTROL_SPLIT` and `TEST_BLOCKS`.

### `CAL_RATE`

The share of calibration runs allowed over the threshold, if stricter than `RATE`. Default `None`, which
uses `RATE`. Checked on load: a number above 0 and at most `RATE`.

Why it exists: with the threshold set at `RATE` on calibration runs, the held-out runs come out over it at
about `RATE` too, and the upper bound of a rate measured at exactly the target is above the target however
many runs there are. The verdict then stays "insufficient". Setting `CAL_RATE` below `RATE` (0.05 against
0.1, say) makes the held-out rate land under `RATE`, so with enough runs it can be shown. The cost: a
stricter threshold also lowers what detectors find, so gaps shrink. The verdict is still judged against
`RATE`. The baseline's cut is set at `CAL_RATE` too, so the comparison stays fair.

### `GAP_DETECTOR` and `GAP_BASELINE`

A strength is in the gap when, at that strength (`Engine.gap`):

1. the detector finds at least `GAP_DETECTOR` of the planted items (default 0.5),
2. the baseline finds at most `GAP_BASELINE` of them (default 0.2), and
3. the detector's share pooled over that strength and every higher strength tested is also at least
   `GAP_DETECTOR`.

The third condition stops one strength's handful of trials crossing the line by luck when the detector
finds about the same at every strength. A real detector finds no less as a planting grows stronger, so it
costs a real detector nothing.

"Finds" means: some detection on the item scores over the threshold (the baseline: over its cut), and no
detection on the same place scored over it in the plain, unplanted data (`_found`). An item either method
already had on the plain data is not counted as found by it.

Raise `GAP_DETECTOR` to demand more of a detector; lower `GAP_BASELINE` to demand that the method truly
misses the thing. Both are quoted in the brief.

### `CONTROL_SPLIT`

How the control runs are divided between setting the threshold (calibration) and measuring the false rate
(held out), so a threshold is never tested on the runs that set it (`Engine.split`, `Engine.crossed`).

| Value | Threshold set on | False rate measured on | Held-out runs from `B` blocks with `C` controls each |
|---|---|---|---|
| `"arrangement"` | the even-numbered control runs of every block | the odd-numbered runs of the same blocks | `B * floor(C / 2)` |
| `"block"` | every control run of the even-numbered blocks | the first control run of each odd-numbered block | `floor(B / 2)` |
| `"crossed"` | each half of the blocks (even, odd) | one run of every block, judged at the threshold the *other* half set; the arrangement used turns every second block | `B` |

(Even and odd refer to positions in the list, counting from 0.)

- `"arrangement"` is cheap and gives the most held-out runs, but they come from the same blocks the
  threshold was set on, so they are not independent: a threshold that does not carry to other blocks of
  the class passes unseen. Treat its verdict as screening.
- `"block"` measures the false rate on blocks the threshold never saw, which is what a claim about the
  whole class needs, but uses few runs.
- `"crossed"` holds every block out once and tests every arrangement, so it also shows a detector that
  responds to one arrangement more than the others. The threshold reported, and used for shares and the
  search, is the one set on the even blocks.

In practice: a project using `"arrangement"` set thresholds on ten blocks of one source, then found 39 to
45 of 120 runs of other blocks over a threshold meant to allow 10%. Another found one control arrangement
unlike the real data sat only among the held-out runs. `"crossed"` was added after those.

Recorded per stage: `false_rate.unit` names the split, and `over_by_arrangement` counts, for each control
arrangement, the blocks whose run of it was over the threshold. One arrangement far above the others
means that arrangement differs from real data in a way the detector sees.

### `SCREEN`

A cheap first pass before the full test. Default `None` (off). When set, it is a dict with exactly these
keys:

| Key | Type | Meaning |
|---|---|---|
| `strengths` | tuple | some of `STRENGTHS` (each must be in it) |
| `blocks` | int | how many of the main class's test blocks to screen on: 1 to `TEST_BLOCKS`, or 2 to `TEST_BLOCKS` with the `"block"` or `"crossed"` split |
| `audit_every` | int | 0 for never; otherwise one in this many screened-out hypotheses, chosen by a hash of its id, is tested in full anyway |

A hypothesis whose detector finds under `GAP_DETECTOR` at every screen strength is "screened out (not
fully tested)" and goes no further. The screen's trials use the same seeds as the full test's, and are
stored in the same stage folder, so a hypothesis that passes reruns nothing the screen did. A screen is
not a gate: `accept()` is not asked of it. A screened-out hypothesis still counts as tried.

Use it when a full test is expensive and most proposals fail. Keep `audit_every` above 0 so the screen's
misses can be counted.

### `REFERENCE`

A path (absolute, or relative to the domain file's folder) of a `signal.py` the project wrote, planting
what it truly wants found. Default `None`. Checked on load: the file must exist.

When set, every recovery that passes its required classes is also run, at its own threshold and cut, on
the reference planting in each required class (`Engine.reference_tests`). The reference planting is the
same for every hypothesis (seeded as `"reference"`, not by the hypothesis), and the detector's plain and
control runs are reused from its own stage, so only the trials run. The result is kept as the
`reference` stage. What happens next depends on `REFERENCE_GATE`.

Why: a detector can show a gap on a shape it planted itself while finding nothing the project is after.
In practice one project had four hypotheses with gaps on their own faint shapes, none of which found
anything of the kind the project was looking for.

The guard is applied to the reference signal too; one it refuses stops the hypothesis.

## Gates

Gates decide whether a hypothesis goes on to its next stage.

### Summary

| Name | Type | Default |
|---|---|---|
| `REQUIRED` | sequence of class names | `(CLASSES[0],)` |
| `REPLICATE` | sequence of class names | the `REQUIRED` classes |
| `FALSE_RATE_GATE` | `"record"`, `"stop_failed"` or `"must_show"` | `"stop_failed"` |
| `REFERENCE_GATE` | `"record"` or `"must_gap"` | `"record"` |
| `SEARCH` | `"where_gap"` or `"all"` | `"where_gap"` |
| `accept(cls, stage)` | function | accepts everything |
| `feasible(engine, h)` | function | everything is feasible |

### `REQUIRED`

The classes in which a gap must show (and pass the gates) before anything goes further. Default: the main
class alone. Classes are tested in `CLASSES` order; the first required class that does not pass stops the
loop, so later classes are not tested. Classes that are not required are tested and recorded, but do not
stop anything. Checked on load: every name must be in `CLASSES`, and the list must not be empty.

Write a tuple with a trailing comma: `REQUIRED = ("night",)`. A bare string `("night")` is a string, read
character by character, and fails the load check.

### `REPLICATE`

The classes in which the independent version (another model's `signal.py`, written from the idea's words
alone) must confirm the gap. Default: the required classes. Checked on load: every name must be in
`REQUIRED`. An empty tuple replicates nowhere: the independent stage is skipped and every outcome and lead
says "unreplicated".

The gap counted in a replicated class is the set of strengths where the original gap and the independent
version's gap both hold.

### `FALSE_RATE_GATE`

What the held-out false-rate verdict blocks, in each class (`Engine.passes_gate`):

| Value | Passes when the verdict is |
|---|---|
| `"record"` | anything (the verdict is recorded only) |
| `"stop_failed"` | `"shown"` or `"insufficient"` |
| `"must_show"` | `"shown"` only |

`"must_show"` is the strict choice, and needs enough held-out runs to show `RATE` (see the table under
[`RATE`](#rate)); with too few, every hypothesis stops at "gap, but its false rate is not yet shown". A
non-required class that fails the gate does not stop the hypothesis, but is not searched.

### `REFERENCE_GATE`

What a missed reference does. `"record"` (default) keeps the reference stage beside the result and goes
on. `"must_gap"` stops a hypothesis with no gap on the reference in any required class, with the outcome
"gap, but no gap on the project's reference signal in CLASS", before its independent version is asked
for. Hypotheses stopped this way are used as parents for "mutate" and "combine" only when no other
hypothesis has a gap.

### `SEARCH`

Which classes the detector searches once the gap is confirmed (`Engine._recovery`):

- `"where_gap"` (default): classes whose stage passed the gate and showed a gap;
- `"all"`: every tested class whose stage passed the gate, gap or not.

The search runs the detector on **every** block of each chosen class (not only the test blocks), in the true
arrangement, at that class's threshold. What scores over is a lead, recorded as exploratory.

### `accept(cls, stage)`

The project's own acceptance of one class's stage. Called with the class name and the stage's result dict
(`Engine.recovery_stage`'s `out`, which includes `false_rate`, `baseline_false_rate`, `gap`,
`by_strength`, `threshold` and `tried`). Return `None` (or anything false) to accept, or a string saying
why not. A refusal stops the hypothesis as the gate does, with the outcome "gap, but the project does not
accept it in CLASS (REASON)".

It is asked only of a class's full stage: not of the screen, the independent version or the reference.

`stage["tried"]` is `{"kind": n, "class": {cls: n}}`, the number of hypotheses of this kind tried so far,
this one included (`Engine.tried`). Use it for a bar that rises with the number of tries. An example that
refuses a stage whose false candidates per run are too many:

```python
def accept(cls, stage):
    fc = stage["false_rate"].get("false_candidates", {})
    if (fc.get("upper95") or 0) > 0.5:
        return f"up to {fc['upper95']} false candidates a run; the project can review 0.5"
    return None
```

### `feasible(engine, h)`

The project's check that a model's proposal can be judged at all, before any test. `h` is
`{"record": kind, "idea": dict, "sources": {role: source}}`. Return `None` if it can, or a string saying why
not ("too few events in a block to tell: about 3 expected, 200 needed").

It may run the proposal's code on synthetic blocks through `engine.call_blocks`, read the proposal's own
figures, or count (never score) on a stretch of real data set aside for this alone and kept out of every
block, seal and final test. It must not look at the test blocks.

When it is asked: only for answers taken from models (`Engine.take`, and the check before a first answer
is accepted). A refused answer is sent back to its model once, told why; a second refusal is recorded as
failed at stage `feasible`, reaches no data, and does not count as tried. It is asked once per version of
the code (cached by a hash of the record, the sources and the question). It is **not** asked by `test DIR`
or `seed`.

## Project-defined kinds and hooks

### Summary

| Name | Type | Default |
|---|---|---|
| `EXPERIMENTS` | dict | `{}` |
| `measures(stage, done)` | function | none |
| `ready()` | function | none |

### `EXPERIMENTS`

Kinds of record of the project's own, beyond the engine's `recovery`, `observation` and `reasoning`. A
dict from kind name to a dict with:

| Key | Type | Meaning |
|---|---|---|
| `roles` | dict `{role: function name}` | the code files a hypothesis of this kind has (`ROLE.py`), and the function each must define |
| `evaluate` | function `(engine, ctx) -> dict` | how the project evaluates one hypothesis |
| `describe` | str | one line for the brief's list of kinds |

`evaluate` receives the engine and a context dict:

| Key | Value |
|---|---|
| `folder` | the hypothesis folder (`Path`) |
| `hid` | its id |
| `record` | the kind |
| `sources` | `{role: source}` |
| `by_class` | `{cls: [the first TEST_BLOCKS blocks]}` |
| `workers` | how many workers to run at once |
| `tried` | `{"kind": n, "class": {cls: n}}` |

It must return a dict with `"outcome"` (any string; written as the outcome) and optionally `"stages"` (a dict
of JSON-serialisable stage results, kept in the register row). A failure inside `call_blocks` (a role
that raises, returns something that is not JSON of finite numbers, runs out of time, or a worker that will
not start) raises the engine's `Failed`, and the hypothesis is recorded as failed at the stage named by the
kind. Any other exception raised by `evaluate` itself stops the command with a traceback and records
nothing, so let `call_blocks` failures pass through and avoid raising your own.

To run the roles on data, `evaluate` calls `engine.call_blocks(record, sources, blocks, role, workers=None,
at=None, controls=True)`, which runs one role on each block in the sandbox, in the true arrangement and
every control, and returns `[{"block", "true", "controls": [...], "true_costs": [...]}, ...]` in block
order. Each value is what the role returned, kept to JSON (numbers, strings, lists, dicts; see
[adapter.md](adapter.md#what-goes-back-to-the-engine)). With `at`, a function `block -> [JSON value, ...]`,
the role is asked once per place, in order, in one worker, on the adapter's `view(state, plain, key, at)`,
and `"true"` is the list of answers. `controls=False` asks no controls.

Checked on load: a kind may not be named `recovery`, `observation` or `reasoning`, and a role may not be
named `signal`, `detector` or `measure` (the worker treats those its own way).

A minimal example, a statistic compared between the true arrangement and the controls:

```python
def _spread(engine, ctx):
    got = engine.call_blocks(ctx["record"], ctx["sources"], ctx["by_class"]["quiet"], "stat", ctx["workers"])
    diffs = [g["true"]["value"] - sum(c["value"] for c in g["controls"]) / len(g["controls"]) for g in got]
    return {"stages": {"quiet": {"diffs": diffs}}, "outcome": "measured"}


EXPERIMENTS = {"spread": {"roles": {"stat": "stat"}, "evaluate": _spread,
                          "describe": "a statistic of the data, true against controls"}}
```

A hypothesis of this kind is a folder with `idea.json` (`"record": "spread"`) and `stat.py` defining
`stat(view)`.

### `measures(stage, done)`

The project's own measures of a recovery stage, recorded beside the engine's. Called for every recovery
stage (each class, the screen, the independent and reference stages) with the stage's result dict and the
list of per-block results. Return any JSON-serialisable value, or `None` for nothing; it is stored as the
stage's `project_measures` and in its ledger row. Use it for what the engine does not count: false
candidates a day, alerts a week.

### `ready()`

A check before a live run asks any model. Called once at the start of `run --live` (with a provider, not
`--generator manual`). Raise an exception to stop the run: a missing data file, a stale index, a setting
not yet chosen. It is not called by `seed`, `test`, `collect`, a dry `run`, or a run given its own `ask`
function.

## Models

### Summary

| Name | Type | Default |
|---|---|---|
| `PROPOSERS` | tuple of model ids | `("claude-opus-5-5", "claude-sonnet-5-5")` |
| `MEMORY` | `"balanced"` or `"register"` | `"balanced"` |
| `PUBLISH` | bool | `False` |
| `RECEIVE` | bool | `True` |

### `PROPOSERS`

The models asked for hypotheses, as the ids the generator takes (`claude -p --model ID`, or the API's model
id). Requests come in cells of `2 * len(PROPOSERS)`: each proposer is asked once with the register (every
earlier result) and once without, for the same task, in an order shuffled by the cell's number. A cell
is frozen at its first request (`OUT/cells/NNNNN.json`), so results arriving during it change nothing in
it.

The independent version and the critic are asked of `models.other_model(proposer)`, which picks between
the two default ids whatever `PROPOSERS` holds. A project using other models should check that function.

### `MEMORY`

- `"balanced"` (default): half of each cell is asked without the register, so the register's worth can be
  measured by comparing the two halves.
- `"register"`: every request sees the register. For a project with too few tries to spend half of them on
  proposers who cannot see what already failed. It then adds nothing to the measure of memory.

### `PUBLISH`

Whether this project's hypotheses are written, in words, to the shared findings file for other projects'
proposers to read (`Engine.publish`). Off by default. What goes: the idea, the outcome (negative ones too;
not code failures), the measures and, when its numbers matched, the proposer's interpretation marked as
such. Block names and paths are scrubbed from the text; data, blocks and leads never go. The file is
`findings.jsonl` in the shared state folder (`models.STATE`, which the environment variable
`RESEARCH_STATE` can move).

### `RECEIVE`

Whether this project's requests show other projects' latest published findings (up to 12), labelled as
measured on their data. Default `True`. With nothing published, it shows "(none yet)".

## Limits and sandbox

### Summary

| Name | Type | Default |
|---|---|---|
| `SANDBOX` | `"unshare"` or `"none"` | `"unshare"` |
| `IMPORTS` | set or tuple of module names | `guard.BASE_IMPORTS` |
| `CALL_S` | number (seconds) | `120` |
| `MEM_GB` | number (GB) | `6` |
| `OP_S` | number (seconds) | `3600` |
| `WORKERS` | int | `2` |

### `SANDBOX`

- `"unshare"`: the worker runs in new user, mount, network and process namespaces (`unshare --user
  --map-root-user --net --mount --pid --fork`), then hides the file system and locks itself in. Needs
  Linux with unprivileged user namespaces (WSL has them).
- `"none"`: no sandbox. Allowed only when the environment variable `RESEARCH_UNSANDBOXED=1` is set (checked
  on load), and never for a live run (`Engine.run` refuses). For tests of trusted code only.

Any other value is refused when the first worker starts.

### `IMPORTS`

The modules hypothesis code may import. Default `guard.BASE_IMPORTS`:
`{"math", "itertools", "collections", "functools", "heapq", "statistics", "dataclasses", "typing",
"bisect", "numpy"}`.

It is used twice, and both matter:

1. **The guard** allows an `import X` or `from X import ...` only when `X`'s first dotted part is in the set.
2. **The worker** imports every name in the set before the files are hidden, since nothing can be imported
   from a hidden folder afterwards. numpy's lazily loaded parts (`numpy.fft`, `numpy.linalg`,
   `numpy.polynomial`, `numpy.random`, `numpy.ma`) are always preloaded.

So to allow `scipy.signal`, give both the top-level name (for the guard) and the submodule (for the
preload): `IMPORTS = guard.BASE_IMPORTS | {"scipy", "scipy.signal"}`. Setting `IMPORTS` replaces the
default rather than adding to it, so start from the default as shown (the domain may `import guard`
only if the engine's folder is on its path; writing the set out in full is simpler). The adapter's own
`IMPORTS` preloads modules but does **not** widen what the guard allows.

Hypothesis code runs with no threads or processes allowed, so a library call that starts a thread fails
with "Resource temporarily unavailable". `scipy.fft` does; `numpy.fft` does not. Tell proposers in
`BRIEF_CODE` which to use.

### `CALL_S`

The time limit, in seconds, on each call of hypothesis code: one `plant`, one `detect`, one `measure`, one
call of a project role. Each call runs in its own forked child, killed when its wall-clock time passes
`CALL_S`; its CPU time is also limited to `CALL_S + 1`. Quoted in the brief. Part of every stored result's
key.

When a call runs out of wall-clock time while using under half its CPU allowance, the computer was busy
rather than the code slow: the block is run once more after 60 seconds (`Contended`). A second time stops
the stage.

### `MEM_GB`

The address-space limit, in GB, on each call's child (`RLIMIT_AS`). Quoted in the brief. Part of every
stored result's key. A call that goes over ends with "no answer (... its memory limit, or it ended
itself)".

### `OP_S`

How long the engine waits for one answer from a worker, in seconds: a whole trial (plant, the baseline
and the detector) is one answer. Past it, the worker is killed and the stage fails. Loading a block has
its own fixed limit of 600 seconds (`STARTUP_S`). Not part of any key.

### `WORKERS`

How many workers run at once, each on one block. Default 2. Each may use up to `MEM_GB` per call. It
changes how long a test takes, not its result. Checked on load: a whole number, 1 or more (not a bool).

## Checks made on load

`Domain.__init__` raises `engine.Failed` (printed as "stopped: ..." by the command line, exit status 2)
when:

| Check | Message |
|---|---|
| a required name is missing (`NAME`, `OUT`, `ADAPTER`, `CLASSES`, `blocks`, `BASELINE`, `BRIEF_INTRO`, `BRIEF_DATA`, `BRIEF_CODE`, `BRIEF_GOOD`, `VIEWPOINTS`, `ASSUMPTIONS`) | `the domain PATH defines no NAME` |
| `SEARCH` is not `"where_gap"` or `"all"` | `SEARCH is ...: 'where_gap' or 'all'` |
| `FALSE_RATE_GATE` is not one of the three | `FALSE_RATE_GATE is ...: one of (...)` |
| `REQUIRED` or `REPLICATE` names a class not in `CLASSES` | `REQUIRED or REPLICATE names classes the domain does not have: [...]` |
| `REQUIRED` is empty | `REQUIRED is empty: a gap must show somewhere before anything goes further` |
| `REPLICATE` names a class not in `REQUIRED` | `REPLICATE names classes not in REQUIRED: [...]` |
| `CONTROL_SPLIT` is not one of the three | `CONTROL_SPLIT is ...: one of (...)` |
| `SCREEN` has other keys, strengths not in `STRENGTHS`, blocks out of range, or a bad `audit_every` | `SCREEN is ...`, `SCREEN's strengths must be some of STRENGTHS ...`, `SCREEN's blocks must be a whole number from N to TEST_BLOCKS ...`, `SCREEN's audit_every must be a whole number, 0 for never` |
| an `EXPERIMENTS` kind is named `recovery`, `observation` or `reasoning` | `EXPERIMENTS names the engine's own kinds: [...]` |
| an `EXPERIMENTS` role is named `signal`, `detector` or `measure` | `EXPERIMENTS uses the engine's own role names [...]` |
| `OFFERED` is empty or names a kind the project lacks | `OFFERED is empty: ...` or `OFFERED names kinds the project does not have: [...]` |
| `CAL_RATE` is not a number above 0 and at most `RATE` | `CAL_RATE is ...: a share of calibration runs above 0 and at most RATE ...` |
| `REFERENCE` is not an existing file | `REFERENCE is ...: no such signal.py (a path from the domain's folder)` |
| `REFERENCE_GATE` is not `"record"` or `"must_gap"` | `REFERENCE_GATE is ...: one of (...)` |
| `MEMORY` is not `"balanced"` or `"register"` | `MEMORY is ...` |
| `KINDS` is empty or names an unknown kind | `KINDS is ...: a cycle of the engine's kinds of request, [...]` |
| `WORKERS` is not a whole number of 1 or more | `WORKERS is ...: a whole number of workers run at once, 1 or more` |
| `SANDBOX` is `"none"` without `RESEARCH_UNSANDBOXED=1` | `SANDBOX 'none' runs model code unsandboxed: ...` |

Not checked on load, and checked later or never:

- `blocks()` listing a held-out block: refused when a class's blocks are first asked for.
- An unknown `SANDBOX` value: refused when the first worker starts.
- The adapter giving fewer than two control arrangements: refused when a worker loads a block ("at least
  two are needed, one to set a threshold and one to test it").
- `STRENGTHS` order, `RATE`, `GAP_DETECTOR`, `GAP_BASELINE`, `TEST_BLOCKS`, `CALL_S`, `MEM_GB`, `OP_S`
  values, `IMPORTS` contents, `DEPENDS` paths, `PROJECT`, `PYTHON`: not checked. A missing `DEPENDS` file
  raises when keys are first computed; a bad `PYTHON` fails when the first worker starts.
- Whether `BRIEF_CODE` matches the adapter: never checked. Run a seed to find out.

## What changes rerun stored results

Each block's runs are stored with a key, and a stored block whose key no longer matches is run again
(`Engine.stage_key`, `Engine.baseline_key`, `Engine._seed_basis`).

| Change | Reruns |
|---|---|
| a hypothesis's code | that hypothesis's stages |
| a block's file contents (its `fingerprint`) | that block, in every hypothesis that runs it again |
| the adapter, `DEPENDS` files, `worker.py` | everything, including the kept baseline |
| the engine's trial code (`Engine._seed_of`, `block_tests`, `block_measures`) | every hypothesis's stages (not the kept baseline) |
| `CALL_S`, `MEM_GB`, `IMPORTS`, `SANDBOX`, the worker's Python or numpy version | everything |
| a strength added at the end of `STRENGTHS` | only that strength's trials |
| a strength inserted earlier | the trials whose index moved |
| the brief, `VIEWPOINTS`, gates, `RATE`, `CAL_RATE`, `GAP_*`, `CONTROL_SPLIT` | no block runs (the analysis uses the stored runs); but any change to the domain file reruns `seed` for every seed, reusing stored blocks whose keys still match |
| `OP_S`, `WORKERS` | nothing |

## A minimal domain

This is everything a domain must define, for the engine's own example adapter
(`research/example/adapter.py`: a row of 512 sensors read 16 times). It uses every default.

```python
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"                    # DATA/quiet/00/readings.npy, DATA/quiet/01/readings.npy, ...

NAME = "sensor-row"
OUT = HERE / "out"
ADAPTER = HERE / "adapter.py"
CLASSES = ("quiet",)


def blocks(cls):
    found = [str(p) for p in (DATA / cls).iterdir() if (p / "readings.npy").is_file()]
    return sorted(found, key=lambda b: hashlib.sha256(b.encode()).hexdigest())


BASELINE = "the project's method (a sensor far above the rest in any one reading)"
VIEWPOINTS = ("signal processing", "statistics")
ASSUMPTIONS = ("a thing shows in one reading", "it stays at one sensor")
BRIEF_INTRO = "# Proposing something the sensor row's method misses\n\nThe method flags a sensor far above the rest in one reading."
BRIEF_DATA = "A block is 512 sensors read 16 times in order, unit noise."
BRIEF_CODE = """signal.py defines plant(view, rng, strength). view is {"readings": numpy float32 (16, 512)}.
Change view["readings"] in place. Return 1 to 50 dicts {"x": sensor at reading 0, "v": sensors moved a reading}.

detector.py defines detect(view): the same view (perhaps in a wrong order), returning up to 1000
{"x": sensor, "epoch": reading, "score": s}. A detection lies on a planted thing when its sensor is within 2
of where the thing was at that reading."""
BRIEF_GOOD = "Something the method would not see, with a reason it might be real."
```

With ten or more blocks this runs as is. It has no held-out blocks, no seeds, and the default test
(six strengths from 0.3 to 300, threshold at 10% of the even control runs, verdicts on the odd ones).

## A fuller domain, commented

A domain for the same adapter that uses most of what can be set. Every value here is a choice for this
made-up project, not a recommendation; the comments say what each does.

```python
"""Domain for a row of sensors read 16 times. Blocks are folders DATA/CLASS/YYYY-MM-DD/readings.npy."""
import hashlib
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("SENSOR_DATA", "/srv/sensor-row")).resolve()
FINAL_FROM = "2026-10-01"                 # every block from this date on is kept for the final test

# --- identity and data -----------------------------------------------------------------------------
NAME = "sensor-row"
OUT = HERE / "out"
ADAPTER = HERE / "adapter.py"
SEEDS = HERE / "seeds"                    # seeds/<name>/idea.json, signal.py, detector.py
DEPENDS = (HERE / "method.py",)           # the adapter imports the project's method from here
PROJECT = HERE                            # so the worker can import method.py
CLASSES = ("quiet", "noisy")              # the main class first
TEST_BLOCKS = 40                          # 40 runs held out under "crossed": enough to show 0.1 with none over


def block_key(block):
    p = Path(block)
    return f"{p.parent.name}/{p.name}"    # "quiet/2026-03-14": unique, and the same wherever DATA is mounted


def held_out(block):
    return Path(block).name >= FINAL_FROM  # ISO dates compare as strings


def blocks(cls):
    found = [str(p) for p in (DATA / cls).iterdir() if (p / "readings.npy").is_file()]
    kept = [b for b in found if not held_out(b)]
    # a stable spread-out order: the first TEST_BLOCKS are not all from one month
    return sorted(kept, key=lambda b: hashlib.sha256(block_key(b).encode()).hexdigest())


# --- the brief ------------------------------------------------------------------------------------
BASELINE = "the project's method (a sensor far above the rest in any one reading)"
VIEWPOINTS = ("signal processing", "statistics", "an engineer asked 'what would I build?'")
ASSUMPTIONS = ("a thing shows in one reading", "it stays at one sensor", "each reading stands alone")
BRIEF_INTRO = """# Proposing something the sensor row's method misses

You are one of the proposers of this project's research engine. The method flags a sensor that reads far
above the rest in any one reading. Propose something real that it would miss, and how to find it."""
BRIEF_DATA = """A block is one day: 512 sensors read 16 times in order, noise of unit scatter. Noisy days also have
interference spikes, one reading at one sensor each."""
BRIEF_CODE = """signal.py defines `plant(view, rng, strength)`. `view` is {"readings": numpy float32 (16, 512)}.
Change view["readings"] in place. Return a list of 1-50 dicts {"x": sensor at reading 0, "v": sensors moved a
reading}.

detector.py defines `detect(view)`: the same view (readings perhaps in a wrong order; do not change them in
place), returning up to 1000 {"x": sensor, "epoch": reading, "score": s}, numbers only, higher more
confident. A detection lies on a planted thing when its sensor is within 2 of where the thing was at that
reading.

measure.py, for an observation, defines `measure(view)`, returning one finite number.

Use numpy.fft, not scipy.fft (threads are not allowed)."""
BRIEF_GOOD = "Not a better single-reading detector. Something the method would not see, with a reason it might be real."
OFFERED = ("recovery", "observation", "reasoning", "spread")   # every kind here, written out


def questions():
    # an observation the project cannot explain, offered to "explain-observation" requests
    return [{"qid": "q-dawn", "text": "Sensors 200 to 220 read high in the first two readings of most days. Why?"}]


# --- the test -------------------------------------------------------------------------------------
STRENGTHS = (1.0, 2.0, 3.0, 5.0, 8.0, 16.0)   # increasing; in the planting's own units
RATE = 0.1                                # at most one control run in ten may have anything over
CAL_RATE = 0.05                           # thresholds set stricter, so the held-out rate can be shown under RATE
GAP_DETECTOR, GAP_BASELINE = 0.5, 0.2
CONTROL_SPLIT = "crossed"                 # every block held out once, every arrangement tested
SCREEN = {"strengths": (3.0, 8.0), "blocks": 6, "audit_every": 10}
REFERENCE = "reference/signal.py"         # what the project truly wants found, relative to this file

# --- gates ----------------------------------------------------------------------------------------
REQUIRED = ("quiet",)                     # note the comma
REPLICATE = ("quiet",)
FALSE_RATE_GATE = "stop_failed"
REFERENCE_GATE = "record"
SEARCH = "where_gap"


def accept(cls, stage):
    # a bar that rises with the number of tries: a Bonferroni-like cut on false candidates
    tried = stage["tried"]["kind"]
    fc = stage["false_rate"].get("false_candidates", {})
    if (fc.get("upper95") or 0) > 1.0 / tried ** 0.5:
        return f"false candidates up to {fc['upper95']} a run, over the bar for {tried} tries"
    return None


def feasible(engine, h):
    # refuse a detector that would return nothing ever, before it touches data (reads its source only)
    src = h["sources"].get("detector", "")
    if h["record"] == "recovery" and "score" not in src:
        return "the detector never sets a score"
    return None


def measures(stage, done):
    # the project's own figure: false candidates a day, from the engine's per-run count
    fc = stage["false_rate"].get("false_candidates", {})
    return {"false_candidates_a_day": fc.get("per_run")}


# --- a kind of the project's own ----------------------------------------------------------------
def _spread(engine, ctx):
    got = engine.call_blocks(ctx["record"], ctx["sources"], ctx["by_class"]["quiet"], "stat", ctx["workers"])
    diffs = [g["true"]["value"] - sum(c["value"] for c in g["controls"]) / len(g["controls"]) for g in got]
    return {"stages": {"quiet": {"diffs": diffs}}, "outcome": "measured"}


EXPERIMENTS = {"spread": {"roles": {"stat": "stat"}, "evaluate": _spread,
                          "describe": "a statistic of the data, true against controls"}}


def ready():
    # stop a live run before any model is asked if the data are not there
    if not any((DATA / "quiet").iterdir()):
        raise RuntimeError(f"no quiet blocks under {DATA}")


# --- models ---------------------------------------------------------------------------------------
PROPOSERS = ("claude-opus-5-5", "claude-sonnet-5-5")
MEMORY = "balanced"
PUBLISH = False
RECEIVE = True

# --- limits and sandbox ---------------------------------------------------------------------------
SANDBOX = "unshare"
IMPORTS = {"math", "itertools", "collections", "functools", "heapq", "statistics", "dataclasses",
           "typing", "bisect", "numpy"}
CALL_S, MEM_GB, OP_S = 60, 2, 1800
WORKERS = 4
```

Notes on the choices above:

- `SCREEN["blocks"]` is 6, which is within 2 to `TEST_BLOCKS` as the crossed split requires.
- `REFERENCE` must exist next to the domain, or loading fails.
- `accept` sees the stage before the project's gate is applied, so `stage["gate"]["passes"]` is the
  engine's gate alone.
- `feasible` here only reads the source. A real check would usually run the code on synthetic data
  through `engine.call_blocks`, or count on data set aside for it.
