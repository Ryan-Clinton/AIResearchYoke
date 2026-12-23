# Getting started: run the example and read its result

## 1. Run it

```bash
git clone https://github.com/Ryan-Clinton/AIResearchYoke && cd AIResearchYoke
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cd research
python engine.py --domain example/domain.py seed
python engine.py --domain example/domain.py register
```

About 10 to 45 seconds on an ordinary desktop computer (10 s on a fresh clone on 23 Dec 2026), with every hypothesis's code in the sandbox. Nothing is asked of a model:
`seed` tests the hypotheses a project wrote by hand (`example/seeds/`), the same way a model's would be
tested. Everything is written to `.cache/research-example/` in the repository.

## 2. What the example is

A row of 512 sensors read 16 times, with unit noise. There are two classes of data: `quiet`, and `noisy`,
which has interference spikes. The project's own method (its baseline) flags a sensor that reads far
above the rest in any one reading. Quiet block 7 is held out for a final test, and the engine refuses to
touch it.

The controls are the same readings in four fixed wrong orders. Anything that depends on the true order of
readings loses it in a control, which is the point: a detector that does as well on controls as on the
real arrangement has found nothing about the order.

Three hand-written hypotheses:

| Seed | Idea | Expected |
|---|---|---|
| `drift` | faint things moving steadily along the row, each too faint to see in one reading; found by summing along every path (shift and add) | a gap: it finds what the baseline cannot |
| `single` | one bright thing in one reading, found one reading at a time | no gap: it is the baseline's own idea |
| `nothing` | plants nothing | no gap, and nothing found: a control on the engine itself |

## 3. Reading the result

This is the run's register (strengths are the planted things' signal-to-noise):

```
- seed_drift ... gap, leads (exploratory); gap [5.0]; noisy_gap [5.0, 8.0, 16.0];
  false_rate {'quiet': 'insufficient', 'noisy': 'insufficient'}; independent_gap {'quiet': [5.0]}.
  By strength: 1.0: baseline 0.0, detector 0.0, 3.0: baseline 0.0333, detector 0.1,
  5.0: baseline 0.0333, detector 0.9, 8.0: baseline 0.3, detector 1.0, 16.0: baseline 1.0, detector 1.0
- seed_nothing ... no gap. By strength: baseline 0.0, detector 0.0 at every strength
- seed_single ... no gap. By strength: 3.0: baseline 0.1667, detector 0.1667, 5.0: 0.6667 and 0.6667, 8.0: 1.0 and 1.0
```

What each part means:

- **By strength**: the share of planted things each found, each at its own threshold. Both thresholds were
  set by the same rule on the same calibration control runs, so that at most `RATE` (10%) of them go over
  it: the same target, not a measured equal rate (that is what `false_rate` reports).
- **gap [5.0]**: a strength where the detector finds at least half (`GAP_DETECTOR`, 0.5) and the
  baseline at most a fifth (`GAP_BASELINE`, 0.2). At 5.0 the drift detector finds 90% against the
  baseline's 3%. At 8.0 the baseline already finds 30%, so that is not a gap: the detector is better
  there, but the rule asks for something the project's method essentially cannot do.
- **noisy_gap**: in the noisy class the spikes push the baseline's threshold up, so the gap is wider
  (5.0 to 16.0). `noisy` is tested only because the gap showed in `quiet`, the required class.
- **independent_gap**: planting code written a second time from the idea's words alone
  (`signal_independent.py`); the detector shows the same gap on it. In a live run a different model writes
  it. Only the planting is re-written, not the detector.
- **false_rate insufficient**: the held-out controls are too few to show that the false rate is within
  10%. Showing it takes about 30 held-out runs with none over; six test blocks can't give that. The
  engine says "insufficient" rather than "passed". A real project sets enough blocks.
- **leads (exploratory)**: with a gap, the detector was run on the real data: 13 blocks searched, one
  over the threshold. A lead is something to look at, not a finding.
- **single**: finds exactly what the baseline finds at every strength. A better single-reading detector
  is not a new idea, and the gap rule says so.
- **nothing**: finds nothing, on real arrangements or controls. If it ever found something, the engine
  or the adapter would be at fault.
- **"control runs repeating an earlier run of their block: baseline 18"**: the baseline looks at one
  reading at a time, so reordering readings cannot change what it sees, and its control runs repeat
  each other. The engine counts and records copies like these, because repeated control runs are not
  independent evidence.

Every number above is in `.cache/research-example/ledger.jsonl` with the SHA-256 of the code that made
it. Run `seed` again and it reuses every stored block, since nothing changed. Edit a seed's detector and
only that seed's trials rerun.

## 4. Where next

| To | Read |
|---|---|
| Learn the vocabulary used everywhere else | [concepts.md](concepts.md) |
| Build a domain for your own data | [guides/new-domain.md](guides/new-domain.md) |
| Look up a setting | [reference/domain.md](reference/domain.md) |
| Write the adapter | [reference/adapter.md](reference/adapter.md) |
| Ask models for hypotheses | [guides/live-runs.md](guides/live-runs.md) |
| Understand how evidence is judged | [reference/statistics.md](reference/statistics.md) |
| Check what contains model-written code | [reference/sandbox.md](reference/sandbox.md) |

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| The sandbox tests are skipped, or `unshare: ... Operation not permitted` | User namespaces are not allowed (some containers and hardened kernels). Ubuntu 23.10 and later restrict them through AppArmor by default. Lowering that restriction (`kernel.apparmor_restrict_unprivileged_userns=0`) affects the whole machine, so do it only on a machine or virtual machine kept for research, never as a routine step on an everyday computer; in a container, run with user namespaces enabled. The example can run unsandboxed for trusted, hand-written code only: `RESEARCH_EXAMPLE_SANDBOX=none RESEARCH_UNSANDBOXED=1` |
| `Resource temporarily unavailable` inside a hypothesis's code | The code started a thread, which the sandbox forbids. `scipy.fft` does; `numpy.fft` does not |
| A second run of `seed` is instant | Nothing it depends on changed, so every stored block was reused. Change a seed's code and only its trials rerun |
| `the lock .../run.lock.d is held by HOST PID ...` | Another engine process is working on the same domain (`seed`, `test`, `run` and `collect` each hold it). Locks are leases renewed while held: one left by a process that died is broken automatically once it goes unrenewed for two minutes |
| Results go to an unexpected folder | The example writes to the repository's `.cache/research-example/`; set `RESEARCH_EXAMPLE_OUT` to move it |
