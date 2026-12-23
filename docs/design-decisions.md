# Design decisions

Why the engine is built the way it is. Each decision says what it rules out, and what it costs. The
reference pages say how each works; this page says why.

## Strict about evidence, open about questions

What a project lets its models investigate is wide: an idea is not ruled out because an earlier version
of it failed. What the engine accepts as evidence is narrow: controls, held-out data, a bar that rises
with the number tried, independently written plantings, and a person's decision before anything is
used.

*Rules out*: a research memory that hardens into dogma ("that was tried"), and the opposite, a pile of
plausible ideas with nothing to separate them.

## The models write hypotheses, never the test

Thresholds, controls, gates, baselines and evaluators belong to the project and the engine. A model's
code runs only in the roles a record kind names (a signal, a detector, a measure, or a project's own),
guarded on every path and sandboxed. A strategy that learned which requests pay off would replace one
method (`Engine.plan_request`) and nothing else.

*Rules out*: implementation drift into the test itself, and a model reporting success on a test it
wrote. *Costs*: a model cannot propose a better test. Changing the test is a person's decision, made from
stored results.

## Results are relative to the project's own method

Every detector is compared with the project's baseline, on the same views, each thresholded by the same rule
on the same controls for the same target false rate. A gap means finding what the project's method essentially cannot (at least half against at
most a fifth, by default), not doing a little better.

*Rules out*: "better than nothing" results, and small improvements that are within the noise of choosing
a threshold. *Costs*: a real but modest improvement over the baseline is recorded as no gap.

## Thresholds are never tested on the runs that set them

Control runs are split: some set each threshold, others measure the false rate at it. Three splits exist,
because each of the first two was found wanting on real data:

| Split | Sets the threshold on | Measures the false rate on | Use it when |
|---|---|---|---|
| `arrangement` | even-numbered control arrangements of the test blocks | odd-numbered ones of the same blocks | screening; quick, but the runs share blocks, so the verdict is not about other blocks |
| `block` | half the blocks | one run of each of the other blocks | claiming anything for a whole class; needs many blocks |
| `crossed` | each half of the blocks, in turn | the other half, one run a block, the arrangement turning from block to block | few blocks: every block is held out once and every arrangement is tested |

*In practice*: thresholds set on ten blocks of one star let about a third of other blocks' control runs
over a threshold meant to pass a tenth. Then, with only ten blocks, the block split moved a threshold by
a standard deviation between halves. Each led to the next split, decided from stored scores before any
live batch changed.

## No verdict says "validated"

The false rate's verdict is "shown", "failed" or "insufficient", from exact Poisson bounds. A pass on the
screen is "screened in", a pass at every gate is "gap", the search gives "leads (exploratory)". Only the
final test, once, on sealed data, can confirm.

*Rules out*: overclaiming by vocabulary. A model, or a person in a hurry, cannot round "gap" up to
"discovery", because the records never say it.

## How many were tried is counted, not remembered

The more hypotheses are tried, the likelier one passes by chance. The engine counts them from the
register, per kind and per class: screened-out ones included (a screen is a draw from the same pool), and
any that ran on at least one block, whatever happened next; only those refused before they ran are left
out. A hypothesis tested again, or given an independent version, counts once. The count goes to the
project's acceptance rule, so its bar can rise, and to the final test's budget.

*Rules out*: the garden of forking paths, where the hundredth idea's pass is reported as if it were the
first.

## A result is what ran it

Each block's runs are stored with a key of everything that could change them: the hypothesis's code, the
block's file contents by SHA-256, the adapter, the worker, the engine's trial and seed code, the files the
project names in `DEPENDS`, the limits, imports, interpreter, numpy version and sandbox. A change reruns
only what it touches; an interrupted stage resumes at the blocks not yet kept. The baseline's plain runs do
not depend on the hypothesis, so they are stored once per block and reused by every hypothesis.

*Rules out*: stale results presented as current, and rerunning hours of work because one file changed.
*Costs*: the engine's own core code is in every key, so changing it reruns everything that used it.
Changes to the engine are made rarely, one at a time, with their reason.

## The memory's worth is measured, not assumed

Requests come in cells: every proposer is asked the same task twice, once with the register of past
results and once without, in an order shuffled by the cell's number and recorded. Each request records
which memory it was shown, the SHA-256 of that text, and the text itself. Comparing outcomes of "full"
against "none" on new requests measures whether reading past results helps.

*Rules out*: building an elaborate memory on faith. *Costs*: half the requests are made without memory.
A project with too few tries can set `MEMORY = "register"`, and then contributes nothing to the measure.

## What is measured and what is said are kept apart

The register holds the engine's measurements. A proposer's lessons are kept only if the outcome and gap
they state match the measurements, and are shown to later proposers labelled as interpretation,
provisional and untested. A critic's notes are shown as arguments.

*Rules out*: a model's enthusiastic account of its own result becoming the record.

## What crosses between projects is words, and only by choice

A project that publishes puts each hypothesis's idea, outcome (negative ones included), measures and
interpretation in one shared file, with its provenance, and with its block names and paths scrubbed. Data,
leads and blocks never cross. A project that receives is shown other projects' findings, labelled as
measured on their data: an idea may carry over, a result does not.

*Rules out*: one project's result being treated as evidence in another's data, while still letting a
method that worked on coronagraph images be tried on radio spectra.

## Model code reaches nothing

The worker starts in `/` with an allowlisted environment, so no key or token of the launching process is
in its memory. Inside the sandbox it has no network, no home folders or drives, no writable temporary
folders, and cannot import a module that was not loaded before the files were hidden. Scored code runs in
children of a judge process forked before the block was named, each given one view and nothing else.
[reference/sandbox.md](reference/sandbox.md) has the layers and the tests that attack each.

*Costs*: Linux only (user namespaces), single-threaded hypothesis code, and adapters kept to numpy and the
standard library.

## One budget for every project

`claude -p` calls from every project on the computer go one at a time through one queue, each checked
against a weekly stop on the subscription's measured usage. API calls reserve their most possible cost
under a lock before they are sent, against a monthly cap, and settle with the real cost after.

*Rules out*: two projects each believing the budget is theirs. *Costs*: the weekly stop is a reading of
the past, so the one call that crosses it goes through.

## Locks are leases

A lock is a folder made atomically, holding its owner's token, renewed every 20 seconds for as long as it
is held. One not renewed for two minutes was left by a process that died, and is broken. Only its owner
removes it.

*Rules out*: both a crashed run blocking a project for ever, and a slow run having its lock broken under
it.
