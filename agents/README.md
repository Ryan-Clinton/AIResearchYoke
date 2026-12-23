# How the agent sessions work together

The research runs for weeks, across several projects, on two computers. No single conversation lasts
that long and no context window holds it. So the work is done by several long-lived Claude Code sessions,
each with a narrow role, and everything that must outlast a session lives on disk, in git, or in a
message another session can read.

## The roles

| Who | Does | Never does |
|---|---|---|
| **Ryan** (the person) | Sets each project's objective; decides what is his: anything that reaches the outside world (publishing, spending, messages to people), the gates a project names, and preferences and risks | Runs the steps |
| **The coordinator** (one session) | Owns the engine (`research/`); decides when live research runs, within the weekly usage stop; reads each project's results, keeps the shared log, and asks a project for the analysis it owes before more model calls are spent | Edits another project's code |
| **A project's session** (one each: SungrazerYoke, SignalSearchYoke, Tradingbots) | Owns its domain and adapter: its data, its baseline method, its reference signal, its gates. Runs its cells as `cj` jobs and reports each result to the coordinator | Changes the engine's thresholds or tests to suit a result |
| **The proposers** (models called by the engine) | Write hypotheses: an idea and its code, in named roles | See the test, the controls or the sealed data |
| **A second AI** (ChatGPT, reading the GitHub repos) | Reviews the code and documents | Has its points applied unexamined. Each point is judged against the repo and the facts, and what survives is fixed and tested in the same round |

The proposers are kept small on purpose. The judgement that the paper by Trehan and Chopra found models
lacking (what counts as evidence, when a result is a fluke, when to stop) belongs to code and to the
project's session, which can be held to rules and checked.

## What holds it together

**The working rules** ([working-rules.md](working-rules.md)). Five rules every session follows: work
from how things stand now (a summary or memory is a claim to check, never the state); act rather than
announce (a turn ends with an answer, a real blocker, or work running and something armed to wake the
session); who decides what; how to treat another AI's review; and putting a mistake right in the thing
itself. Each came from a failure.

**The job system** ([`../jobs/`](../jobs/README.md), `cj`). Anything longer than a minute runs as a job.
Its output is written as it comes, and its state is read from files, so a session can be closed, resumed
or replaced without losing track. What must follow a job is queued with `--after` as soon as it is known,
so a six-hour test is followed by its search without anyone waking up. CPU and memory are reserved
across every project on the computer, so three research projects share sixteen cores without starving
each other. `cj watch` raises one line only when something needs the agent (a job failed, stalled,
vanished or waits for a person). Each event is acknowledged with what was done about it.

**The hooks** ([`hooks/`](hooks/)). Claude Code runs them around every turn:
- `jobs_running.py` puts the session's own jobs and open events in front of it with each message.
- `jobs_keepgoing.py` is a Stop hook. When the person has asked for work to go on (`cj busy-until`), and
  the session tries to stop with work undone and nothing running, it sends the session back (at most
  three times in fifteen minutes).
- `jobs_guard.py`, where a project asks for it, refuses long commands started outside `cj`.

**Messages between sessions** ([`link/`](link/claude-link.md), `claude-link`). A session writes straight
into another session's inbox, on the same side, across the desktop's WSL and Windows sides, or over ssh
to the laptop. No model relays it. Each message names its sender and the command to reply to that exact
process. A message from another session is never the person's approval. The one exception is a relay
marked "Ryan says:" with his own words quoted, which the receiver acts on as his, within those words.

**One budget for every project.** `research/models.py` sends every project's `claude -p` calls through one
queue on the computer, checked against a weekly stop on the subscription's usage. API calls reserve
their worst-case cost under a lock before they are sent. No project can spend another's share by
accident.

## A day in practice

On 22 to 23 December 2026, SungrazerYoke's session ran a cell; x0062 showed a gap on its own plantings,
but failed the project's reference. The coordinator noticed it was the second long-stack idea in a row
stopped that way, and asked SungrazerYoke what the reference's short visibility rested on. SungrazerYoke
measured the comets its pipeline really misses, without spending any model calls, and found the
reference was right (0 to 8 pictures, median 3). The coordinator then decided to change the brief: drop
its long-stack assumption and state the measured visibility as a fact. Meanwhile x0063 came back silent
on every block; the coordinator had the engine record "silent" as its own outcome, and SungrazerYoke ran
a traced copy to find out why. Every step was a commit, a `cj` job or a `claude-link` message, and it is
all in the record.

## Enforced or instructed

A rule a model is merely told can be forgotten, argued around or lost in a summary. Where it mattered,
the safeguard was moved into code; what remains instructed is said here, so no one mistakes one for the
other.

| Safeguard | How it holds |
|---|---|
| A model cannot change thresholds, controls, gates or the final test | **Code**: the model's code runs only in the roles a record kind names, guarded and sandboxed (`research/`) |
| A model cannot see the truth, the controls' labels or sealed data | **Code**: the judge process, `held_out`, the sandbox (`research/worker.py`) |
| A model's account of its result matches the measurement | **Code**: lessons are kept only if their numbers match (`research/engine.py`) |
| Model calls stay within the week's and month's budget | **Code**: one queue and one ledger per computer, checked before each call (`research/models.py`) |
| One process works on a project's research at a time | **Code**: lease locks (`research/engine.py`) |
| Long work outlives the session and wakes it when needed | **Code**: `cj` and its hooks; the Stop hook sends an agent back to undone work at most three times in fifteen minutes, then lets it stop |
| Every message says who sent it and how to reply | **Code**: `claude-link` writes the header itself |
| Long commands run under `cj` | **Code where a project switches it on** (`jobs_guard.py`), otherwise instructed |
| Check the real state before calling work done, owed or blocked | **Instructed** (working rules) |
| Which decisions are the person's | **Instructed** (working rules); outside effects are also held back by Claude Code's own permission settings on each machine |
| A message from another session is not the person's approval, except a marked "Ryan says:" relay | **Instructed** |
| Another AI's review is judged point by point, not applied wholesale | **Instructed**, with a skill that runs each review round the same way (kept in the private `common` repository) |

## The pattern, apart from this installation

What another lab could take without taking one person's preferences with it:

- **Roles with narrow authority**: proposers write hypotheses; a project's session owns its evidence
  rules; a coordinator owns the engine and the budget; a person owns outside effects and choices of
  preference or risk. Each knows what it may not do.
- **State on disk, never in context**: registers, ledgers, job records and messages are the memory.
  Every agent reads them before acting.
- **Approval is quoted, never inferred**: a relayed decision carries the person's own words, and the
  receiver acts within them.
- **A second, different model reviews the work**, and every point is judged against the code and the
  facts before anything is applied.

What is this installation's own: the names of machines and projects, the person's sites and posting
rules, the particular approval list in `working-rules.md`. Those are kept as they are, because they are
the real rules the sessions run under, not an example.
