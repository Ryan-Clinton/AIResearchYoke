# AIResearchYoke

An engine for research done by language models that is strict about evidence. Models propose
hypotheses about a project's data and write the code to test them. The engine runs that code in a
sandbox, on the project's own data, against controls and against the project's own method, and keeps
every result, failures included. Thresholds, controls, gates and the final test are the project's code
and the engine's. A model never writes or changes them.

Around the engine sit the tools that let several long-running agent sessions work as one team: a job
system that survives restarts and wakes the agent only when something needs it (`cj`), direct
messages between sessions on different machines (`claude-link`), and the working rules every session
follows.

It runs in production on three unrelated problems:

| Project | Data | What the models look for | Hypotheses from models |
|---|---|---|---|
| SungrazerYoke | Coronagraph images around the Sun (GOES-19 CCOR-1, SOHO LASCO) | faint sungrazing comets that the current pipeline misses | 63 |
| SignalSearchYoke | Radio spectra from Breakthrough Listen's open data | narrowband signals that a standard search misses | 40 |
| Tradingbots | Quarters of crypto market candles, coins and times disguised | trading strategies with an edge over random entry | 13 |

With the projects' own hand-written seeds and re-tests, the registers hold 136 tested entries, every one
kept with its measurements. None has yet passed the final test, and the engine says so. That is the point: [docs/results.md](docs/results.md) shows what stopped each one.

## Why it exists

Trehan and Chopra ([Why LLMs Aren't Scientists Yet](https://arxiv.org/abs/2601.03315), Lossfunk, January
2026) ran four autonomous research attempts and named six ways the models failed: bias toward training
data defaults, implementation drift, memory and context degradation, overexcitement, insufficient domain
intelligence, and weak scientific taste. This project met the same failures over the same months, from
the other end: one person running Claude sessions on real astronomy and market data. Its answer was to
take each failure out of the model's hands and put it in code that the model cannot reach.
[docs/failure-modes.md](docs/failure-modes.md) goes through the six, one by one, with the mechanism
that answers each and the incident that made it necessary.

In short:

- **A model can't declare success.** The engine measures the result. A model's own account of what it
  found is kept only if it matches the measurement, and it is shown to later models as interpretation,
  never as a finding.
- **A model can't move the goalposts.** Thresholds are set on control data the hypothesis never scored
  well on, the false rate is measured on separate held-out controls, and every gate belongs to the project.
- **Trying many things is paid for.** The engine counts every hypothesis tried, so the bar can rise with
  the count, and a final test on sealed data has a fixed budget declared before the first candidate
  reaches it.
- **Failures are data.** A failed idea is kept with its measurements, so later proposers can read what
  has already been tried and why it failed.
- **Whether memory helps is measured, not assumed.** Half of each batch of requests is made without the
  register of past results, so its worth can be counted.

## How it fits together

```mermaid
flowchart LR
    subgraph Project["A project (its own repo)"]
        D[domain.py<br/>settings, brief, gates]
        A[adapter.py<br/>load data, plant, controls, baseline]
        DATA[(its data)]
    end
    subgraph Engine["research/ (this repo)"]
        P[Proposers<br/>Opus, Sonnet]
        G[guard.py<br/>refuses code before it runs]
        W[worker.py<br/>sandbox, judge]
        S[stats.py<br/>thresholds, false rates]
        R[(register, ledger)]
        F[final.py<br/>sealed test, fixed budget]
    end
    D --> P
    R -- what came before --> P
    P -- hypothesis and code --> G --> W
    A --> W
    DATA --> W
    W -- scores --> S --> R
    R -- candidate --> F
```

1. The engine writes a request: the project's brief, the kind of hypothesis wanted, and (for half the
   requests) the register of everything tried so far.
2. A model answers with an idea and code: what it would plant, and a detector to find it.
3. `guard.py` refuses code that imports what the project doesn't allow, or reaches for files, frames or
   ctypes.
4. `worker.py` runs the code in a Linux user-namespace sandbox with no network, no home folders, no
   environment and no way to write a file or fork. The detector runs inside a judge process that is never
   told which data are controls.
5. `stats.py` sets the detector's threshold on calibration controls, measures its false rate on held-out
   controls, and compares it with the project's own method at the same false rate.
6. The result goes through the project's gates (where a gap must show, whether an independent version of
   the idea must confirm it, whether it must work on signals the project planted itself), and into the
   register.
7. A candidate that survives goes to `final.py`, once, on sealed data.

[docs/architecture.md](docs/architecture.md) covers each part, and [research/README.md](research/README.md)
is the full reference for writing a domain and an adapter.

## The team around it

| Part | What it does |
|---|---|
| [`jobs/`](jobs/README.md) (`cj`) | Every run longer than a minute is a job: its output written as it comes, what follows queued with `--after`, CPU and memory reserved across every project on the computer, and one line raised only for what needs the agent. A research cell takes hours; the agent sleeps until it ends |
| [`agents/link/`](agents/link/claude-link.md) (`claude-link`) | A session messages another one directly, on the same computer or across WSL, Windows and a laptop, with no model in between. Every message carries its sender and the exact reply command |
| [`agents/hooks/`](agents/hooks/) | Claude Code hooks: each message shows the session its own jobs and open events; a Stop hook sends the agent back while its work is undone; an optional guard keeps long commands inside `cj` |
| [`agents/working-rules.md`](agents/working-rules.md) | The rules every session works by, loaded into every session on every machine |
| [`agents/README.md`](agents/README.md) | How the sessions work together: one coordinator, one session per research project, a second AI reviewing the work |

## Try it

The example project has nothing of astronomy in it: a row of sensors, with hand-written hypotheses
(one finds what it planted, two are controls that should find nothing).

```bash
git clone https://github.com/Ryan-Clinton/AIResearchYoke && cd AIResearchYoke
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd research && ../.venv/bin/python -m pytest          # about two minutes; includes the sandbox escape tests
../.venv/bin/python engine.py --domain example/domain.py seed       # test the example's hand-made hypotheses
../.venv/bin/python engine.py --domain example/domain.py register   # one line each: what was found
```

About 45 seconds for the seeds, sandboxed, with no credentials and no model calls. One should find a
gap and two should not; [docs/tutorial.md](docs/tutorial.md) explains every number in the output and how
to write a domain for your own data. An AI agent reading this repository should start at
[AGENTS.md](AGENTS.md).

Linux only (WSL counts): the sandbox needs user namespaces. A live run (`run --live`) asks models
through `claude -p` or the Anthropic API, under a weekly usage stop and a monthly cap shared by every
project on the computer.

## Status

Private, in daily use since 4 December 2026. The engine's code is unchanged by the move into this
repository: stored results are keyed by the SHA-256 of the code that made them, so any change to the
engine reruns hours of trials, and changes are made deliberately, one at a time, with the reason in the
commit. History back to 24 November 2026 is kept from the repository it grew up in.

What is not done yet is listed at the end of [research/README.md](research/README.md) and in
[docs/results.md](docs/results.md); [docs/checklist.md](docs/checklist.md) tracks what is ready and what
is open.
