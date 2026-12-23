# AIResearchYoke

**An AI research team that cannot fool itself.**

Language models propose hypotheses about real data and write the code to test them. Code they cannot see
or change decides what counts as evidence: thresholds set on controls, false rates measured on data held
back, an independent rewrite that must reproduce the result, and the project's own reference signal as
the last word. A team of Claude Code sessions runs it, one per project and a hub coordinating them, for
weeks at a time.

It has run on three real problems since 4 December 2026: faint comets in coronagraph images, radio
technosignatures in Breakthrough Listen data, and trading strategies on disguised market data. **139
entries tested (116 of them hypotheses the models wrote), every one kept, none claimed as a discovery,** because none has yet survived every gate.
That is the point: the system's value is measured by what it refuses to believe.

![The hub's report: entries tested over time and what stopped each, across three projects](docs/img/hub-report.png)

*The hub's own report on 23 December 2026, drawn from the three projects' registers.*

## Why it exists

Trehan and Chopra, [Why LLMs Aren't Scientists Yet](https://arxiv.org/abs/2601.03315) (Lossfunk, 2026),
ran four autonomous research attempts and named six failure modes: bias toward training-data defaults,
implementation drift, memory and context degradation, overexcitement, insufficient domain intelligence,
and weak scientific taste. Every one of them appeared here too, in daily use. The answer each time was
the same: take the judgement away from the model and put it in code.
[docs/failure-modes.md](docs/failure-modes.md) sets each failure mode against the mechanism that answers
it and the incident that made it necessary.

## What three weeks of it caught

| Deployment | Data | Looking for | Model hypotheses |
|---|---|---|---|
| Sungrazing comets | Coronagraph images (GOES-19 CCOR-1, SOHO LASCO) | faint comets the existing pipeline misses | 63 |
| Radio technosignatures | Breakthrough Listen open spectra | narrowband signals a standard search misses | 40 |
| Market strategies | Crypto candles, coin names and times disguised | an edge over random entry | 13 |

- **25 radio "leads" beat the standard search, and every one checked was traced to human interference**
  (satellite navigation, air-route radar, Iridium, Globalstar) or to gain drift. A gap over a baseline is
  easy to get; the gates after it are what matter.
- **9 comet detectors won on comets they planted themselves and lost on the project's real reference
  comets.** That gate was added on 18 December, after four such "wins" that would not have found one
  more comet.
- **Three changes to the engine's own controls came from results that looked too good**, each found by
  checking a result rather than celebrating it, and every affected hypothesis was tested again.
- **The best comet idea so far** (x0061) showed a gap in both seasons on its own plantings and in autumn
  on the reference, and was stopped by the winter reference.

[docs/results.md](docs/results.md) has the counts and case studies.

## In its own words

Redrawn from the saved sessions, word for word.

![The hub asked whether anything promising is coming out: no breakthrough claimed, its own earlier statement corrected](docs/img/conversations/too-early-to-say.png)

*12 December. Both comet hypotheses it named later failed their winter test; the radio leads it discounted
were traced to interference.*

![The hub tells a project that one of its assumptions is steering models to ideas that cannot pay; the project checks the arithmetic and changes it](docs/img/conversations/hub-steers-a-project.png)

*21 December. The hub, reading the comet project's results, stops it wasting proposals on an assumption
that could not pay. Pictures made with [tools/pictures](tools/pictures/).*

## What it does

Given a project's data and the method the project already uses on it (its **baseline**), the engine asks
models for ideas the baseline would miss, and tests each idea as an experimental scientist would:

- **Plants known examples** of what the idea proposes into real data, at a range of strengths, and
  measures how many the model's detector finds against how many the project's own method finds, at the
  same false rate, by the same rule.
- **Sets every threshold on controls**: versions of the data that cannot contain the real thing (shuffled
  times, mirrored images, wrong observation choices), defined by the project.
- **Measures the false rate on separate held-out controls**, with exact Poisson bounds and a verdict of
  "shown", "failed" or "insufficient". A threshold is never judged on the runs that set it.
- **Requires an independent version**: a different model rewrites the idea from its description alone,
  and the result must reproduce.
- **Tests every candidate on the project's own reference signal**, so a detector that only finds shapes
  it planted itself is stopped.
- **Counts every hypothesis tried**, so the bar can rise with the number of attempts, and offers a single
  final test per candidate on sealed data, under a budget declared in advance.
- **Runs model-written code in a sandbox** (Linux user namespaces, no network, no files, no environment,
  no threads) inside a judge process that is never told which data are controls. The tests attack it with
  code written to escape.
- **Keeps everything**: every hypothesis, its code, the exact request that produced it, every measurement
  with the code hashes that made it. Failures are kept like successes, and later proposers read them.
- **Measures whether that memory helps**: each batch asks every model the same task with and without the
  register of past results.

A model never writes or changes a threshold, a control, a gate or the final test. Its own account of its
result is kept only if it matches the measurements, and is shown to later models as interpretation, never
as a finding.

## Run by a team of agents

Each project is worked by its own Claude Code session, which knows that project's data, plan and code. One
more session, the **hub**, coordinates them from a workspace of its own: the operator tells the hub to
coordinate, and the hub tells each project's session when it may run live research, paces the shared
subscription through its week, and is the one place to stop or start them all.

```text
hub status                 every project's session, jobs, pause and latest results
hub spend                  the week used against its stop and pace; the month's API spend
hub go all                 lift the pause and tell each project's session it may run
hub stop all               pause every project's model calls and tell each session to stop cleanly
hub report --pdf week.pdf  a self-contained report of what has happened, as HTML and PDF
hub serve                  the same report as a local website
hub alert --send           a digest of new results to a phone or inbox
```

Stopping is mechanical, not a request: `hub stop` writes a pause that the model layer checks before every
call, so a paused project's next call is refused whatever its session does. The sessions talk through
[`claude-link`](docs/claude-link.md), run their cells as [`cj`](docs/cj.md) jobs that outlive any session,
and follow one set of [working rules](agents/working-rules.md). The setup, with a workspace template to copy,
is in [Running several projects from one hub](docs/guides/hub.md).

## Try it

Linux or WSL, Python 3.12 or later. No credentials, no model calls.

```bash
git clone https://github.com/Ryan-Clinton/AIResearchYoke && cd AIResearchYoke
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cd research
python engine.py --domain example/domain.py seed       # about 45 s, sandboxed
python engine.py --domain example/domain.py register
python -m pytest                                       # a few minutes, including the sandbox escape tests
```

The example is a row of 512 sensors with noise and interference, and three hand-written hypotheses. One
proposes faint things moving along the row, which the example's own method cannot see in any single
reading:

```
seed_drift: gap, leads (exploratory) (gap at [5.0]), 29 s
seed_nothing: no gap, 6 s
seed_single: no gap, 6 s
```

and the register (trimmed) shows why: at strength 5.0 the drift detector finds 90% of the planted things
against the method's 3%, at a false rate held the same for both, and an independently written version of
the idea finds the same gap.

The other two are controls on the engine itself, and find nothing new.
[docs/getting-started.md](docs/getting-started.md) explains every number.

## How it fits together

```mermaid
flowchart LR
    subgraph Project["Your project"]
        D[domain.py<br/>settings, brief, gates]
        A[adapter.py<br/>load, controls, plant, baseline]
        DATA[(your data)]
    end
    subgraph Engine["research/"]
        P[Proposers]
        G[guard.py<br/>refuses code before it runs]
        W[worker.py<br/>sandbox and judge]
        S[stats.py<br/>thresholds, false rates]
        R[(register, ledger)]
        F[final.py<br/>sealed test]
    end
    D --> P
    R -- what came before --> P
    P -- hypothesis and code --> G --> W
    A --> W
    DATA --> W
    W -- scores --> S --> R
    R -- a candidate, by a person's decision --> F
```

| Part | What it is |
|---|---|
| [`research/`](research/) | The engine: stages and gates (`engine.py`), sandboxed worker and judge (`worker.py`), statistics (`stats.py`), code guard (`guard.py`), model calls and budget (`models.py`), sealed final test (`final.py`), an example project and the tests |
| [`jobs/`](jobs/) | `cj`: long jobs that outlive agent sessions, queued with dependencies, sharing a computer's cores and memory, waking the agent when something needs it |
| [`hub/`](hub/) | The coordinator: one command to see every project, keep the budget, start and stop live research, and report (HTML, PDF, local site, alerts); a workspace template |
| [`agents/`](agents/) | `claude-link` (messages between sessions), Claude Code hooks for `cj`, and the working rules for agent sessions |
| [`docs/`](docs/README.md) | Everything below |

## Documentation

| Start | Build | Look up | Operate |
|---|---|---|---|
| [Getting started](docs/getting-started.md) | [A new domain](docs/guides/new-domain.md) | [Domain settings](docs/reference/domain.md) | [Governance](docs/governance.md) |
| [Concepts](docs/concepts.md) | [Live runs](docs/guides/live-runs.md) | [Adapter](docs/reference/adapter.md) | [cj](docs/cj.md) |
| [Failure modes](docs/failure-modes.md) | [The final test](docs/guides/final-test.md) | [Hypotheses](docs/reference/hypotheses.md) | [claude-link](docs/claude-link.md) |
| [Results](docs/results.md) | [The hub](docs/guides/hub.md), [several projects](docs/guides/multi-project.md) | [Statistics](docs/reference/statistics.md) | [Hooks](docs/hooks.md) |
| [Design decisions](docs/design-decisions.md) | | [Sandbox](docs/reference/sandbox.md) | [Architecture](docs/architecture.md) |
| [Limitations](docs/limitations.md) | | [CLI](docs/reference/cli.md), [Records](docs/reference/records.md), [Configuration](docs/reference/configuration.md) | |

An AI agent reading this repository should start with [AGENTS.md](AGENTS.md).

## Status

In daily use since December 2026. The engine's core files are part of every stored result's key, so they
change rarely and one change at a time ([CONTRIBUTING.md](CONTRIBUTING.md)). Readiness for outside use is
tracked item by item in [docs/checklist.md](docs/checklist.md), and what it does not do is in
[docs/limitations.md](docs/limitations.md). To cite it: [CITATION.cff](CITATION.cff).

## Licence

Apache-2.0: see [LICENSE](LICENSE).
