# research/

The engine. A project gives it a domain module (settings, the brief models read, its gates, and optionally its
own kinds of experiment) and an adapter that loads its data inside the sandbox. The engine asks models for
hypotheses and code, runs the code sandboxed, evaluates it by the project's rules (its own `evaluate` for a
project-defined kind; plant-and-detect against the project's own method at the same target false rate for the
built-in recovery kind; measurement for observations), and keeps every result. See
[what you can research](../docs/what-you-can-research.md) and [the architecture](../docs/architecture.md).

| File | What it does | Stored runs reused only while it is unchanged | Seeds tested again when it changes |
|---|---|---|---|
| `engine.py` | the stages and gates, the register and ledger, the requests to models, the command line | | yes |
| `worker.py` | the sandboxed worker and its judge: runs the adapter and model code, reports only scores | yes | yes |
| `stats.py` | thresholds on calibration controls, false rates with exact Poisson bounds, verdicts | | yes |
| `guard.py` | reads model code before it runs and refuses what it may not do | | yes |
| `models.py` | every model call: one queue a computer, the weekly stop, the monthly cap, the hub's pause | | |
| `final.py` | the one-shot final test on sealed data, under a budget declared in advance | | |
| `example/` | a project with no real subject (a faint moving signal in noise), used by the tests and the docs | | |
| `tests/` | the engine's tests, its sandbox escape probes among them (`python -m pytest`, a few minutes) | | |

A change to `worker.py` changes the key of every stored block run and baseline, so every project's results are
computed again the next time they are tested. A change to `engine.py`, `stats.py` or `guard.py` makes each
project test its seeds again (reusing stored runs whose own keys still match). Change those files
deliberately, one at a time and between a project's cells, with the reason in the commit.

## Run it

```bash
python -m pytest                                        # from this folder, a few minutes
python engine.py --domain example/domain.py seed         # three hand-written hypotheses, tested
python engine.py --domain example/domain.py register     # one line each
```

## Where everything is explained

| To | Read |
|---|---|
| run the example and read its output | [getting started](../docs/getting-started.md) |
| learn the vocabulary (block, control, planting, gap, cell, register) | [concepts](../docs/concepts.md) |
| write a domain and adapter for your own data | [a new domain](../docs/guides/new-domain.md), [domain](../docs/reference/domain.md), [adapter](../docs/reference/adapter.md) |
| know what a model writes and what happens to it | [hypotheses](../docs/reference/hypotheses.md) |
| check the statistics | [statistics](../docs/reference/statistics.md) |
| check the sandbox | [sandbox](../docs/reference/sandbox.md) |
| ask models for hypotheses | [live runs](../docs/guides/live-runs.md) |
| confirm a candidate on sealed data | [the final test](../docs/guides/final-test.md) |
| look up a command, a file or a setting | [CLI](../docs/reference/cli.md), [records](../docs/reference/records.md), [configuration](../docs/reference/configuration.md) |
| run several projects together | [the hub](../docs/guides/hub.md) |
| know why it is built this way, and what it does not do | [design decisions](../docs/design-decisions.md), [limitations](../docs/limitations.md) |
