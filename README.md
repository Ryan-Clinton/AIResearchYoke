# AIResearchYoke

**A general-purpose engine for autonomous, evidence-driven AI research.**

AIResearchYoke is reusable infrastructure for running research with AI agents: language models propose
hypotheses and write the code to test them; the engine runs that code sandboxed, evaluates it with rules the
models cannot see or change, keeps every result (failures included) as memory for later proposals, and keeps a
team of long-running agent sessions working across projects for weeks.

Researchers define the problem, the data and how a result is judged. The engine handles the rest of the
workflow: proposing, executing, evaluating, recording, coordinating and confirming. Nothing in its code is about
any subject, so a new field needs a domain and an adapter of its own, not a change to the engine.

It has been exercised on three unrelated problems since 4 December 2026: faint comets in coronagraph
images, radio technosignatures in telescope spectra, and trading strategies in disguised market data. **136
entries tested, 116 of them written by models, every one kept, none claimed as a discovery**: none has passed
every check, and the record shows exactly what stopped each.

![The hub's report: entries tested over time and what stopped each, across three projects](docs/img/hub-report.png)

*The hub's report on 23 December 2026, drawn from the three projects' registers.*

## Three layers

| Layer | What it is | Reusable on its own? |
|---|---|---|
| **The research engine** ([`research/`](research/)) | Hypotheses from models; experiments run sandboxed; thresholds on controls, false rates on held-out controls, independent plantings, a reference signal, a sealed final test; the register and its memory | Yes: it needs only Python, numpy and Linux |
| **Agent operations** ([`jobs/`](jobs/), [`agents/`](agents/), [`hub/`](hub/)) | `cj` runs long jobs that outlive any session and wakes the agent when one needs it; `claude-link` carries messages between running sessions and machines; the hub coordinates projects, budget and stop/go | Yes: `cj` and `claude-link` have nothing to do with research |
| **Governance** ([`agents/working-rules.md`](agents/working-rules.md), [docs/governance.md](docs/governance.md)) | Who decides what: the operator sets objectives and holds the outside effects; agents own the plan and its steps; another AI's review is judged, not obeyed | Yes: written for any operator |

## What you can research

Any computational research where a model can propose code and the project can score it. Two kinds of
experiment are built in: **recovery** (plant known examples in real data and see whether a model's detector
finds what the existing method misses, with thresholds on controls, held-out false rates and independent
plantings) and **observation** (a measured property of the real data against controls). Beyond those, a
project defines **its own kinds**: the code roles a model must write (`solve`, `predict`, `plan`, a strategy's
entries and exits) and the trusted function that evaluates them. That is how the market project scores
strategies against random entry, and how algorithm discovery, optimisation heuristics, counterexample searches,
predictive models, simulation-based design or AI training methods would be run.

[docs/what-you-can-research.md](docs/what-you-can-research.md) maps sixteen fields onto the engine
(illustrations, not deployments), says what a custom kind keeps and what it must supply itself, and says
plainly what does not fit: experiments in the physical world, questions with no way to score an answer, and
choosing which question is worth asking.

## Case studies: three unrelated deployments

The value of these three is that they share nothing but the engine: images, radio spectra and market prices,
two built-in recovery domains and one with its own kind of experiment.

| Deployment | Data | Looking for | Baseline | Model hypotheses |
|---|---|---|---|---|
| Sungrazing comets | Coronagraph images (GOES-19 CCOR-1, SOHO LASCO) | faint comets the existing pipeline misses | the production pipeline | 63 |
| Radio technosignatures | Breakthrough Listen open spectra | narrowband signals a standard search misses | the standard search | 40 |
| Market strategies | Crypto candles, coin names and dates disguised | an edge over random entry | random entry | 13 |

What three weeks of them caught:

- **A detector that wins only on what its author planted.** Nine comet detectors beat the pipeline on comets
  they planted themselves and found nothing on the project's reference comets. When a model argued the
  reference was unfair (real comets have tails), the project measured the real missed comets: no tail. See
  [evidence/comets-x0053](docs/evidence/comets-x0053/).
- **A gap is where checking starts.** 25 radio hypotheses beat the standard search; every lead checked was
  traced to human interference or to the receiver's gain drifting
  ([radio-x0040](docs/evidence/radio-x0040/)).
- **A positive number held to the right bar.** A strategy 5.1% ahead of random entry in rising markets, at
  p = 0.12 where the bar for 17 strategies over 3 market classes is 0.00098
  ([markets-x0013](docs/evidence/markets-x0013/)).
- **Results that looked too good changed the engine.** Three times, checking a result (not celebrating it)
  found a flaw in the controls; each was fixed in code and the affected hypotheses tested again.

[docs/evidence/](docs/evidence/) holds five cases as the engine kept them: the request, the model's answer, its
code, every measurement, and why it was stopped. [docs/results.md](docs/results.md) has the counts.

## Try it

Linux or WSL, Python 3.12 or later. No credentials, no model calls.

```bash
git clone https://github.com/Ryan-Clinton/AIResearchYoke && cd AIResearchYoke
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cd research
python engine.py --domain example/domain.py seed       # about 45 s, sandboxed
python engine.py --domain example/domain.py register
```

The example is a row of 512 sensors with noise and interference, and three hand-written hypotheses. One
proposes faint things moving along the row, which the example's own method cannot see in any single reading:

```
seed_drift: gap, leads (exploratory) (gap at [5.0]), 29 s
seed_nothing: no gap, 6 s
seed_single: no gap, 6 s
```

At strength 5.0 the drift detector finds 90% of the planted things against the method's 3%, each thresholded
on controls for the same target false rate, and it finds independently written plantings too. It stays
*exploratory*: its held-out control runs are too few to show that its false rate is within the target, and the
engine says "insufficient" rather than rounding it up. The other two hypotheses are controls on the engine itself.
[docs/getting-started.md](docs/getting-started.md) explains every number. Every suite runs on each push
([.github/workflows/tests.yml](.github/workflows/tests.yml)).

## How a recovery hypothesis is tested

The built-in recovery experiment carries the most machinery. A project's own kinds keep the sandbox, the
counting, the register and the final test, and supply their own evaluation.

- **Known examples are planted** into real data, at a range of strengths, and the model's detector is compared
  with the project's own method on the same plantings.
- **Every threshold is set on controls**, for a target false rate, by the same rule for detector and baseline.
- **The false rate is measured on held-out controls**, with exact Poisson bounds, and judged "shown", "failed"
  or "insufficient". Calibrating to the same target is not the same as firing equally often, so the measured
  rate is reported, not assumed.
- **Independent plantings**: a second model writes its own planting code from the idea's description alone,
  and the detector must still show the gap on it. This guards against a detector tuned to its author's own
  plantings; the detector itself is not re-written, so it is not an independent replication of the experiment.
- **The project's reference signal**, modelled on the real thing, stops a detector that only finds the shapes
  it imagined.
- **Every hypothesis tried is counted**, so a project's bar can rise with the number of attempts. Gaps found
  while exploring are leads, not inference: confirmation is a single final test per candidate on sealed data,
  under a budget declared in advance ([final-test.md](docs/guides/final-test.md)).
- **Model-written code runs in a sandbox**: Linux namespaces, no network, nothing of the file system but the
  system's own folders, no environment, a judge process never told which data are controls. The tests attack
  it with code written to escape.
- **Everything is kept**: every hypothesis, its code, the exact request that produced it, every measurement
  with the code hashes that made it. Later proposers read the failures too.
- **Whether that memory helps is an experiment**: each batch asks every model the same task with and without
  the register. The design is in place; the answer is not in yet.

A model never writes or changes a threshold, a control, a gate or the final test. Its own account of a result
is shown to later models only if the outcome and gap it states match the measurements, and then as
interpretation, never as a finding.

## Run by a team of agents

Each project is worked by its own Claude Code session, which knows that project's data, plan and code. One
more session, the **hub**, coordinates them: it tells each project's session when it may run live research,
paces the shared subscription through its week, and is the one place to stop or start them all.

```text
hub status                 every project's session, jobs, pause and latest results
hub spend                  the week used against its stop and pace; the month's API spend
hub go all                 lift the pause and tell each project's session it may run
hub stop all               pause every project's model calls and tell each session to stop cleanly
hub report --pdf week.pdf  a self-contained report of what has happened, as HTML and PDF
hub serve                  the same report as a local website
hub alert --send           a digest of new results to a phone or inbox
```

Stopping is mechanical: `hub stop` writes a pause that the model layer checks before every call, so a paused
project's next call is refused whatever its session does. The setup, with a workspace template to copy, is in
[Running several projects from one hub](docs/guides/hub.md).

Two real exchanges, redrawn word for word from the saved sessions:

![The hub asked whether anything promising is coming out: no breakthrough claimed, its own earlier statement corrected](docs/img/conversations/too-early-to-say.png)

*12 December. Both comet hypotheses it named later failed their winter test; the radio leads it discounted
were traced to interference.*

![The hub tells a project that one of its assumptions is steering models to ideas that cannot pay; the project checks the arithmetic and changes it](docs/img/conversations/hub-steers-a-project.png)

*21 December. The hub, reading the comet project's results, stops it spending proposals on an assumption that
could not pay. Pictures made with [tools/pictures](tools/pictures/).*

## Related work

Several systems automate parts of research with language models. Sakana's AI Scientist
([Lu et al., 2024](https://arxiv.org/abs/2408.06292)) runs machine-learning research end to end, to the paper;
Google's AI co-scientist ([Gottweis et al., 2025](https://arxiv.org/abs/2502.18864)) generates and ranks
hypotheses for scientists to test; Coscientist ([Boiko et al., Nature, 2023](https://doi.org/10.1038/s41586-023-06792-0))
plans and runs chemistry on laboratory hardware; and studies of autonomous research attempts
([Trehan and Chopra, 2026](https://arxiv.org/abs/2601.03315), among others) catalogue how such systems fail.
AIResearchYoke does less of the scientist's job than the end-to-end systems: it does not choose the question,
read the literature or write the paper. What it does is hold every model-proposed idea to the project's own
evaluation, keep every result, and keep a team of agents doing that for weeks.
[docs/failure-modes.md](docs/failure-modes.md) is the record of how research went wrong here and what now
stops it.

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
| [What you can research](docs/what-you-can-research.md), [Getting started](docs/getting-started.md) | [A new domain](docs/guides/new-domain.md) | [Domain settings](docs/reference/domain.md) | [Governance](docs/governance.md) |
| [Concepts](docs/concepts.md) | [Live runs](docs/guides/live-runs.md) | [Adapter](docs/reference/adapter.md) | [cj](docs/cj.md) |
| [Failure modes](docs/failure-modes.md) | [The final test](docs/guides/final-test.md) | [Hypotheses](docs/reference/hypotheses.md) | [claude-link](docs/claude-link.md) |
| [Results](docs/results.md), [Evidence](docs/evidence/) | [The hub](docs/guides/hub.md), [several projects](docs/guides/multi-project.md) | [Statistics](docs/reference/statistics.md) | [Hooks](docs/hooks.md) |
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
