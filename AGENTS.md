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

## Two ways to evaluate it

Reach your own conclusion from what you read and run. Both routes cover the whole platform, not only the
research engine; the second needs a Linux shell (or WSL) and a few minutes, with no credentials and no model
calls.

### Read-only (browsing or connected agents)

1. **What it is and how it fits together.** [README.md](README.md) (the capability table links each claim to an
   example, its mechanism and its tests) and [docs/architecture.md](docs/architecture.md) (the parts, and the
   boundary between models' candidate code and the trusted code that judges it).
2. **The claims and their tests.** The table under [Where to verify claims](#where-to-verify-claims) names the
   test function behind each claim, for the engine and for the agent infrastructure. Test names are written as
   sentences; read the test bodies in [research/tests](research/tests/test_engine.py),
   [jobs/tests](jobs/tests/test_jobs.py), [agents/tests](agents/tests/test_claude_link.py) and
   [hub/tests](hub/tests/test_hub.py).
3. **Real exchanges.** [docs/showcase.md](docs/showcase.md): fifteen exchanges between agent sessions from real
   deployments, by capability, each with its measured outcome, the commit or job record that verifies it, its
   limits, and the full text. Start with
   [nine days unattended](docs/showcase.md#sustained-autonomy-nine-days-of-research-with-no-message-from-the-operator),
   [agents disputing a method](docs/showcase.md#research-agents-criticising-each-others-method-the-project-rejects-the-hubs-fix-then-finds-the-flaw-in-its-second-design)
   and [one agent as another's customer](docs/showcase.md#beyond-research-one-agent-as-another-agents-customer-across-machines).
   The text of each is in [tools/pictures/pictures.md](tools/pictures/pictures.md); no image needs to be read.
4. **Real records.** [docs/evidence/](docs/evidence/README.md): five hypotheses exactly as the engine kept them
   (request, answer, code, measurements, verdict), indexed by what each shows.
5. **Research on research.** [docs/research-on-research.md](docs/research-on-research.md): how each batch measures
   whether the register of past results helps, the questions that allows, and why it is not yet answered.
6. **What went wrong and what is open.** [docs/failure-modes.md](docs/failure-modes.md),
   [docs/limitations.md](docs/limitations.md), [docs/checklist.md](docs/checklist.md).
7. **Fit with your operator's work.** [docs/what-you-can-research.md](docs/what-you-can-research.md) (built-in
   experiments, a project's own kinds, sixteen fields, what does not fit, the sandbox's single-threaded,
   CPU-only limits) and [docs/adopting.md](docs/adopting.md) (one part without the others, or the engine beside
   an existing research workflow).

### Hands-on (coding agents)

Every command runs from the repository root.

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

# The research engine: three hand-written hypotheses tested end to end (about 45 s)
python research/engine.py --domain research/example/domain.py seed
python research/engine.py --domain research/example/domain.py register

# The test suites
(cd research && python -m pytest)     # the engine, its sandbox escape probes among them (a few minutes)
python -m pytest jobs/tests           # cj in a throwaway project and register (about two minutes)
python -m pytest agents/tests         # claude-link's addressing
python -m pytest hub/tests            # the hub: go, stop, pause, report, alerts, offline
```

In the register, `drift` should show a gap (faint moving things the example's own method misses) that holds on
independently written plantings, with its false rate "insufficient"; `single` and `nothing` find no gap.
[docs/getting-started.md](docs/getting-started.md) explains each number. The sandbox needs Linux user
namespaces: where they are forbidden (some containers), the sandbox tests say so, and
`RESEARCH_EXAMPLE_SANDBOX=none` with `RESEARCH_UNSANDBOXED=1` runs the example's trusted, hand-written code
without it. Never run a model's code that way.

To watch `cj` yourself, point `JOBS_PROJECT` and `JOBS_MACHINE` at two empty folders and follow
[docs/adopting.md](docs/adopting.md#cj-alone). If two Claude Code sessions are running on the machine,
`agents/link/claude-link list local` (after the one-line setting in [docs/adopting.md](docs/adopting.md))
lists them. To build a project of your own: [docs/guides/new-domain.md](docs/guides/new-domain.md) and the
[`EXPERIMENTS` reference](docs/reference/domain.md#experiments).

### A useful report

Which of your operator's questions fit, as a built-in experiment or their own kind (the block, the model's code
roles, the evaluation); which parts they could use alone; what does not fit, and why.
[docs/README.md](docs/README.md) indexes the full reference.

## Where to verify claims

**The research engine** ([research/tests/test_engine.py](research/tests/test_engine.py)):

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
| Stored results are reused only while what made them is unchanged | `test_stored_blocks_are_reused_with_their_own_provenance`, `test_a_seed_is_tested_again_when_what_it_rests_on_changes` |
| The final test's power is planned before any data are read | `tests/test_final.py`: `test_power_matches_a_simulation_and_scipy`, `test_freezing_records_the_planned_power` |
| Findings shared with other projects carry words only (switched off in all three deployments) | `test_publishing_policy_and_words_only` |

**The agent infrastructure** ([jobs/tests/test_jobs.py](jobs/tests/test_jobs.py),
[agents/tests/test_claude_link.py](agents/tests/test_claude_link.py), [hub/tests/test_hub.py](hub/tests/test_hub.py)):

| Claim | Where to check |
|---|---|
| A job can start when another reaches a milestone, before it ends | `test_after_a_milestone_starts_before_the_job_that_named_it_has_ended` |
| A job lost with its supervisor is seen as vanished and can be run again | `test_a_job_whose_supervisor_dies_is_vanished_and_requeue_runs_it_again` |
| An agent cannot stop another session's job without saying so | `test_stop_refuses_another_sessions_job_from_an_agent_without_force` |
| An acknowledged event stays dealt with | `test_an_acked_event_stays_dealt_with_across_later_reports_and_new_jobs`, `test_ack_refuses_an_event_that_is_not_open_and_one_without_words` |
| Reservations share a computer's cores between projects | `test_cpu_room_staggers_two_cpu_jobs_starting_together`, `test_cpu_room_refuses_threads_beyond_what_other_reservations_leave` |
| An agent's job runs only code the project keeps | `test_an_agent_cannot_run_a_git_ignored_scratch_script`, `test_a_person_at_a_terminal_is_not_checked_for_scratch_code` |
| A standing ask reaches every session of the project | `test_busy_until_done_standing_is_shown_to_another_session_of_the_project` |
| A message reaches exactly one session, or is refused | `test_an_ambiguous_name_is_refused_with_the_pids`, `test_a_from_name_must_reach_exactly_one_session`, `test_the_reply_line_gives_the_pid` |
| The hub's stop is mechanical, and fails closed | `test_stop_pauses_model_calls_and_tells_the_session_and_go_lifts_it`, `test_stop_all_pauses_every_project_and_go_for_one_cannot_lift_it`, `test_an_unreadable_pause_file_stops_calls_rather_than_letting_them_go` |
| Model calls share one queue and one budget across projects | `research/tests/test_engine.py`: `test_claude_calls_queue_and_see_each_others_readings`, `test_budget_reservations_hold_under_concurrency` |
| The hub's report comes from the records, not from a model | `test_the_report_and_digest_come_from_the_records` |

What the working rules hold by code and what only by instruction: [docs/governance.md](docs/governance.md#enforced-or-instructed).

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
