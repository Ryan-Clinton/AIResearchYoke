# Architecture

Four parts, each usable alone: the research engine (`research/`), the job system (`jobs/`), messages
between sessions (`agents/link/`) and the hooks and rules that hold agent sessions to their work
(`agents/`), with the hub (`hub/`) coordinating projects that use them. The engine uses the job system for
its long runs and shares one model budget; the hub uses `claude-link` and the engine's pause; nothing else
depends on anything.

## The platform

```mermaid
flowchart TB
    OP([Operator: objectives, budget, outside effects])
    HUB[Hub session<br/>pace, go and stop, reports, alerts]
    OP --> HUB
    subgraph Sessions["One agent session a project"]
        PA[Project A]
        PB[Project B]
        PC[Project C]
    end
    HUB <-- claude-link --> PA & PB & PC
    subgraph Machine["Each computer"]
        CJ[cj: jobs that outlive sessions,<br/>queues, reservations, events]
        BUD[Model layer: one call queue,<br/>weekly stop, monthly cap, pause]
    end
    PA & PB & PC --> CJ
    CJ --> ENG
    subgraph ENG["Research engine (the same code for every project)"]
        PROP[Models propose<br/>hypotheses and code]
        SAND[Guard and sandbox]
        EVAL[Trusted evaluation:<br/>the project's rules, controls, gates]
        REG[(Register, ledger, cells:<br/>every result, its code and provenance)]
        FIN[Sealed final test]
    end
    PROP --> BUD
    PROP --> SAND --> EVAL --> REG
    REG -- memory, half of each cell by default --> PROP
    REG -. a candidate, by a person's decision .-> FIN
    HUB -. pause .-> BUD
    HUB -. reads .-> REG
    RULES[[Working rules: who decides what]] -.- HUB & PA & PB & PC
```

The boundary that matters most runs through the engine: models write hypotheses and candidate code; the
project's trusted code (its domain, adapter and evaluation) and the engine decide what a result is. The
sandbox applies to the candidate code only. The agent sessions around it act with their own permissions,
held to their work by the working rules, `cj`'s hooks and, for spending, the pause.

```
AIResearchYoke/
  research/      the engine
    engine.py      stages, gates, register, ledger, requests to models, command line
    worker.py      runs one block and one hypothesis's code in the sandbox; defines the adapter interface
    stats.py       thresholds, recovery shares, false rates and their bounds
    guard.py       refuses a model's code before it runs
    models.py      claude -p and the Anthropic API, the call queue, the weekly stop and monthly cap
    final.py       the sealed final test, its budget, power and exposures
    example/       a project with no subject matter (a row of sensors), used by the tests and as a template
    tests/         the engine's tests, including the sandbox escape tests
  jobs/          cj: long jobs, queues, reservations, events (jobs.py; SPEC.md is its specification)
  agents/
    working-rules.md   the rules agent sessions follow
    link/              claude-link
    hooks/             Claude Code hooks for cj
    tests/             claude-link's tests
  docs/          guides, reference, governance, results (docs/README.md is the index)
  tools/         check_first_use.sh: the quick start from a clean clone
```

## The research engine

### What a project gives

Two files of its own, in its own repository:

- **A domain** (`domain.py`): the classes of data block and which blocks are in each, the project's own
  method in words, the brief models are given, and the settings that decide what counts: the false rate
  (`RATE`, `CAL_RATE`), how controls are split (`CONTROL_SPLIT`), where a gap must show (`REQUIRED`),
  where an independent version must confirm it (`REPLICATE`), what the false-rate verdict blocks
  (`FALSE_RATE_GATE`), a reference signal (`REFERENCE`), blocks held out for a final test (`held_out`),
  and an acceptance function of its own (`accept`).
- **An adapter** (`adapter.py`), run inside the sandbox: load a block, give its arrays, make control
  arrangements of it, plant what a hypothesis asks for, say where the truth is and whether a detection
  hit it, and run the project's own method (the baseline).
- **Optionally, kinds of experiment of its own** (`EXPERIMENTS`): the code roles a hypothesis of that kind
  must supply, and an `evaluate` function that runs them on the project's blocks (with or without controls)
  and decides the outcome. A project that offers only its own kinds needs no planting and no baseline in its
  adapter. Tradingbots' strategies are one: `entries` and `exits`, scored against random entry.

The engine knows nothing of what the data are: arrays, arrangements of them, scores, and whether a
detection lies on what was planted. `research/example/` is a row of sensors, and the same engine runs
coronagraph pictures, radio spectra and market candles.

### A hypothesis's path

For the built-in recovery kind (a project's own kind goes from the guard and the feasibility check to its
`evaluate`, and from there to the register):

```mermaid
flowchart TD
    REQ[Request: brief, kind, viewpoint,<br/>register or not] --> ANS[Model's answer:<br/>idea, signal.py, detector.py]
    ANS --> GUARD{guard.py}
    GUARD -- refused --> REG[(register)]
    GUARD --> FEAS{project's feasible}
    FEAS -- refused twice --> REG
    FEAS --> SCREEN[Screen: a few strengths,<br/>first blocks]
    SCREEN -- under the bar --> REG
    SCREEN --> FULL[Full test per class:<br/>plant, detect, baseline, controls]
    FULL --> STATS[Threshold on calibration controls,<br/>false rate on held-out controls]
    STATS --> GATES{project's gates:<br/>gap, false rate, accept}
    GATES -- stopped --> REG
    GATES --> IND[Independent version<br/>from the words alone]
    IND --> REF[Reference signal<br/>the project planted]
    REF --> SEARCH[Search the real data:<br/>leads]
    SEARCH --> REG
    REG -. a candidate, by a person's decision .-> FINAL[final.py: sealed data,<br/>one test, fixed budget]
```

Every path ends in the register. A hypothesis refused by the guard before it ran is not counted among
those tried; one that ran on any block is, whatever happened after.

### The sandbox

Model-written code runs in `worker.py`, started in `/` with an allowlisted environment, inside Linux
user, mount, network and PID namespaces (`unshare`). Before any of the hypothesis's code is named to it,
the worker hides every folder at the top of the file system but the system's own (`/usr`, `/etc`, `/lib`,
`/proc`, `/sys`, `/dev`), and `/dev/shm`, then locks the hiding in a
nested namespace with an unprivileged id and no capabilities. Each call of the hypothesis's code runs in
a child that cannot write a file, fork or start a thread, and that reaches only its own pipes. Code whose
answer is scored (the detector) runs in children of a judge process, forked before the block was named,
and is handed one view at a time: never the plain data, the truth, or whether it is looking at a control.

The tests attack it with code written to get out, past the guard: reading other processes' memory or
environment, finding the planted truth in memory, unmounting the hiding, writing anywhere, forking,
reaching the network, forging an answer by printing. [reference/sandbox.md](reference/sandbox.md) lists
what is checked and what is not (it is a set of tested walls, not a proof).

### Statistics

`stats.py` sets each detector's threshold so that a set share of calibration control runs go over it,
then counts held-out control runs over that threshold, with exact Poisson bounds, and gives a verdict:
"shown" (the upper bound within the rate), "failed" (the lower bound over it) or "insufficient". The
baseline's threshold is set by the same rule on the same controls, to the same target rate, so the comparison is
like for like; that both then fire equally often is measured, and often "insufficient", not assumed. A gap is
the detector finding at least `GAP_DETECTOR` of the plantings (0.5 by default) where the baseline finds at most
`GAP_BASELINE` (0.2), each at its threshold for the same target rate.

### Records

Under the project's `OUT` folder:

| Record | Holds |
|---|---|
| `register.jsonl` | one row per hypothesis per outcome: idea, stages, measures, outcome, code hashes |
| `ledger.jsonl` | every measurement, with its provenance: when, which commit, which code |
| `hypotheses/` | each hypothesis's folder: the request text, the answer, its code, its lessons |
| `cells/` | each batch of requests as fixed at its first request: task, memory text, order |
| `inbox/` | requests written for a person to answer by hand, and the answers to collect |
| `blocks/`, `baseline/` | stored runs, keyed by everything that could change them |
| `findings.jsonl` (shared) | what a project publishes to the others: words only, scrubbed of paths and block names |

A stored run's key covers the hypothesis's code, each data file's SHA-256, the adapter, the worker, the
engine's trial and seed code, the project's `DEPENDS` files, the limits, imports, interpreter, numpy and
sandbox. A change reruns exactly what it touches. This is why the engine's own code is changed rarely
and deliberately: an edit to `engine.py`, `stats.py`, `guard.py` or `worker.py` reruns every stored trial
that used it.

### Models and the budget

`models.py` asks models through `claude -p` (run with `--safe-mode`, so nothing of the machine's own
Claude Code settings reaches the model) or the Anthropic API. Every project's `claude -p` calls go
through one queue on the computer and are checked against a weekly stop on the subscription's usage;
API calls reserve their most possible cost under a lock before they are sent, against a monthly cap.
The call log lives in the job system's register folder, which WSL and Windows share.

Requests come in cells of two per proposer: each model is asked once with the register and once without,
for the same task, in an order shuffled by the cell's number. That makes "does memory help" a
measurement.

## The job system

`cj run NAME -- COMMAND` starts a job under a supervisor that writes its output as it comes and records
how it ended. State is files (`process.json`, `progress.json`, `heartbeat`, `events.jsonl`, `log.txt`),
and the reader works out from them whether a job is queued, running, waiting, done, failed, stalled or
vanished, so no daemon has to stay up. Jobs reserve CPU, memory and GPU from one register per computer,
shared by every project and by WSL and Windows. `--after` queues a job behind another's end, release or
milestone. `cj watch` prints one line per event that needs the agent, for a Claude Code Monitor. A job
records the session that started it, so each session's report is its own work. Full detail in
[jobs/SPEC.md](../jobs/SPEC.md).

## Messages between sessions

`claude-link send WHERE SESSION TEXT` finds the session (by name, PID or project folder) and writes the
message into its inbox socket, or on Windows its named pipe, locally or over ssh. The message is
prefixed with who sent it and the exact command to reply to that process. Guide:
[claude-link.md](claude-link.md).

## Where it runs

The engine runs on Linux, or WSL on Windows: the sandbox needs unprivileged user namespaces. `cj` and
`claude-link` also run on native Windows, and `claude-link` reaches other machines over ssh. Installation
for each part is in its own page: [cj.md](cj.md), [hooks.md](hooks.md), [claude-link.md](claude-link.md).
