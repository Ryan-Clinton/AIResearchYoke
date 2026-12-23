# AIResearchYoke

**A general-purpose engine for autonomous, evidence-driven AI research.**

AIResearchYoke is reusable infrastructure for running research with AI agents: language models propose
hypotheses and write the code to test them; the engine runs that code sandboxed, evaluates it with rules the
models cannot see or change, keeps every result (failures included) as memory for later proposals, and keeps a
team of long-running agent sessions working across projects for weeks.

Researchers define the problem, the data and how a result is judged. The engine handles the rest of the
workflow: proposing, executing, evaluating, recording, coordinating and confirming. Nothing in its code is about
any subject, so a new field needs a domain and an adapter of its own, not a change to the engine.

It was built on 4 December 2026 and has run on three unrelated problems since 5 December: faint comets in coronagraph
images, radio technosignatures in telescope spectra, and trading strategies in disguised market data. **136
entries tested by the morning of 23 December 2026, 116 of them written by models, every one kept, none claimed
as a discovery** (the register keeps growing: the report below, drawn at 12:18 UTC that day, shows 139): none has passed
every check, and the record shows exactly what stopped each.

![The hub's report: entries tested over time and what stopped each, across three projects](docs/img/hub-report.png)

*The hub's report on 23 December 2026, drawn from the three projects' registers.*

**Evaluating this repository, as a person or an AI agent?** Start with [AGENTS.md](AGENTS.md): a read-only path
through the source, tests and evidence, and a hands-on one that runs them, with no credentials or model calls.

## What makes it different

Each capability below links to where it can be seen working, how it works, and the tests that check it.

| Capability | See it | How it works | Verify it |
|---|---|---|---|
| **1. A trusted evaluation boundary.** Models write hypotheses and candidate code; loading the data, controls, thresholds, scoring, gates and the outcome's wording belong to trusted code the models cannot see or change | [a promising detector stopped](docs/evidence/comets-x0053/), [debugging inside the sandbox](docs/showcase.md#debugging-generated-code-without-leaving-the-sandbox) | [architecture](docs/architecture.md#the-platform), [sandbox](docs/reference/sandbox.md) | [`test_sandbox_*`](research/tests/test_engine.py), [AGENTS.md](AGENTS.md#where-to-verify-claims) |
| **2. Any kind of computational experiment.** Recovery, observation and reasoning (an argued idea with no code) are built in; a project can define its own kind: the code roles a model writes and the function that scores them | [market strategies, a project-defined kind](docs/evidence/markets-x0013/) | [what you can research](docs/what-you-can-research.md), [`EXPERIMENTS`](docs/reference/domain.md#experiments) | `test_a_project_kind_cannot_reach_a_held_out_block` |
| **3. Research on research.** In the default mode each batch asks every model the same task with and without the register of past results, so whether memory helps can be measured (a project can switch this off, and one of the three has) | [the design and where it stands](docs/research-on-research.md), [a negative result and its power](docs/showcase.md#a-negative-result-with-what-the-test-could-and-could-not-detect) | [cells](docs/guides/live-runs.md#requests-cells-and-memory) | `test_requests_are_balanced`, `test_a_cell_is_fixed_when_it_starts` |
| **4. Work that outlives the session.** `cj` runs jobs under their own supervisor; a job can wait for another's end or for a milestone part way through it, reserve cores and memory shared by every project, and raise events the agent must acknowledge; hooks bring the agent back to unfinished work | [a long run recovering after a reboot](docs/showcase.md#recovery-for-real-a-long-experiment-lost-a-reboot-and-a-resume-that-worked), [a real run across two sessions](docs/adopting.md#cj-alone) | [cj](docs/cj.md), [hooks](docs/hooks.md) | [`jobs/tests`](jobs/tests/test_jobs.py): `test_after_a_milestone_starts_before_the_job_that_named_it_has_ended`, `test_a_job_whose_supervisor_dies_is_vanished_and_requeue_runs_it_again` |
| **5. Agents that talk directly.** `claude-link` puts a message into another running Claude Code session's inbox, across projects, WSL and Windows and other machines, with a reply line and no model in between; a peer's message is never the operator's approval | [one agent as another's customer, across machines](docs/showcase.md#beyond-research-one-agent-as-another-agents-customer-across-machines), [a fault fixed across platforms](docs/showcase.md#a-fault-reported-by-one-agent-fixed-by-another-on-another-platform) | [claude-link](docs/claude-link.md), [governance](docs/governance.md#messages-between-sessions) | [`agents/tests`](agents/tests/test_claude_link.py): `test_an_ambiguous_name_is_refused_with_the_pids` |
| **6. A research programme, not a script.** The hub paces several projects through one shared subscription, tells each session when to run, stops them mechanically, and reports | [nine days unattended](docs/showcase.md#sustained-autonomy-nine-days-of-research-with-no-message-from-the-operator), [agents disputing a method](docs/showcase.md#research-agents-criticising-each-others-method-the-project-rejects-the-hubs-fix-then-finds-the-flaw-in-its-second-design), [the hub's report](docs/img/hub-report.png) | [the hub](docs/guides/hub.md) | [`hub/tests`](hub/tests/test_hub.py): `test_stop_pauses_model_calls_and_tells_the_session_and_go_lifts_it`, `test_an_unreadable_pause_file_stops_calls_rather_than_letting_them_go` |
| **7. Governance for long-running agents.** Short rules, refined incident by incident, against both overreach (outside effects, invented approvals, stale claims) and underreach (asking about what the agent owns, announcing instead of doing, stopping with work left) | [checking delegated authority](docs/showcase.md#trust-between-agents-is-not-authority-checking-the-operators-own-words), [a review judged](docs/showcase.md#an-outside-ais-review-judged-not-obeyed), [the failures behind them](docs/failure-modes.md) | [the rules](agents/working-rules.md), [governance](docs/governance.md) | [enforced or instructed](docs/governance.md#enforced-or-instructed): `test_stop_refuses_another_sessions_job_from_an_agent_without_force` |

### Easy to miss

| Mechanism | What it does | Where |
|---|---|---|
| Results keyed by content | A stored result is reused only while the code, data, settings, interpreter and sandbox that made it are unchanged; a seed is tested again when anything it rests on changes | [records](docs/architecture.md#records), `test_a_seed_is_tested_again_when_what_it_rests_on_changes`, `test_stored_blocks_are_reused_with_their_own_provenance` |
| Provenance | Every record says when and by what code its runs were made (`ran`), apart from when and by what code it was analysed (`analysed`); the two differ whenever stored runs are reused | [records](docs/reference/records.md#provenance) |
| Power planning for the final test | The sealed test's power is computed and recorded before any data are read, so a limited confirmation budget is not spent on a test that cannot answer | [final test](docs/guides/final-test.md), `test_power_matches_a_simulation_and_scipy`, `test_freezing_records_the_planned_power` |
| Findings shared between projects | A project can publish its results, in words only, for other projects' proposers to read. Implemented and tested; switched off (`PUBLISH = False`) in all three deployments so far | [findings.jsonl](docs/reference/records.md#findingsjsonl), `test_publishing_policy_and_words_only` |
| Kept code only | `cj run`, called by an agent, refuses code the project does not keep (`python -c`, a heredoc, a script outside the project or ignored by git), so every job's script can be read again later; a person at a terminal is not checked | [kept code](docs/cj.md#kept-code-and-scratch-code), `test_an_agent_cannot_run_a_git_ignored_scratch_script` |
| Events stay dealt with | An acknowledged event stays acknowledged across later reports and new jobs, with the words saying what was done | [cj events](docs/cj.md#events-and-acknowledgements), `test_an_acked_event_stays_dealt_with_across_later_reports_and_new_jobs` |
| Cores shared across projects | Jobs from different projects reserve threads from one register a computer, so two heavy jobs stagger rather than collide | [reservations](docs/cj.md#reservations-and---needs), `test_cpu_room_staggers_two_cpu_jobs_starting_together` |
| The engine without its proposers | An existing research agent can hand in its own hypotheses (seeds or by hand) and use only the testing and records | [adopting](docs/adopting.md#keeping-your-own-research-workflow) |
| Authority boundaries | A message from another agent carries no more authority than its sender; only a marked relay of the operator's own words counts as theirs | [working rules](agents/working-rules.md), [governance](docs/governance.md#messages-between-sessions) |

## The whole platform

```mermaid
flowchart TB
    OP([Operator: objectives, budget, outside effects]) --> HUB[Hub session<br/>pace, go and stop, reports]
    HUB <-- claude-link --> PA[Project session A] & PB[Project session B] & PC[Project session C]
    PA & PB & PC --> CJ[cj: jobs that outlive sessions,<br/>queues, reservations, events]
    CJ --> PROP
    subgraph ENG["Research engine: the same code for every project"]
        PROP[Models propose<br/>hypotheses and code] --> SAND[Guard and sandbox] --> EVAL[Trusted evaluation:<br/>the project's rules] --> REG[(Register: every result,<br/>its code and provenance)]
        REG -- memory, half of each batch by default --> PROP
        REG -. a candidate, by a person's decision .-> FIN[Sealed final test]
    end
    HUB -. pause and budget .-> PROP
```

| Layer | Parts | Usable alone? |
|---|---|---|
| **Research engine** | [`research/`](research/): proposing, guard and sandbox, statistics, gates, register, model budget, final test | Yes: Python, numpy, Linux or WSL |
| **Agent operations** | [`jobs/`](jobs/) (`cj`), [`agents/link/`](agents/link/) (`claude-link`), [`agents/hooks/`](agents/hooks/), [`hub/`](hub/) | Yes: `cj` and `claude-link` have nothing to do with research |
| **Governance** | [`agents/working-rules.md`](agents/working-rules.md), [docs/governance.md](docs/governance.md) | Yes: written for any operator |

The sandbox applies to the models' candidate code. The agent sessions around the engine act with their own
permissions, held to their work by the working rules, `cj`'s hooks and, for spending, the pause.
[docs/architecture.md](docs/architecture.md) has the detail.

## See it work

**Agents at work.** Three real exchanges, redrawn word for word from the saved sessions (terminal-style reconstructions, not screenshots taken at the time). [docs/showcase.md](docs/showcase.md) has fifteen, by capability, each with what was checked and its limits.

<img src="docs/img/conversations/nine-days-of-research.png" alt="Sustained autonomy: nine days of research with no message from the operator" width="720">

*Sustained autonomy: nine days of research with no message from the operator.* One standing instruction, relayed by the hub through claude-link on 14 December; nine days later the same session, through five context summaries, still running experiments with the next queued. **Outcome:** 0 operator messages to this session in 9 days; 74 messages from other sessions, 5 context summaries; project-wide in the same nine days, 55 register entries analysed. **Limits:** No direct operator messages to this session; the operator was active elsewhere in the programme. None of the 55 entries became an adopted detector. [As text](tools/pictures/pictures.md#3-sustained-autonomy-nine-days-of-research-with-no-message-from-the-operator) · mechanisms: [cj](docs/cj.md), [claude-link](docs/claude-link.md), [the hub](docs/guides/hub.md)

<img src="docs/img/conversations/agents-challenge-a-method.png" alt="Research agents criticising each other's method: the project rejects the hub's fix, then finds the flaw in its second design" width="720">

*Research agents criticising each other's method: the project rejects the hub's fix, then finds the flaw in its second design.* The hub proposes a different control split; the project re-scores stored runs with the engine's own code, reproduces every recorded verdict as a check, and shows the change would swap which ideas fail. The hub builds a crossed split; the project finds it fails a sound idea at the current calibration and shows a stricter setting fixes it. **Outcome:** the hub's first proposal rejected on stored evidence; its second corrected, and adopted (crossed split, calibration 0.04). **Limits:** The re-judged ideas did not become discoveries (x0038 then failed the reference; x0051 and x0055 had no winter gap). With 10 held-out runs the crossed split can stop an idea but never confirm one is clean, as the session says. [As text](tools/pictures/pictures.md#4-research-agents-criticising-each-others-method-the-project-rejects-the-hubs-fix-then-finds-the-flaw-in-its-second-design) · mechanisms: [statistics](docs/reference/statistics.md), [the hub](docs/guides/hub.md); commits d0dc20c and 1086205 in the project

<img src="docs/img/conversations/agent-as-customer.png" alt="Beyond research: one agent as another agent's customer, across machines" width="720">

*Beyond research: one agent as another agent's customer, across machines.* A telescope project's session on the laptop, using an Apify product another session owns, corrects its own bug report; the owning session finds and fixes a slow step. **Outcome:** 446 s to 168 s and $0.0089 to $0.0027 for the same 67 results. **Limits:** a single measured comparison, one input, one run each. [As text](tools/pictures/pictures.md#5-beyond-research-one-agent-as-another-agents-customer-across-machines) · mechanism: [claude-link](docs/claude-link.md); the cj job records hold both runs

**Work outliving a session.** A real `cj` run in a throwaway project: one session queues two jobs and leaves;
another, ten seconds later, finds both done and waiting to be acknowledged.

```
$ cj run fetch -- sh -c "echo downloading; sleep 6; echo 120 files"
$ cj run analyse --after fetch -- sh -c "echo analysing 120 files; sleep 3; echo result: 7 candidates"

$ cj status --all          # the second session
Needs the agent (ack each: cj ack EVENT "what was done"):
  ! 13:30 UT fetch done: 120 files  [20261223-133006-fetch-5b8267:end]
  ! 13:30 UT analyse done: result: 7 candidates  [20261223-133006-analyse-6f276f:end]
```

The whole run is in [docs/adopting.md](docs/adopting.md#cj-alone).

**A promising result, stopped.** Comet hypothesis x0053 beat the production pipeline on its own plantings
(92% against 7% at one strength in winter) and found none of the project's reference comets. Its proposer had
argued that the earlier gaps came from comets' tails; the project measured the eight real comets its pipeline
missed and found no tail (-0.056, standard error 0.075). The record, from the request the model was given to
the measurement that settled it, is in [docs/evidence/comets-x0053](docs/evidence/comets-x0053/).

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

Model code runs single-threaded, on the CPU, offline, without file access and within per-call time and memory
limits (`CALL_S`, `MEM_GB`). That suits algorithms, heuristics, statistical models and small simulations. A
large training run or a GPU simulation would be launched by the project's own trusted code, with the model's
contribution limited to what that code takes from it.

## Use the parts on their own

Each part can be adopted without the others, and none needs you to replace your current workflow: `cj` for
agents that lose track of long jobs, `claude-link` for sessions that need to talk, the working rules for agents
that overreach or keep asking, and the engine for a research agent that should not judge its own results. An
existing research agent can hand the engine only the step of testing ideas, as seeds or by hand, and go on
choosing questions and writing papers itself. [docs/adopting.md](docs/adopting.md) shows each.

## Research on research

Does giving research agents a memory of past results make them better? The engine does not assume so. Each
batch (a cell) asks every proposing model the same task twice, with and without the register, in a shuffled
order fixed before the first request, and the same evaluation judges both. That lets a project ask whether
memory raises the rate of results, reduces repeated ideas, anchors models on past approaches, or helps some
models more than others, and at what cost. On 23 December 2026 there were 23 such requests with the register
and 24 without: too few to answer, and the comparison has known imperfections. The design, the questions and
its status are in [docs/research-on-research.md](docs/research-on-research.md).

## Try it

Linux or WSL, Python 3.12 or later. No credentials, no model calls.

**Before running model-written code on your own computer**, read [SECURITY.md](SECURITY.md). The sandbox is a
research preview: it hides the network, the home folder and other processes, but some system folders stay
readable and some known openings remain ([sandbox reference](docs/reference/sandbox.md)). Run live
research as an ordinary user, in a machine or virtual machine kept for it, never as root. The example below
runs only hand-written code.

```bash
git clone https://github.com/Ryan-Clinton/AIResearchYoke && cd AIResearchYoke
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cd research
python engine.py --domain example/domain.py seed       # about 10 to 45 s, sandboxed
python engine.py --domain example/domain.py register
```

The example is a row of 512 sensors with noise and interference, and three hand-written hypotheses. One
proposes faint things moving along the row, which the example's own method cannot see in any single reading:

```
seed_drift: gap, leads (exploratory) (gap at [5.0]), 7 s
seed_nothing: no gap, 1 s
seed_single: no gap, 1 s
```

At strength 5.0 the drift detector finds 90% of the planted things against the method's 3%, each thresholded
on controls for the same target false rate, and it finds independently written plantings too. It stays
*exploratory*: its held-out control runs are too few to show that its false rate is within the target, and the
engine says "insufficient" rather than rounding it up. The other two hypotheses are controls on the engine itself.
[docs/getting-started.md](docs/getting-started.md) explains every number. Every suite can also be run from a fresh
clone on GitHub, by hand ([.github/workflows/tests.yml](.github/workflows/tests.yml)).

An AI agent evaluating the repository for someone should start with [AGENTS.md](AGENTS.md): it sets out how to
verify each claim and how to judge whether the operator's own research would fit.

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

## Running a research programme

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

## Reliability: how a recovery hypothesis is tested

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
- **Whether that memory helps is an experiment**: in the default mode each batch asks every model the same task
  with and without the register ([research on research](docs/research-on-research.md)). The design is in place;
  the answer is not in yet.

A model never writes or changes a threshold, a control, a gate or the final test. Its own account of a result
is shown to later models only if the outcome and gap it states match the measurements, and then as
interpretation, never as a finding.

What is enforced by code and what only by instruction is set out in
[docs/governance.md](docs/governance.md#enforced-or-instructed); what is not yet done or not yet shown is in
[docs/limitations.md](docs/limitations.md). Related work is listed in [docs/references.md](docs/references.md).

## Documentation

| Start | Build | Look up | Operate |
|---|---|---|---|
| [What you can research](docs/what-you-can-research.md), [Getting started](docs/getting-started.md) | [A new domain](docs/guides/new-domain.md) | [Domain settings](docs/reference/domain.md) | [Governance](docs/governance.md) |
| [Concepts](docs/concepts.md) | [Live runs](docs/guides/live-runs.md) | [Adapter](docs/reference/adapter.md) | [cj](docs/cj.md) |
| [Failure modes](docs/failure-modes.md), [Research on research](docs/research-on-research.md) | [The final test](docs/guides/final-test.md) | [Hypotheses](docs/reference/hypotheses.md) | [claude-link](docs/claude-link.md) |
| [Results](docs/results.md), [Evidence](docs/evidence/) | [The hub](docs/guides/hub.md), [several projects](docs/guides/multi-project.md) | [Statistics](docs/reference/statistics.md) | [Hooks](docs/hooks.md) |
| [Design decisions](docs/design-decisions.md) | [Adopting one part](docs/adopting.md) | [Sandbox](docs/reference/sandbox.md) | [Architecture](docs/architecture.md) |
| [Limitations](docs/limitations.md), [References](docs/references.md) | | [CLI](docs/reference/cli.md), [Records](docs/reference/records.md), [Configuration](docs/reference/configuration.md) | |

An AI agent reading this repository should start with [AGENTS.md](AGENTS.md).

## Status

In daily use since December 2026. Stored results rest on the engine's core files, so they
change rarely and one change at a time ([CONTRIBUTING.md](CONTRIBUTING.md)). Readiness for outside use is
tracked item by item in [docs/checklist.md](docs/checklist.md), and what it does not do is in
[docs/limitations.md](docs/limitations.md). To cite it: [CITATION.cff](CITATION.cff).

## Licence

Apache-2.0: see [LICENSE](LICENSE).
