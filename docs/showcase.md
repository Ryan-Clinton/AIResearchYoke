# In practice: fifteen exchanges from real deployments

Each picture is a terminal-style reconstruction of a genuine exchange between Claude Code sessions, redrawn word for word
from the saved session with [tools/pictures](../tools/pictures/): the received message tidied (Claude Code's header removed, long
messages cut and marked […]), the reply exactly as written, names replaced in square brackets, and any editorial line marked
in brackets and italics. They are not screenshots taken at the time.

What they show is the infrastructure working: agents running, checking, recovering and disagreeing. None of them shows a
scientific discovery; several show a promising result taken apart, which is the engine doing its job.

Every entry links to its picture, the full exchange as text with what was checked and its limits, the mechanism, and the
verifying commit or record. Some commits are in the projects' own repositories, which are private: their ids are
given for the record, and the exchange's text says what each one changed. Full-size pictures are in [tools/pictures/pictures/](../tools/pictures/pictures/).

## Autonomous research

Long unattended work, agents disputing method, benchmarks found wrong, negative results reported plainly.

### Sustained autonomy: nine days of research with no message from the operator

One standing instruction, relayed by the hub through claude-link on 14 December; nine days later the same session, through five context summaries, still running experiments with the next queued.

- **Outcome:** 0 operator messages to the session in 9 days; 55 register entries; 5 context summaries survived.
- **Verified by:** Counted from the transcript, register, git and job folders. This session: 0 operator messages, 74 claude-link messages, 95 job and task notifications, 5 context summaries. Project-wide (not all this session's): 96 commits, 137 job records, 55 register entries analysed.
- **Limits:** No direct operator messages to this session; the operator was active elsewhere in the programme. None of the 55 entries became an adopted detector.
- **See:** [picture](img/conversations/nine-days-of-research.png) · [the exchange as text](../tools/pictures/pictures.md#3-sustained-autonomy-nine-days-of-research-with-no-message-from-the-operator) · mechanism: [cj](cj.md), [claude-link](claude-link.md), [the hub](guides/hub.md)

### Research agents criticising each other's method: the project rejects the hub's fix, then finds the flaw in its second design

The hub proposes a different control split; the project re-scores stored runs with the engine's own code, reproduces every recorded verdict as a check, and shows the change would swap which ideas fail. The hub builds a crossed split; the project finds it fails a sound idea at the current calibration and shows a stricter setting fixes it.

- **Outcome:** a proposed engine change rejected on evidence; the replacement corrected (calibration 0.08 to 0.04) and adopted.
- **Verified by:** Commits d0dc20c and 1086205 (SungrazerYoke) exist and hold the analysis and the stored-score JSON.
- **Limits:** The re-judged ideas did not become discoveries (x0038 then failed the reference; x0051 and x0055 had no winter gap). With 10 held-out runs the crossed split can stop an idea but never confirm one is clean, as the session says.
- **See:** [picture](img/conversations/agents-challenge-a-method.png) · [the exchange as text](../tools/pictures/pictures.md#4-research-agents-criticising-each-others-method-the-project-rejects-the-hubs-fix-then-finds-the-flaw-in-its-second-design) · mechanism: [statistics](reference/statistics.md), [the hub](guides/hub.md)

### When the benchmark itself is wrong: planted examples unlike the real thing

Four ideas passed the first level and found nothing on the real sky; the hub asks whether the planted comets differ from real ones; the session finds they do, and the engine gains a reference test.

- **Outcome:** the engine gained a reference test; production later found 0 of 72 reference plantings (SungrazerYoke 0f83460).
- **Verified by:** The engine gained the reference test in common commit f5659fe ("a project's reference planting, tested on every detector with a gap"); SungrazerYoke 0f83460 records that production finds none of the 72 reference plantings, and d11db5c the corrected count of misses.
- **Limits:** Nothing has passed the reference since; it may be too strict for some ideas. The session's first count of misses was wrong, and it corrected it.
- **See:** [picture](img/conversations/a-wrong-benchmark.png) · [the exchange as text](../tools/pictures/pictures.md#9-when-the-benchmark-itself-is-wrong-planted-examples-unlike-the-real-thing) · mechanism: [`REFERENCE`](reference/domain.md#reference)

### A negative result, with what the test could and could not detect

The first trading campaign found no strategy worth taking further; the session works out how large an edge the test could see, and recommends no more model spending that weekend.

- **Outcome:** no strategy found, and the size of edge the test could have seen worked out.
- **Verified by:** Tradingbots commit c8ead8c: 'First live research cell: one refused, three tested, no candidate; what the bar can and cannot see'.
- **Limits:** The hub's request said 'Don't loosen the bar'; the session kept it on that instruction. It also found and reported three faults in the run.
- **See:** [picture](img/conversations/a-negative-result-and-its-power.png) · [the exchange as text](../tools/pictures/pictures.md#15-a-negative-result-with-what-the-test-could-and-could-not-detect) · mechanism: [research on research](research-on-research.md)

### From the hub: the assumption to break is steering models to ideas that can't pay.

The hub reading a project's results and telling it that one of its own assumptions was wasting proposals; the project checking the arithmetic and changing it.

- **Outcome:** an assumption that could not pay replaced; the next proposal used the new one.
- **Verified by:** The 7.1 against 7.5 and the 10 over 16 pictures follow from 2.5 sigma times the square root of 8 and of 16.
- **Limits:** x0049 was the first proposal made under the new assumption.
- **See:** [picture](img/conversations/hub-steers-a-project.png) · [the exchange as text](../tools/pictures/pictures.md#2-from-the-hub-the-assumption-to-break-is-steering-models-to-ideas-that-cant-pay) · mechanism: [the hub](guides/hub.md), [claude-link](claude-link.md)

### Too early to say if anything promising is coming out of this?

The operator asked the hub for a verdict a week in: no breakthrough claimed, its own earlier statement corrected, and the radio leads put in proportion.

- **Outcome:** no breakthrough claimed; its own earlier statement corrected.
- **Verified by:** The 90% against 7% and 100% against 47% are the register's figures for x0015 at one planted strength.
- **Limits:** Both comet hypotheses it named (x0011, x0015) ended "no gap in ccor1-winter". The radio leads it discounted were all traced to known interference.
- **See:** [picture](img/conversations/too-early-to-say.png) · [the exchange as text](../tools/pictures/pictures.md#1-too-early-to-say-if-anything-promising-is-coming-out-of-this) · mechanism: [the hub](guides/hub.md)

## Agents working together

Messages between sessions across projects, machines and platforms, used for real engineering.

### Beyond research: one agent as another agent's customer, across machines

A telescope project's session on the laptop, using an Apify product another session owns, corrects its own bug report; the owning session finds and fixes a slow step.

- **Outcome:** 446 s to 168 s, $0.0089 to $0.0027, same 67 results.
- **Verified by:** cj job records: 20261222-195605-gh-live (build 2.4.5) SUCCEEDED 446 s $0.0089, 67 rows; 20261222-200759-gh-fast (build 2.4.6) SUCCEEDED 168 s $0.0027, 67 rows, same input.
- **Limits:** The session's "penny test runs, which you've approved" (20:08, not drawn) refers to a standing go whose original wording has not been located; the runs cost under a cent each.
- **See:** [picture](img/conversations/agent-as-customer.png) · [the exchange as text](../tools/pictures/pictures.md#5-beyond-research-one-agent-as-another-agents-customer-across-machines) · mechanism: [claude-link](claude-link.md)

### An agent wakes another to repair a production fault

Woken by the hub, the owning session fixes a memory leak in a news site's jobs and finds a second, older fault in its backup check.

- **Outcome:** peak memory 530 MB to 263 MB, identical output; a second, older fault found.
- **Verified by:** meanwhileinspace commit e73b717: peak memory 530 MB to 263 MB on the server data, with an identical report; the backup check fixed in the same commit.
- **Limits:** The diagnosis of the out-of-memory kills came from another session; this one's contribution is the fix, the measurement and the second fault. It also changed an unrelated test to pass the deploy gate, and said so.
- **See:** [picture](img/conversations/an-agent-repairs-a-fault.png) · [the exchange as text](../tools/pictures/pictures.md#8-an-agent-wakes-another-to-repair-a-production-fault) · mechanism: [claude-link](claude-link.md)

### A fault reported by one agent, fixed by another, on another platform

The Windows research session reports that stopping a cj job left its worker processes running; the session owning cj puts each job in a Windows job object and tests all three ways a job can end.

- **Outcome:** leftover workers that held 19 or more of 30 threads for up to 7 hours: fixed with Windows job objects.
- **Verified by:** common commit 9eb720c: 'cj: on Windows a job's command and its workers share a job object, so a stop ends them all'.
- **Limits:** Jobs started before the change are stopped with taskkill /T. The reporter's other suggestion was declined, with the reason.
- **See:** [picture](img/conversations/a-fault-fixed-across-platforms.png) · [the exchange as text](../tools/pictures/pictures.md#13-a-fault-reported-by-one-agent-fixed-by-another-on-another-platform) · mechanism: [cj](cj.md)

### Cross-platform scepticism: the last radio lead closed on the evidence

The hub, on WSL, answers the Windows research session's check of its last lead outside the interference bands; the session confirms the signal is as strong pointing away from the target, and closes it.

- **Outcome:** the last lead outside the interference bands closed; the session had checked it before the hub's message (13:42 to 13:44 UTC) and answered 26 s after it.
- **Verified by:** SignalSearchYoke commit 623e0b0: 'x0011's ripple at 1432.293 MHz is as strong in the OFF looks as in the ON ones, so no place outside the bands is left as a lead'.
- **Limits:** Exploratory leads, never claimed as detections. x0040's re-run under the new split was still running on 23 Dec.
- **See:** [picture](img/conversations/a-radio-lead-closed.png) · [the exchange as text](../tools/pictures/pictures.md#7-cross-platform-scepticism-the-last-radio-lead-closed-on-the-evidence) · mechanism: [failure modes](failure-modes.md)

## Work that survives failure

Long jobs interrupted by faults and reboots, and resumed from what was kept.

### Recovery for real: a long experiment lost, a reboot, and a resume that worked

An 11-hour run fails at its judging step; the session saves answers before judging; a reboot takes the stream; the hub asks it to resume; a mistaken stop of another job leaves a stale lock that stops it once more, and it resumes from 342 of 462 saved units.

- **Outcome:** resumed at 342 of 462 units after a stale lock stopped it; finished 180 of 180.
- **Verified by:** Commit 6cf5948 (answers kept a batch at a time, after the reboot lost the stream at 24 of 282 units). Job 20261215-004242-x0017-stream logged 'resuming with 342 units already answered' and reached 180 of 180 winter units (282 + 180 = 462).
- **Limits:** The first two attempts did not survive; the third did. The run ended 'no more comets before their report'.
- **See:** [picture](img/conversations/a-long-run-recovers.png) · [the exchange as text](../tools/pictures/pictures.md#6-recovery-for-real-a-long-experiment-lost-a-reboot-and-a-resume-that-worked) · mechanism: [cj](cj.md)

## Integrity and governance

Sandboxed debugging, authority checked rather than assumed, reviews judged, confirmation that cannot be retried.

### Debugging generated code without leaving the sandbox

A detector reports nothing anywhere; the session will not run the model's code outside the sandbox to see why, and traces it inside instead, with the hub's agreement.

- **Outcome:** model code kept inside the sandbox while it was debugged.
- **Verified by:** Commit 13bcaa5 (common) records the trace; the original is marked superseded by the traced copy.
- **Limits:** The trace script crashed once on a data-format assumption and was re-run from stored records. The session's guess at the cause was not checked.
- **See:** [picture](img/conversations/debugging-inside-the-sandbox.png) · [the exchange as text](../tools/pictures/pictures.md#11-debugging-generated-code-without-leaving-the-sandbox) · mechanism: [sandbox](reference/sandbox.md)

### Trust between agents is not authority: checking the operator's own words

The hub says live research no longer needs the operator's go each time; before acting on that, the session reads the operator's actual words, then proceeds without asking again.

- **Outcome:** acted on a peer's relay only after reading the operator's own words.
- **Verified by:** The operator's words of 11 Dec are in common's session transcript and in common's CLAUDE.md.
- **Limits:** The check was made by reading another session's transcript on the same machine.
- **See:** [picture](img/conversations/checking-delegated-authority.png) · [the exchange as text](../tools/pictures/pictures.md#10-trust-between-agents-is-not-authority-checking-the-operators-own-words) · mechanism: [governance](governance.md#messages-between-sessions)

### An outside AI's review judged, not obeyed

A pasted review from another AI: every point it raised for the project accepted, two of them only in part, and its 'proceed' not taken as the operator's go.

- **Outcome:** every point accepted, two in part; the design updated and pushed (4bd104a); the 'proceed' left to the operator.
- **Verified by:** The engine fix is common commit adc793d ("Research domains refuse the engine's own role names in their own kinds"), made by the engine's owning session the same afternoon.
- **Limits:** The operator pasted the review; the judgement after that is the agent's own.
- **See:** [picture](img/conversations/a-review-judged.png) · [the exchange as text](../tools/pictures/pictures.md#12-an-outside-ais-review-judged-not-obeyed) · mechanism: [the working rules](../agents/working-rules.md)

### A confirmation test that cannot be retried

The engine's final test spends itself before any sealed data are read, so a crash cannot be retried; the trading project adopts it the same night, with its budget declared in advance.

- **Outcome:** a sealed test spends itself before reading data; a crash cannot buy a retry.
- **Verified by:** Tradingbots commits abe2e0c and 9d15fa0; research/final.py in AIResearchYoke ('a test is taken only by the process that began it').
- **Limits:** No strategy from the engine has been taken through the final test; the frozen strategies the reply mentions are the project's own, frozen outside the engine.
- **See:** [picture](img/conversations/a-test-that-cannot-be-retried.png) · [the exchange as text](../tools/pictures/pictures.md#14-a-confirmation-test-that-cannot-be-retried) · mechanism: [the final test](guides/final-test.md)
