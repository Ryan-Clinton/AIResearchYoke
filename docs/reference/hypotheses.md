# Reference: hypotheses

A hypothesis is one proposal about a project's data, with the code that tests it. Models write them;
people write them by hand as seeds. Every one, whoever wrote it, goes through the same guard, the same
sandbox and the same stages, and its result is kept whether it worked or not.

This page covers what a hypothesis is on disk, what each kind of record contains, the code a model
writes and its signatures, the answer format the engine reads, what the guard refuses, seeds, and the life
of a hypothesis through its stages, with every outcome the engine writes. The settings named here are in
[domain.md](domain.md); the functions the code runs against are in [adapter.md](adapter.md). The
statistics of each stage are derived in [statistics.md](statistics.md), every field of the register and
ledger is in [records.md](records.md), and asking models is covered in
[../guides/live-runs.md](../guides/live-runs.md).

References are to `research/engine.py` unless another file is named.

## Contents

- [Kinds of record](#kinds-of-record)
- [A hypothesis on disk](#a-hypothesis-on-disk)
- [idea.json](#ideajson)
- [The code: roles and signatures](#the-code-roles-and-signatures)
- [The answer format](#the-answer-format)
- [What the guard refuses](#what-the-guard-refuses)
- [Seeds](#seeds)
- [The life of a hypothesis](#the-life-of-a-hypothesis)
- [The life of a recovery](#the-life-of-a-recovery)
- [Outcomes](#outcomes)
- [What a stage records](#what-a-stage-records)
- [Failures and their messages](#failures-and-their-messages)
- [How many were tried](#how-many-were-tried)
- [Follow-ups: independent version, lessons, critic](#follow-ups-independent-version-lessons-critic)
- [Commands](#commands)

## Kinds of record

| Record | Code files (role: function) | What is measured |
|---|---|---|
| `recovery` | `signal.py`: `plant`; `detector.py`: `detect` | whether the detector recovers, each thresholded for the same target false rate, plantings the project's own method misses (a gap) |
| `observation` | `measure.py`: `measure` | one number from the plain data, in the true arrangement less its mean over the control arrangements, with a bootstrap 95% interval |
| `reasoning` | none | nothing: an argument, which a critic can make "argued" or "argued against", never "supported" |
| a project's own kind | the roles named in the domain's `EXPERIMENTS` | whatever the project's `evaluate` function measures |

A recovery is the engine's main kind. It asks a specific question: is there something the project's
method misses that this detector finds? The planting stands for the thing; the detector must find it
knowing nothing of what was planted; the baseline is the project's own method, run on the same plantings;
both are thresholded by the same rule, for the same target false rate, on control arrangements of the same
data, and the rate each then shows on held-out controls is measured.

An observation asks: does this property of the data differ between the true arrangement and the
controls? It plants nothing.

Reasoning is kept so an argument is not lost, but it is never evidence. To be supported it must become a
computation: a new recovery or observation.

Which kinds models may write in a project is set by `OFFERED` (default: all).

## A hypothesis on disk

Each hypothesis is a folder. A model's is `OUT/hypotheses/xNNNN_KIND/` (`x0001_new`, `x0002_mutate`); a
seed's is `OUT/hypotheses/seed_NAME/`; one tested with `test DIR` stays where it is. Its id is the
folder's name.

| File | Written by | What it is |
|---|---|---|
| `idea.json` | the model's answer, or by hand | the idea in words, and how it was asked for |
| `signal.py`, `detector.py`, `measure.py`, `ROLE.py` | the model, or by hand | one file per role of its kind |
| `signal_independent.py` | another model, or by hand | the independent version of the planting (recoveries) |
| `request.md` | the engine | the request's full text, for model hypotheses |
| `answer.md` | the engine | the model's answer, whole |
| `answer_first.md` | the engine | a first answer that could not be taken, when the model was asked again |
| `independent_answer.md` | the engine | the answer that gave `signal_independent.py` |
| `result.json` | the engine | the register row of its last test |
| `stages/STAGE/SHA.json` | the engine | each block's stored runs, with its key and provenance |

The register (`OUT/register.jsonl`) has one row per test, plus note rows (`update_of`) added later (the
critic, lessons, the independent model). `Engine.register()` merges them: the last test of each id, with
its notes.

## idea.json

Fields the model writes (the answer format asks for them):

| Field | Used for |
|---|---|
| `record` | the kind; one word. Default `"recovery"` when absent in a hand-written folder |
| `name` | a few words; shown in the register, requests and published findings |
| `idea` | the idea, precisely enough for someone else to write the code from it. The independent version is written from this |
| `assumption_broken` | which assumption of the project's method it breaks |
| `why_real` | why something might produce it |
| `prior_art` | what is close, or "none known" |
| `strength_unit` | for a recovery: what strength 1 means |
| `argument` | for reasoning: added by the engine, the answer's text without its JSON block |

Fields the engine adds to a model's hypothesis, from its request (`Engine.request`):

| Field | Meaning |
|---|---|
| `kind` | the request kind: `new`, `mutate`, `combine`, `revisit`, `explain`, `explain-observation`, `replicate` |
| `viewpoint`, `assumption_key` | the cell's viewpoint and assumption |
| `parents` | ids of hypotheses shown as parents |
| `saw_register`, `memory` | whether the register was shown; `"full"`, `"parents"` (no register, but parent hypotheses) or `"none"` |
| `proposer` | the model asked, or `"by hand"` |
| `cell`, `position` | the cell number and the request's place in it |
| `cell_shown` | ids proposed earlier in the same cell, shown by name only |
| `memory_sha`, `request_sha` | hashes of the memory text and the whole request |
| `question`, `trigger` | the question answered, for explain and replicate requests |
| `first_refused` | why a first answer was not taken |
| `retaken` | when a saved answer was taken in again |

The independent request uses `name`, `idea`, `why_real` and `strength_unit` only, so those four must be
enough to write the planting from.

## The code: roles and signatures

Each role is a Python file defining one function. The worker compiles the file, executes it in a fresh
namespace (`{"__name__": ROLE}`) and calls the function, **once per call**: module-level code runs every
time, and nothing is kept between calls. Each call runs in a child process of its own:

- stdin and stdout are `/dev/null` (a `print` goes nowhere), and every other file descriptor is closed;
- it can write no file (`RLIMIT_FSIZE` 0) and start no process or thread (`RLIMIT_NPROC` 0);
- it has `MEM_GB` of address space and `CALL_S` seconds (wall-clock, and CPU just over that);
- it can import only what the guard allows and the worker preloaded (the domain's `IMPORTS`).

### `signal.py`: `plant(view, rng, strength)`

```python
def plant(view, rng, strength):
    r = view["readings"]
    e, x = int(rng.integers(0, r.shape[0])), int(rng.integers(25, r.shape[1] - 25))
    r[e, x] += strength
    return [{"x": x, "v": 0}]
```

- `view`: the adapter's view of the block in the true arrangement, built on writeable copies of the plain
  arrays.
- `rng`: a `numpy.random.Generator` (`default_rng(seed)`). The seed is a hash of the hypothesis id, the
  block's key and the strength's index (`Engine._seed_of`), so a hypothesis plants the same way on the
  same block every time, and the independent version (id `ID:independent`) plants with other seeds.
- `strength`: one of `STRENGTHS`, a float, in the hypothesis's own units (`strength_unit`).
- **Changes the view's arrays in place**, then **returns** what it planted, as the adapter's `truth()`
  expects: 1 to 50 items, JSON-serialisable (numpy scalars are converted with `float`).

Plant at a random place chosen with `rng`, and say where. Plant only in the true arrangement: there is no
planting in controls.

### `detector.py`: `detect(view)`

```python
def detect(view):
    r = view["readings"].astype(np.float64)
    ...
    return [{"x": float(x), "epoch": float(e), "score": float(z)} for ...]
```

- `view`: the adapter's view, in the true arrangement or a control, planted or not. The detector is told
  none of this, nor the seed, nor the truth, nor the plain data.
- Returns a list of detections: dicts with a numeric `"score"` (higher is more confident) and the fields
  the adapter's `hit` reads. Only the first 1000 are kept (sort by score first if you return more), and
  only fields with finite numeric values.
- The view's arrays may be read-only: copy before changing them (`astype` makes a copy).

The threshold is set by the engine from control runs: return candidates with scores, not only "sure"
ones. A detector that fires everywhere gets a high threshold and finds nothing.

### `measure.py`: `measure(view)`

- `view`: the plain data, in the true arrangement or a control.
- Returns one finite number. Anything else fails the call ("measure must return one finite number").

### A project's own roles

`ROLE.py` defines the function named in `EXPERIMENTS[kind]["roles"][ROLE]`, called with the view (and,
for `call_blocks(..., at=...)`, a view of one place). It returns JSON of finite numbers, strings, lists and
dicts (see [adapter.md](adapter.md#what-goes-back-to-the-engine)).

### `signal_independent.py`

The same signature as `signal.py`: `plant(view, rng, strength)`. Written from the idea's words alone, by a
model other than the proposer, or by hand for a seed.

## The answer format

Every request ends with the format below (`Engine.answer_format`; the kinds listed are the project's
offered kinds, and the example shown is a recovery when recoveries are offered):

````
First a JSON block:

```json
{"record": "recovery", "name": "a few words",
 "idea": "what it is, precisely enough for someone else to write the code from it",
 "assumption_broken": "which assumption of the project's method it breaks",
 "why_real": "why something might produce it", "prior_art": "what you know of that is close, or 'none known'",
 "strength_unit": "for a recovery: what strength 1 means"}
```

The "record" is exactly one word, one of: recovery, observation, reasoning.

then, each whole: for a recovery, a ```python signal block and a ```python detector block; for an
observation, a ```python measure block; for reasoning, the argument in plain text. The role's name goes on
the fence line itself, after `python`, for a recovery:

```python signal
...
```

```python detector
...
```
````

### How the engine reads an answer

`extract(answer, records)` does the following, in order:

1. **The JSON.** It finds every block opened by ` ```json ` (then optional spaces and a newline) and closed
   by the next ` ``` `. The first that parses as an object with a `"record"` key is the idea. If none
   has `"record"`, the first JSON block is used only if it parses to an object with an `"idea"` key and
   recoveries are offered; its record is then `recovery`. No JSON block at all: "the answer needs a
   ```json block".
2. **The record.** `record` is stripped and lower-cased, and must be one of the offered kinds: otherwise
   "unknown record kind 'X': ...".
3. **The code.** It finds every block opened by ` ```python ` and closed by the next ` ``` `. The label
   is the first word after `python` on the fence line. For each role of the record, the **last** block
   labelled with exactly that role's name is taken. Blocks with no label, or with another label
   (` ```python signal.py ` counts as another label), fill the roles still missing, in the record's role
   order (`signal`, then `detector`), but only if their number equals the number of roles missing
   exactly; otherwise "a recovery needs a ```python signal block (found N python blocks, ...)".
4. **Reasoning.** For a reasoning record, the answer without its first JSON block (up to 20,000 characters)
   is kept as `argument`.

Since a block ends at the next ` ``` `, code containing three backticks (in a docstring, say) is cut there.

An answer that cannot be read, or that the guard refuses, or that the project's `feasible()` refuses, is
sent back to the model once with the reason; the second answer is taken as it comes (`Engine._ask_proposal`).

The independent version's answer is read more simply: the last ` ```python ` block (labelled `signal` or
not) is the code.

## What the guard refuses

Every piece of code is checked before it runs, whoever wrote it, on every path: a model's answer, a seed,
a folder given to `test`, the independent version, the project's `REFERENCE`, and earlier hypotheses'
signals used in cross-tests (`research/guard.py`). The sandbox is the real wall; the guard catches the
plain cases early and says why. Its messages:

| Refused | Message |
|---|---|
| code that does not parse | `does not parse: ...` |
| `import X` where X's first dotted part is not in the domain's `IMPORTS` | `import X` |
| `from X import ...` likewise, or any relative import | `from X import` |
| the names `open`, `exec`, `eval`, `compile`, `__import__`, `globals`, `locals`, `vars`, `input`, `breakpoint`, `memoryview`, `setattr`, `delattr`, `getattr` | `uses NAME` |
| any attribute starting with `__`, except `__init__` and `__name__` | `reaches __ATTR` |
| the attributes `f_back`, `f_locals`, `f_globals`, `f_builtins`, `f_code`, `gi_frame`, `cr_frame`, `ag_frame`, `tb_frame`, `tb_next`, `gi_code`, `co_code`, `func_globals`, `ctypes`, `ctypeslib`, `testing` | `reaches ATTR` |
| the attributes `load`, `save`, `loadtxt`, `fromfile`, `tofile`, `memmap`, `genfromtxt`, `savetxt`, `savez`, `read_text`, `write_text`, `read_bytes`, `write_bytes` | `file access .ATTR` |
| a string constant containing `__` (other than `"__main__"`) | `a string naming a dunder` |
| no top-level function of the role's name (`plant`, `detect`, `measure`, or the project role's) | `defines no FUNCTION` |

The checks are by name, so `np.load` is refused (file access) even though it is numpy, and `np.testing`
is refused. A class with an `__init__` is allowed. The refusal is recorded as failed at stage `guard`, with
"refused: " and up to eight problems, each prefixed by its role (`detector: import os`).

## Seeds

Seeds are hypotheses written by hand: known-good ones that should show a gap, and controls that should
not. They check the domain and adapter before any model is asked, and they are the project's fixed points
when anything changes.

Layout, in the folder the domain names as `SEEDS`:

```
seeds/
  stack/
    idea.json               {"record": "recovery", "name": ..., "idea": ..., "strength_unit": ..., ...}
    signal.py               plant(view, rng, strength)
    detector.py             detect(view)
    signal_independent.py   optional: another planting of the same idea, from its words alone
  single/
    idea.json
    signal.py
    detector.py
  nothing/
    ...
```

`python engine.py --domain DOMAIN.py seed [--blocks N] [--no-search]` (`Engine.seed`):

1. queues the domain's `questions()` and `replications()`;
2. for each subfolder, in name order, with id `seed_NAME`: computes a key from the seed's files, the
   engine's code, the domain file, the adapter and `DEPENDS`, the interpreter, the sandbox, how it was
   asked (`--blocks`, `--no-search`) and every block's fingerprint (`Engine._seed_basis`). If the last result of
   that id has the same key (`tested_by`) and did not fail, it is skipped;
3. otherwise copies the folder over `OUT/hypotheses/seed_NAME/` (keeping stored blocks there) and tests
   it; stored blocks whose own keys still match are reused;
4. for a seed whose independent stage is pending, writes the request for its independent version to
   `OUT/inbox/seed_NAME.independent.md`. Save an answer beside it as `seed_NAME.independent.answer.md`
   (one ` ```python signal ` block) and run `collect`, or let the next live run ask a model.

A seed needs no `feasible` check (it is not asked), but it goes through the guard like any other.

A good set of seeds for a new domain: one that should show a gap (it plants something the baseline cannot
see, and detects it properly), one that plants what the baseline already finds and detects it the
baseline's way (no gap possible: the detector and baseline find the same), and one that plants nothing
(no gap, and the detector finds no more than chance). If the controls show a gap, the domain or adapter is
wrong.

## The life of a hypothesis

Before the data:

| Stage | What happens | On failure |
|---|---|---|
| `answer` | the model's answer is read (models only) | failed at `answer`, the reason in `error`; asked once more first |
| `guard` | every code file (and `signal_independent.py`) checked | failed at `guard`: `refused: ...` |
| `feasible` | the project's `feasible()`, if any (models only) | failed at `feasible`: `not feasible: ...`; asked once more first |
| `start` | the record kind must be offered | failed at `start`: `unknown record kind ...` |

A refusal at any of these reaches no data and does not count as tried.

Then, by kind:

- **recovery**: the stages below.
- **observation**: each class with blocks, `measure` on each block in the true arrangement and every
  control (`Engine.observation_stage`); the outcome is read from the main class.
- **reasoning**: no data. The outcome is `unjudged` until a critic's note gives it a plausibility; the
  register then shows `argued` (plausibility 3 to 5) or `argued against` (1 or 2).
- **a project's kind**: its `evaluate(engine, ctx)`; the outcome is what it returns.

## The life of a recovery

`Engine._recovery`, in order. Each stage is recorded in the register row under `stages`, and in the
ledger.

### 1. Screen (only with `SCREEN`)

The detector and baseline on the main class's first `SCREEN["blocks"]` blocks at `SCREEN["strengths"]`.
If the detector finds under `GAP_DETECTOR` at every one, the hypothesis is screened out, unless it is the
one in `audit_every` (chosen by a hash of its id) kept for a full test so the screen's misses can be
counted. The screen's trials are stored with the main class's stage and reused by the full test.

### 2. Each class, in `CLASSES` order

On the first `TEST_BLOCKS` blocks of the class, each in its own worker (`WORKERS` at once):

1. the baseline on the plain data and each control (or its kept copy from `OUT/baseline/`);
2. the detector on the plain data and each control;
3. a trial at each strength: plant, then the baseline and the detector on the planted data, and for each
   planted item the best score of each on it, planted and plain.

Then the analysis (`Engine.recovery_stage`):

1. **Split** the control runs into calibration and held-out runs by `CONTROL_SPLIT`.
2. **Threshold**: the detector's highest score in each calibration run; the threshold is the score over
   which at most `CAL_RATE` (or `RATE`) of those runs go (`stats.threshold`). The baseline's **cut** is set
   the same way from its own calibration runs.
3. **False rate** on the held-out runs: runs with anything over the threshold, and false candidates in
   all, each with Poisson 95% bounds; and a **verdict**: `shown` (upper bound at or under `RATE`), `failed`
   (lower bound over it) or `insufficient`. The same for the baseline at its cut.
4. **Shares**: at each strength, the share of planted items the detector found (a detection on the item
   over the threshold, none on the same place in the plain data) and the baseline found (likewise at its
   cut).
5. **Gap**: the strengths where the detector's share is at least `GAP_DETECTOR`, the baseline's at most
   `GAP_BASELINE`, and the detector's share pooled over that strength and every stronger one is at least
   `GAP_DETECTOR`.
6. **Gate**: the class passes when it has a gap, its verdict passes `FALSE_RATE_GATE`, and the project's
   `accept(cls, stage)` does not refuse it.

A required class that does not pass stops the loop: later classes are not tested. A class that is not
required is tested and recorded whatever happens.

### 3. Reference (only with `REFERENCE`)

The detector, at each required class's own threshold and cut, on the project's reference planting (the
same plantings for every hypothesis). Recorded as `stages.reference`. With `REFERENCE_GATE = "must_gap"`, no
gap there in any required class stops the hypothesis.

### 4. Independent version

In each `REPLICATE` class, the independent `signal_independent.py` planted on the same blocks, the
detector judged at the threshold and cut the class's own stage set. The counted gap in each class is the
strengths in both gaps. If the file does not exist yet, the stage is "pending" and the outcome says
"awaiting an independent version"; when it arrives, the hypothesis is tested again, reusing every stored
block, and goes on from here. With `REPLICATE` empty, the stage is skipped ("not asked").

### 5. Cross-tests

This detector, at the main class's threshold, on the plantings of up to three earlier recoveries, on the
main class's first three blocks (`Engine.cross_tests`). Kept in the row's `cross` and in `OUT/cross.json`.
When this detector finds another's planting where that hypothesis's baseline did not, a question is
queued for an "explain" request. Cross-tests do not change the outcome.

### 6. Search

Only when the gap is counted in every `REPLICATE` class and the test was not run with `--no-search`: the
detector on **every** block of each class chosen by `SEARCH`, in the true arrangement, at that class's
threshold. Every detection over the threshold is a lead, recorded with its block, class, whether the gap
was replicated there, and `exploratory: true`. Up to 200 leads are kept in the row (`MAX_LEADS`), with
every block's count and best in `by_block`. Leads queue a question for an "explain-observation" request.

A lead is not a finding: its threshold was set on these data, by one of many hypotheses tried.

## Outcomes

The `outcome` field of a register row. `CLASS` stands for class names, comma-separated where several.

### Any kind

| Outcome | Meaning |
|---|---|
| `failed` | something stopped it; `failed_stage` says where and `error` says why (see [Failures](#failures-and-their-messages)) |

### Recovery

| Outcome | Meaning | What to do |
|---|---|---|
| `screened out (not fully tested): the detector found under 50% at every screen strength` | the screen stopped it (the figure is `GAP_DETECTOR`) | nothing; it counts as tried |
| `screened out (not fully tested): the detector reported nothing on any run, planted or control; check that it ran as meant` | the detector returned nothing at all on the screen | check the detector: usually a bug, not a weak idea |
| `no gap` | the main class (alone among the required classes tested) showed no gap | look at `by_strength`: did the detector find it, or did the baseline find it too? |
| `no gap in CLASS` | a required class other than, or as well as, the main one showed no gap | as above, in that class |
| `gap, but the project does not accept it in CLASS (REASON)` | the project's `accept()` refused | REASON is the project's |
| `gap, but its false rate failed in CLASS` | the held-out false rate is above `RATE` (`stop_failed`) | the detector's threshold does not hold on unseen runs |
| `gap, but its false rate is not yet shown in CLASS` | the verdict is not `shown` (`must_show`) | more held-out runs, or a stricter `CAL_RATE` |
| `gap, but no gap on the project's reference signal in CLASS` | `REFERENCE_GATE = "must_gap"` and the reference planting was missed | the detector finds its own shape, not what the project wants |
| `gap, awaiting an independent version` | the gap passed every gate; `signal_independent.py` does not exist yet | write or ask for it, then test again |
| `gap not confirmed by the independent version in CLASS` | the independent planting showed no common gap in a `REPLICATE` class | the gap may come from how the planting was written |
| `gap, leads (exploratory)` | confirmed, searched, and something passed the threshold in the real data | look at the leads; they are not findings |
| `gap, nothing over the threshold` | confirmed and searched; nothing passed | |
| `gap, unreplicated, leads (exploratory)` | as above, with `REPLICATE` empty | |
| `gap, unreplicated, nothing over the threshold` | as above, with `REPLICATE` empty | |
| `gap, not searched` | confirmed, but run with `--no-search` | |

A stage with `"silent": true` reported nothing on any run, planted or control: the outcome is usually
`no gap`, but the cause is usually a detector that did not run as meant.

### Observation

| Outcome | Meaning |
|---|---|
| `real differs from controls` | in every required class, the bootstrap 95% interval of (true value less the controls' mean), over that class's blocks, excludes 0 |
| `differs in X only` | it excludes 0 in the required classes named, not in the others |
| `no difference from controls` | it includes 0 in every required class that has something to measure |
| `nothing to measure` | in every required class, on more than half the blocks every control gave the same value as the true arrangement: the measure does not see the arrangement at all |

An observation fails with `no CLASS blocks` when the main class has none.

### Reasoning

| Outcome | Meaning |
|---|---|
| `unjudged` | no critic's note yet |
| `argued` | a critic gave plausibility 3 to 5 |
| `argued against` | a critic gave plausibility 1 or 2 |

### A project's own kind

Whatever its `evaluate` returned as `"outcome"`.

## What a stage records

Each class's stage in `stages.CLASS` (and `independent_CLASS`, `reference_CLASS`, and `screen`):

| Field | Meaning |
|---|---|
| `blocks` | the blocks used |
| `threshold`, `threshold_given` | the detector's threshold; whether it was given (independent, reference) rather than set here |
| `baseline_cut` | the baseline's cut |
| `by_strength` | `{strength: {"baseline": share, "detector": share, "items": n}}` |
| `gap` | the gap strengths |
| `false_rate` | `runs_over` (`count`, `runs`, `per_run`, `lower95`, `upper95`), `false_candidates` (same form), `verdict`, `target` (`RATE`), `runs_needed_to_show`, `calibration_runs`, `calibration_over`, `unit` (the split), `calibrated_at` |
| `baseline_false_rate` | the same for the baseline at its cut |
| `gate` | `rule`, `passes`, and `project` (the reason `accept()` gave, if any) |
| `silent` | the detector reported nothing anywhere |
| `true_arrangement_over` | detections over the threshold in the plain data, true arrangement |
| `over_by_arrangement` | for each control arrangement, blocks whose run of it was over the threshold |
| `copied_control_runs` | control runs identical to an earlier run of the same block (detector, baseline) |
| `tried` | how many of the kind were tried, this one included |
| `project_measures` | what the domain's `measures()` returned |
| `cost` | seconds per block; how many blocks reused the kept baseline |

The row's `measures` summarise: `gap` (main class), `CLASS_gap` (others), `false_rate` (each class's
verdict), `screened_out`, `independent_gap`, and for observations `real_minus_controls` and `interval95`.

## Failures and their messages

A failure records `failed_stage` (`start`, `answer`, `guard`, `feasible`, `screen`, a class name,
`reference`, `independent`, `cross`, `search`, or a project kind's name) and an `error`. Errors from the
worker, and what they mean:

| Error | Cause |
|---|---|
| `plant: TypeError: ...` (or any exception) | the planting raised |
| `detect: ...`, `detect (plain): ...` | the detector raised, on planted or plain data |
| `... over its time (N s)` | a call ran past `CALL_S` (a busy computer gets one rerun first) |
| `... no answer (exit status ...: its memory limit, or it ended itself)` | past `MEM_GB`, or the code exited |
| `plant said nothing usable about what it planted: ...` | `truth()` returned a string, nothing, or over 50 items |
| `plant: what it changed is not what it said: ...` | the adapter's `verify()` refused |
| `array J came back short, or not finite where the data were ...` | the planting changed the no-data pattern of a float array |
| `N arrays came back, not M`, `array J came back SHAPE, not SHAPE` | `planted()` returned the wrong count or shape |
| `the detector does not compile: ...`, `the signal does not compile: ...` | a syntax error the guard let through (rare) |
| `adapter: ...` | the adapter raised (a bug in the project's code, not the hypothesis's) |
| `the adapter gives N control arrangements: at least two are needed` | `controls()` returned fewer than two |
| `the worker ended (see OUT/worker.err) ...` | the worker died; its standard error is in `OUT/worker.err` |
| `the worker did not answer in time` | one request took over `OP_S` |
| `BLOCK is held out; held-out data are never used here` | a held-out block reached a worker |

A hypothesis folder missing `idea.json` or a role's file stops `test` with a Python traceback and records
nothing (`Engine.read_sources` raises `FileNotFoundError`, which is not caught as a failure).

## How many were tried

The more hypotheses are tried, the likelier one passes by chance. Each recovery stage and each project
kind's `evaluate` is given `tried`: `{"kind": n, "class": {cls: n}}`, this one included (`Engine.tried`).

Counted: every row of the kind that reached the data, including screened-out ones and ones that failed
after running on any block. Not counted: ones refused before the data (`start`, `answer`, `guard`,
`feasible`). A hypothesis counts once, however often it is tested (its independent version is a stage of
its own row). A class counts the hypotheses that looked at its data (tested there, screened, which uses
the main class, or failed there).

The engine records this; the bar that rises with it is the project's, in `accept()`.

## Follow-ups: independent version, lessons, critic

A live run asks for each model hypothesis:

- **the independent version**, when the independent stage is pending: from a model other than the proposer
  (`models.other_model`), given the brief and the idea's `name`, `idea`, `why_real` and `strength_unit`
  only, asked once more if the guard refuses it. Then the hypothesis is tested again.
- **lessons**, for any tested hypothesis that is not reasoning and did not fail: the proposer is shown the
  measurements and asked for the outcome (and gap) and at most 120 words. The lessons are kept only as its
  interpretation, and shown to later proposers only if the outcome and gap it states match the measured
  ones exactly (`check_lessons`).
- **a critic**, for every fourth request and every reasoning record: another model argues that it is wrong
  or not new (it may search the web with the `claude` generator), and gives a plausibility of 1 to 5. Kept
  in `OUT/notes/critic_NNNN.md` and as a note on the row; shown to later proposers as arguments, not
  evidence.

What a hypothesis is still owed is listed in its register row as `follow_up_owed`, and a live run asks
for those first, before any new hypothesis.

## Commands

Run from the engine's `research/` folder (or give its path), with the domain's absolute path:

```bash
python engine.py --domain DOMAIN.py seed [--blocks N] [--no-search]   # the SEEDS, tested where changed
python engine.py --domain DOMAIN.py test DIR [--blocks N] [--no-search] # one hypothesis folder
python engine.py --domain DOMAIN.py run                                  # dry: the next request written to OUT/inbox, nothing sent
python engine.py --domain DOMAIN.py run --live --generator manual --hypotheses N   # N requests written to the inbox
python engine.py --domain DOMAIN.py run --live --hypotheses N [--generator claude|api] [--model M] [--critic-model M]
python engine.py --domain DOMAIN.py collect                              # answers saved in the inbox, taken in
python engine.py --domain DOMAIN.py retake NAME [NAME ...]                # a saved answer refused before the data, read again
python engine.py --domain DOMAIN.py register                             # one line per hypothesis
```

`seed`, `test`, `run` and `collect` hold the project's lock (`OUT/run.lock.d`) for as long as they work,
so only one runs per project at a time. A failure the engine recognises prints `stopped: REASON` and exits
with status 2.

To answer a request by hand: `run` writes `OUT/inbox/xNNNN_KIND.md` and its `.meta.json`; save the
answer as `OUT/inbox/xNNNN_KIND.answer.md` and run `collect`. A model hypothesis that failed on the
project's own code (an adapter bug since fixed) is tested again with `test OUT/hypotheses/ID`, under its
own id; it still counts once in `tried`.
