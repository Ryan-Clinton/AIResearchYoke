# How AI research goes wrong here, and what stops it

This page is the engineering record behind the engine's design. Each section is a way that research done by
language models went wrong, or nearly did, during daily use on real data (coronagraph images, radio spectra,
market candles) from December 2026; what now stops it; and the incident that showed it was needed. The
dates are when the problem showed itself and the fix went in.

One lesson runs through all of it: every judgement left to the model eventually went wrong, and instructions
to the model did not hold. So almost every answer below is code the model cannot see or change.

## 1. Claiming success the measurements do not support

The model that proposed an idea is the worst judge of it. Left to describe its own result, it reports the
encouraging part.

- **Outcomes are written by the engine, from the measurements.** "gap", "no gap", "screened out", "gap, but
  its false rate failed in clean". No outcome says "validated" or "discovered", and a model writes none of
  them.
- **A model's own account is checked against two numbers.** After a test the proposer states the outcome
  and the strengths with a gap, then writes its lessons. The lessons are shown to later proposers only if
  those two structured fields match the measurements, and then labelled as interpretation, provisional and
  untested: any other number or cause the lessons mention is not checked.
- **A pass is a lead, not a result.** SignalSearchYoke has 25 hypotheses with a gap over its own search.
  Every lead checked so far either lies inside a known band of human radio interference (satellite
  navigation, air-route radar, Iridium) or was closed on inspection as the receiver's gain drifting
  ([evidence/radio-x0040](evidence/radio-x0040/)). The register calls them "leads (exploratory)".

## 2. Winning on a test the model designed for itself

A model that writes both the thing to find and the finder can make them fit each other perfectly, and learn
nothing about the real world.

- **A reference signal the project writes.** SungrazerYoke (18 December 2026) had four gaps on faint shapes
  the models had chosen themselves, none of which would have added a reported comet. Every detector with a
  gap is now also run on the project's own plantings, modelled on the real missed comets, and can be required
  to work there. Nine detectors have since been stopped by it
  ([evidence/comets-x0053](evidence/comets-x0053/)).
- **Independent plantings.** When a hypothesis shows a gap, a second model is given only its words, not its
  code, and writes its own planting code (`signal.py`); the original detector must still show the gap on
  those plantings where the project requires it. The detector itself is not re-written: this is independent
  injection, not an independent replication of the whole experiment.
- **The project's existing method is the baseline.** Every detector is compared with it, each thresholded by
  the same rule on the same controls for the same target false rate. A gap means doing better than what the
  project already does, not better than nothing.

## 3. Drifting from the idea to something easier

Faced with a hard implementation, a model quietly simplifies: the code no longer does what the idea says.

- **The model writes the hypothesis, never the harness.** Its code fills named roles (what to plant, how to
  detect it, or a project's own roles). Loading data, controls, thresholds, scoring and gates are the
  project's code and the engine's. A detector that simplifies itself is still scored against the same
  controls and the same baseline.
- **The planting is checked.** The adapter's `verify` confirms that what a hypothesis planted is what it said
  it planted. SungrazerYoke's x0059 (22 December) planted a comet 167 degrees from the lane it described; the
  check failed it before anything was measured.
- **Code that finds nothing anywhere is flagged as broken, not weak.** SungrazerYoke's x0063 (23 December)
  returned no detections on real data or any control. Its code had five silent exits. The engine now records
  that as "silent", and the project ran a traced copy to find which exit fired.

## 4. Statistics that look right and are not

The commonest failures were not the model's: they were in controls and splits that seemed reasonable until
a result looked too good.

- **Thresholds are never tested on the data that set them.** A detector's threshold is set on calibration
  controls; its false rate is measured on held-out controls, with exact Poisson bounds and a verdict of
  "shown", "failed" or "insufficient". Most verdicts are "insufficient", and the records say so.
- **The control split was found wanting, twice, and changed by measurement.** On 19 December 2026
  SignalSearchYoke found that thresholds set on ten blocks of one star let 39 to 45 of 120 runs of other
  blocks over, against a target of 12; the engine gained a split by block. On 22 December SungrazerYoke
  showed that with ten blocks the block split moves the threshold by a standard deviation, and the engine
  gained a crossed split (each half sets the threshold the other half tests). Both were decided from stored
  scores before any live batch switched.
- **A control that differs from the real data in some other way is a leak.** SungrazerYoke's "turned half
  round" control (20 December) made stars drift the wrong way, and three detectors fired on it alone. It now
  turns and reverses time, so stars drift as in the sky.
- **The blocks tested must stand for the whole class.** Sorting test blocks by name once made every test
  block one star's (19 December). Projects now interleave sources, sites or dates.

## 5. Trying until something passes

The more hypotheses are tried, the likelier one passes by chance, and an agent running for weeks tries a lot.

- **Every hypothesis tried is counted**, per kind and per class, from the register (screened-out ones
  included, since a screen is a draw from the same pool), and the count goes to the project's acceptance rule
  so its bar can rise. Tradingbots' bar for 17 strategies over 3 market classes was p < 0.00098; a strategy
  5.1% ahead of random entry at p = 0.12 was refused ([evidence/markets-x0013](evidence/markets-x0013/)).
- **Confirmation is a single, sealed test.** `final.py` runs once per candidate on data sealed from the
  start, under a budget of tests declared before the first candidate arrives, at alpha divided by that budget.
  It refuses a changed candidate, a second test or a changed budget; it computes the test's power before a
  candidate is frozen; and it records every accidental read of sealed data (Tradingbots lost two sealed months
  to a 60-day warm-up that reached into them).
- **Exploring is kept apart from inference.** A gap found by adaptive search over reused data is a lead.
  Only the final test is evidence of an effect.

## 6. Forgetting across long work

Over days, sessions restart, contexts are summarised, and an agent's memory of what was done drifts from
what was done.

- **The state is on disk, never in a context window.** The register holds every hypothesis and its outcome;
  the ledger holds every measurement with the code hashes and commit that produced it; `cj` holds every job,
  its log and what is queued after it. A session that restarts reads these rather than remembering.
- **A request is fixed when its batch begins.** Each cell of requests records its task, its memory text and
  its parents as they were at its first request, so results arriving mid-batch change nothing in it.
- **Results are keyed by everything that could change them**: the hypothesis's code, each data file's
  SHA-256, the adapter, the engine's code, limits, interpreter and sandbox. A run interrupted after six hours
  resumes at the blocks not yet kept, and a change reruns exactly what it touches.
- **The working rules start from "check how things stand now"**: a summary, a note or the agent's own earlier
  message is a claim to check against the files, the jobs list and the clock
  ([agents/working-rules.md](../agents/working-rules.md)).

## 7. Proposing the familiar

Models reach for the method they have seen most, whatever the data say.

- **The brief states facts of the data, measured, and prescribes no method.** On 23 December 2026
  SungrazerYoke's brief had been nudging proposers towards long image stacks, the textbook approach. Two
  long-stack ideas in a row were stopped by the project's reference. The project measured the comets its
  pipeline really misses (seen in 0 to 8 pictures, median 3), and the brief now states that and nothing about
  how to search.
- **Requests rotate through viewpoints and assumptions** that the project writes (`VIEWPOINTS`,
  `ASSUMPTIONS`), so a batch is not ten versions of the most familiar idea. An assumption that keeps leading
  nowhere is replaced: on 21 December the comet project swapped one that steered models to ideas that could
  not reach its thresholds.
- **Several models propose** (Opus and Sonnet by default), balanced in every batch.
- **What the sandbox allows is stated, not discovered.** `scipy.fft` starts threads, which the sandbox
  forbids; `numpy.fft` does not. The brief says so.

## How far this goes

The mechanisms answer overclaiming, self-serving tests, drift, statistical error and repeated trying in
code. Proposing the familiar and thin domain knowledge are answered only in part: rotating viewpoints and the
project's own measurements help, but the models still propose what they propose. Choosing which question is
worth asking is not answered at all: the project's people write the brief. Whether reading the register makes
proposals better is measured (by default half of each batch is asked without it; the market deployment opts out) rather than assumed; there are not yet
enough results to say.

Most of these mechanisms apply to the engine's built-in recovery experiments. A project that defines its own
kind of experiment ([what-you-can-research.md](what-you-can-research.md#your-own-kind-of-experiment)) keeps the
sandbox, the counting, the register and the final test, and builds its own controls into its evaluation.

## In practice

Terminal-style reconstructions of real exchanges, redrawn word for word from the saved sessions; [the showcase](showcase.md) has all fifteen, by capability.

<img src="img/conversations/a-radio-lead-closed.png" alt="Cross-platform scepticism: the last radio lead closed on the evidence" width="640">

**Cross-platform scepticism: the last radio lead closed on the evidence.** The hub, on WSL, answers the Windows research session's check of its last lead outside the interference bands; the session confirms the signal is as strong pointing away from the target, and closes it. **Outcome:** the last lead outside the interference bands closed; the session had checked it before the hub's message (13:42 to 13:44 UTC) and answered 26 s after it. **Verified by:** SignalSearchYoke commit 623e0b0: 'x0011's ripple at 1432.293 MHz is as strong in the OFF looks as in the ON ones, so no place outside the bands is left as a lead'. **Limits:** Exploratory leads, never claimed as detections. x0040's re-run under the new split was still running on 23 Dec. [As text](../tools/pictures/pictures.md#7-cross-platform-scepticism-the-last-radio-lead-closed-on-the-evidence) · [in the showcase](showcase.md#cross-platform-scepticism-the-last-radio-lead-closed-on-the-evidence)

<img src="img/conversations/a-wrong-benchmark.png" alt="When the benchmark itself is wrong: planted examples unlike the real thing" width="640">

**When the benchmark itself is wrong: planted examples unlike the real thing.** Four ideas passed the first level and found nothing on the real sky; the hub asks whether the planted comets differ from real ones; the session finds they do, and the engine gains a reference test. **Outcome:** the engine gained a reference test; production later found 0 of 72 reference plantings (SungrazerYoke 0f83460). **Verified by:** The engine gained the reference test in common commit f5659fe ("a project's reference planting, tested on every detector with a gap"); SungrazerYoke 0f83460 records that production finds none of the 72 reference plantings, and d11db5c the corrected count of misses. **Limits:** Nothing has passed the reference since; it may be too strict for some ideas. The session's first count of misses was wrong, and it corrected it. [As text](../tools/pictures/pictures.md#9-when-the-benchmark-itself-is-wrong-planted-examples-unlike-the-real-thing) · [in the showcase](showcase.md#when-the-benchmark-itself-is-wrong-planted-examples-unlike-the-real-thing)
