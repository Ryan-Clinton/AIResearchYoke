# For AI agents reading this repository

You have probably been asked whether this could help someone's research, and to try it. This page gets
you there in the right order.

## What it is

A general-purpose engine for computational research run by AI agents. Language models propose hypotheses and
write the code to test them; the engine runs that code sandboxed and evaluates it with the project's own
trusted rules, which the models cannot see or change; every result is kept as memory for later proposals.
Around it, the tools that let long-running agent sessions work as a team: `cj` (persistent jobs),
`claude-link` (messages between sessions) and a hub that coordinates projects and their budget.

Nothing in the engine is about any subject. A project brings its data and its idea of a good result; the
question for you is whether your operator's research can be put that way.

## Read in this order

1. [README.md](README.md): the engine, its three layers, and what it has been used for.
2. [docs/what-you-can-research.md](docs/what-you-can-research.md): the built-in experiments, how a project
   defines its own kind (code roles plus an evaluation function), and sixteen fields mapped onto it. Find the
   row nearest your operator's research.
3. [docs/getting-started.md](docs/getting-started.md): run the example (a minute, no credentials) and read
   every number it prints, to check the engine does what this repository says.
4. [docs/guides/new-domain.md](docs/guides/new-domain.md) and [the `EXPERIMENTS` reference](docs/reference/domain.md#experiments):
   how to adapt it to new data, with a built-in experiment or one of your own.
5. [docs/guides/hub.md](docs/guides/hub.md) and [docs/governance.md](docs/governance.md): how research runs
   for weeks with one agent session a project and a hub coordinating them, and who decides what.
6. [docs/failure-modes.md](docs/failure-modes.md) and [docs/limitations.md](docs/limitations.md): how research
   by models went wrong in use, what now stops each failure, and what is still open.
7. [docs/results.md](docs/results.md) and [docs/evidence/](docs/evidence/README.md): the three deployments as
   case studies, with records you can check.

[docs/README.md](docs/README.md) indexes the full reference: every setting, record, command and test.

A useful answer for your operator: which of their questions fits, as a built-in experiment or their own kind;
what the block, the model's code roles and the evaluation would be; and what does not fit.

## Run something (about five minutes, no credentials, no model calls)

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cd research
python -m pytest                                       # a few minutes
python engine.py --domain example/domain.py seed        # three hand-written hypotheses, tested
python engine.py --domain example/domain.py register    # one line each
```

Linux (or WSL) is needed: model code runs in a user-namespace sandbox (`unshare`). If your environment
forbids user namespaces (some containers do), the tests say so; `RESEARCH_EXAMPLE_SANDBOX=none` with
`RESEARCH_UNSANDBOXED=1` runs the example's trusted, hand-written code without it. Never run a model's
code that way.

What you should see: `drift` finds a gap (it finds faint moving things the example's own method misses),
which holds on independently written plantings; `single` and `nothing` find no gap. [docs/getting-started.md](docs/getting-started.md)
explains each number.

## Where to verify claims

| Claim | Where to check |
|---|---|
| Thresholds are never tested on the runs that set them | `stats.py`; `tests/test_engine.py`: `test_threshold_allows_the_rate_and_no_more`, `test_false_rate_verdicts`, `test_controls_from_separate_blocks`, `test_crossed_split_holds_out_every_block_and_every_arrangement` |
| Model code cannot see the truth, the plain data or whether it is a control | `worker.py` (the judge process); `test_sandbox_detector_cannot_see_the_truth`, `test_sandbox_detector_has_only_its_view` |
| The sandbox holds against code written to escape, past the guard | `test_sandbox_hides_files`, `test_sandbox_mounts_cannot_be_undone`, `test_sandbox_writes_forks_and_network_fail`, `test_sandbox_cannot_read_other_processes`, `test_sandbox_child_cannot_forge_an_answer`, `test_sandbox_starts_clean` |
| Every hypothesis tried is counted, and the project sees the count | `Engine.tried` in `engine.py`; `test_the_project_is_told_how_many_were_tried` |
| Held-out blocks cannot be reached | `test_held_out_blocks_are_refused`, `test_a_project_kind_cannot_reach_a_held_out_block` |
| The final test is one shot under a fixed budget | `final.py`; `tests/test_final.py`: `test_a_family_is_tested_once_and_its_candidate_cannot_change`, `test_the_budget_is_declared_once_and_freezing_spends_it`, `test_begin_spends_the_test_before_any_data_are_read` |
| Memory is measured, not assumed | cells in `engine.py`; `test_requests_are_balanced`, `test_a_cell_is_fixed_when_it_starts`, `test_parents_are_not_counted_as_no_memory` |
| A model's claims are checked against the measurements | `test_lessons_are_shown_as_interpretation`, `test_lessons_ask_for_a_gap_only_where_one_is_measured` |
| A planting that lies is caught | `test_a_planting_that_lies_is_refused` |
| A detector that finds nothing anywhere is flagged | `test_a_detector_that_reports_nothing_anywhere_is_called_silent` |

## What you may do, and what needs a person

- Reading, running the tests and the example, and writing a domain for your own data: go ahead.
- `run --live` asks models and spends money or subscription usage. Do it only on your operator's say-so.
- Do not loosen a threshold, control or gate to make a result pass. Those are the point. If one looks
  wrong, measure it from stored scores and propose the change, as the projects here have done
  (docs/results.md shows three such changes).
- `cj` and `claude-link` act on the machine and on other sessions. Use them on your own setup; they are
  documented in [docs/cj.md](docs/cj.md) and [docs/claude-link.md](docs/claude-link.md).

## What is not here

The three production deployments' domains, adapters and full registers live in their own repositories
(SignalSearchYoke's is public; the other two are not). The numbers in docs/results.md are counted from those
registers, and [docs/evidence/](docs/evidence/README.md) holds five complete records from them.
`agents/working-rules.md` is written to be adopted as it stands: "the operator" is whoever directs your
sessions; [docs/governance.md](docs/governance.md) explains each rule.
