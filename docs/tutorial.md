# Tutorial: run the example, read its result, write your own domain

## 1. Run it

```bash
git clone https://github.com/Ryan-Clinton/AIResearchYoke && cd AIResearchYoke
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd research
../.venv/bin/python engine.py --domain example/domain.py seed
../.venv/bin/python engine.py --domain example/domain.py register
```

About 45 seconds on a desktop, with every hypothesis's code in the sandbox. Nothing is asked of a model:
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

- **By strength**: the share of planted things each found, at the false rate both were held to. Each
  threshold was set on calibration control runs so that at most `RATE` (10%) of them go over it.
- **gap [5.0]**: a strength where the detector finds at least half (`GAP_DETECTOR`, 0.5) and the
  baseline at most a fifth (`GAP_BASELINE`, 0.2). At 5.0 the drift detector finds 90% against the
  baseline's 3%. At 8.0 the baseline already finds 30%, so that is not a gap: the detector is better
  there, but the rule asks for something the project's method essentially cannot do.
- **noisy_gap**: in the noisy class the spikes push the baseline's threshold up, so the gap is wider
  (5.0 to 16.0). `noisy` is tested only because the gap showed in `quiet`, the required class.
- **independent_gap**: a second version of the idea, written from its words alone
  (`signal_independent.py`), shows the same gap. In a live run a different model writes it.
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

## 4. Writing your own domain

A project gives two files. Start by copying `example/domain.py` and `example/adapter.py`.

**The adapter** runs inside the sandbox. It defines:

| Function | Does |
|---|---|
| `load(block)` | reads one block of your data from its folder into a state |
| `arrays(state)` | the arrays a hypothesis may plant into |
| `controls(state)` | the wrong arrangements: each destroys what a real thing would have and keeps the rest (shuffled times, mirrored images, wrong ON/OFF choices) |
| `view(state, arrays, key)` | what a detector sees, for the true arrangement (`key` None) or a control. It must not reveal which |
| `planted(obj)`, `truth(value)` | what a planting changed, and its list of planted things, checked |
| `hit(item, detection)` | whether a detection lies on a planted thing |
| `baseline(state, arrays, key, changed)` | your own method, returning scored candidates |
| `verify(...)` (optional) | that a planting changed only what it said it planted |

Keep the adapter to numpy and the standard library: the sandbox forbids threads, and libraries such as
pandas and `scipy.fft` start them.

**The domain** says what the blocks are and how evidence is judged: `CLASSES` and `blocks(cls)` (order
blocks so the first `TEST_BLOCKS` stand for the whole class), `BASELINE` (your method in words), the
brief (`BRIEF_INTRO`, `BRIEF_DATA`, `BRIEF_CODE`, `BRIEF_GOOD`), the `VIEWPOINTS` and `ASSUMPTIONS` that
requests rotate through, and `held_out(block)` for data kept for the final test. The settings that decide
what counts (`RATE`, `CAL_RATE`, `CONTROL_SPLIT`, `REQUIRED`, `REPLICATE`, `REFERENCE`, `accept`) are in
[research/README.md](../research/README.md), each with the incident that showed why it exists.

**Then:**

```bash
python engine.py --domain path/to/domain.py seed       # your own hand-written hypotheses first
python engine.py --domain path/to/domain.py run        # dry: writes the first request to the inbox, to read
python engine.py --domain path/to/domain.py run --live --hypotheses 4    # asks models: costs usage
```

Write seeds before going live: a seed that should find something and two that should not (as the
example does) show the controls and the baseline behave before a model's idea is judged by them.
Choose `CONTROL_SPLIT = "block"` or `"crossed"` and enough blocks before claiming anything for a whole
class. Two of the three production projects learned that from their own data.
