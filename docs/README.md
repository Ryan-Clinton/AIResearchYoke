# Documentation

## Start here

| Page | For |
|---|---|
| [showcase.md](showcase.md) | Fifteen real exchanges between agent sessions, by capability, with outcomes, verification and limits |
| [what-you-can-research.md](what-you-can-research.md) | Which research problems fit the engine, mapped across fields, and which do not |
| [adopting.md](adopting.md) | Using `cj`, `claude-link`, the working rules or the engine on their own, or beside an existing research workflow |
| [getting-started.md](getting-started.md) | Install, run the example in under a minute, and read every number it prints |
| [concepts.md](concepts.md) | The vocabulary: block, control, planting, gap, false rate, cell, register; and one hypothesis followed from request to register |
| [failure-modes.md](failure-modes.md) | How research by language models went wrong here, what now stops each failure, and the incident behind it |
| [research-on-research.md](research-on-research.md) | The balanced with-and-without-memory design, the questions it lets a project ask, and where it stands |
| [results.md](results.md) | What three production deployments have produced, failures included, with case studies |
| [evidence/](evidence/README.md) | Five cases as the engine kept them: request, answer, code, measurements, verdict |

## Guides

| Page | For |
|---|---|
| [guides/new-domain.md](guides/new-domain.md) | Building a domain and adapter for your own data, step by step |
| [guides/live-runs.md](guides/live-runs.md) | Asking models for hypotheses: cells, memory, budget, the manual workflow |
| [guides/final-test.md](guides/final-test.md) | Confirming a candidate once, on sealed data, under a fixed budget |
| [guides/hub.md](guides/hub.md) | Running several projects from one hub session: go and stop, the shared budget, reports and alerts |
| [guides/multi-project.md](guides/multi-project.md) | Several projects and agent sessions sharing one computer: reservations, queues, events |

## Reference

| Page | Covers |
|---|---|
| [reference/domain.md](reference/domain.md) | Every setting a domain can define, its default and what it decides |
| [reference/adapter.md](reference/adapter.md) | Every function an adapter defines, with signatures and constraints |
| [reference/hypotheses.md](reference/hypotheses.md) | What a model writes, what the guard refuses, the stages and the outcomes |
| [reference/statistics.md](reference/statistics.md) | Thresholds, gaps, false rates and their bounds, control splits, counting what was tried |
| [reference/sandbox.md](reference/sandbox.md) | The threat model, each layer of containment, and the tests that attack it |
| [reference/cli.md](reference/cli.md) | Every command and option |
| [reference/records.md](reference/records.md) | Every file the engine writes, field by field |
| [reference/configuration.md](reference/configuration.md) | Environment variables and the shared state folder |

## Agent operations

| Page | For |
|---|---|
| [governance.md](governance.md) | Roles, approval, messages, reviews, state on disk; what is enforced in code and what is instructed |
| [cj.md](cj.md) | The job system: long work that outlives agent sessions and wakes them when it needs them |
| [claude-link.md](claude-link.md) | Direct messages between agent sessions, across machines |
| [hooks.md](hooks.md) | The Claude Code hooks that connect sessions to their jobs |

## Background

| Page | For |
|---|---|
| [architecture.md](architecture.md) | How the parts fit, and the layout of the repository |
| [design-decisions.md](design-decisions.md) | Why the engine is built as it is, and what each choice costs |
| [limitations.md](limitations.md) | What it does not do or does not yet show |
| [references.md](references.md) | Work cited in the documentation |
| [checklist.md](checklist.md) | Readiness for outside use, item by item, with evidence |
