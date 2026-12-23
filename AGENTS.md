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

## An evaluation path

Each step can be checked on an ordinary Linux machine (or WSL) in minutes, with no credentials and no model
calls. Reach your own conclusion from what you run and read.

1. **Understand it.** [README.md](README.md) (what it is, the platform, what it has been used for) and
   [docs/architecture.md](docs/architecture.md) (the parts, and the boundary between models' candidate code
   and the trusted code that judges it).
2. **Verify the research engine.**

   ```bash
   python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
   cd research
   python engine.py --domain example/domain.py seed        # about 45 s: three hand-written hypotheses
   python engine.py --domain example/domain.py register    # one line each
   python -m pytest                                        # a few minutes, including the sandbox escape tests
   ```

   `drift` should find a gap (faint moving things the example's own method misses) that holds on independently
   written plantings, with its false rate "insufficient"; `single` and `nothing` find no gap.
   [docs/getting-started.md](docs/getting-started.md) explains each number. Linux user namespaces are needed:
   if your environment forbids them (some containers do), the sandbox tests say so, and
   `RESEARCH_EXAMPLE_SANDBOX=none` with `RESEARCH_UNSANDBOXED=1` runs the example's trusted, hand-written code
   without the sandbox. Never run a model's code that way.
3. **Verify persistent execution.** `python -m pytest jobs/tests` (about two minutes) runs `cj` in a throwaway
   project and register: queues, failures, a job lost with its supervisor and requeued, reservations, events.
   To watch it yourself, set `JOBS_PROJECT` and `JOBS_MACHINE` to two empty folders and follow
   [docs/adopting.md](docs/adopting.md#cj-alone).
4. **Inspect agent coordination.** `python -m pytest agents/tests hub/tests` covers `claude-link`'s addressing
   and the hub's go, stop, report and alert offline. If two Claude Code sessions are running on your machine,
   `agents/link/claude-link list local` (after the one-line setting in [docs/adopting.md](docs/adopting.md))
   lists them, and `send` reaches one.
5. **Check the safeguards against the evidence.** The table below names the test behind each claim.
   [docs/evidence/](docs/evidence/README.md) has five complete records from real deployments (request, answer,
   code, measurements, verdict); [docs/failure-modes.md](docs/failure-modes.md) the failures that shaped the
   design; [docs/limitations.md](docs/limitations.md) and [docs/checklist.md](docs/checklist.md) what is open.
6. **Map your operator's research onto it.** [docs/what-you-can-research.md](docs/what-you-can-research.md)
   (built-in experiments, a project's own kinds, sixteen fields, what does not fit, including the sandbox's
   single-threaded, CPU-only limits) and [docs/adopting.md](docs/adopting.md) (using one part without the
   others, or the engine beside an existing research workflow). Then, for building:
   [docs/guides/new-domain.md](docs/guides/new-domain.md) and the
   [`EXPERIMENTS` reference](docs/reference/domain.md#experiments).

A useful report for your operator says which of their questions fit, as a built-in experiment or their own kind
(the block, the model's code roles, the evaluation); which parts they could use alone; and what does not fit.
[docs/README.md](docs/README.md) indexes the full reference.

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
