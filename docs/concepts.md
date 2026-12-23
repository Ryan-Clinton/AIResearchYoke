# Concepts

The engine has a small vocabulary, used the same way everywhere in the code, the records and these
pages. This page defines it, then follows one hypothesis through a study.

## The shape of a study

A **project** has data or a problem set it understands, and a way of judging what is better than what it
already has. Models propose hypotheses and write code; the engine runs the code and the project's rules
judge it. The engine's job is to tell an idea that works from one that has only found a way to look good.

A project can define its own kind of experiment (the code roles a model writes, and the trusted function that
evaluates them: see [what-you-can-research.md](what-you-can-research.md#your-own-kind-of-experiment)). The rest
of this page follows the built-in kind with the most machinery, **recovery**: there is something real in the
data that the project's existing method misses, and models propose what it might be and write code to find it.

It does that the way an experimental scientist would. It plants known examples of the proposed thing into
real data, at a range of strengths, and asks whether the proposed detector finds them where the project's
own method does not. It sets the detector's threshold on **controls**, which are versions of the data that
cannot contain the real thing. It then checks, on separate controls held back for the purpose, that the
threshold does not fire too often by chance. Planting code written independently, by another model from
the idea's description alone, must show the same gap. A candidate that survives all that is still only a
lead, until it passes a single test on data sealed away from the start.

## Terms

### Data

**Block**: the unit of data the engine tests on: a window of images, one observation's spectra, a
quarter of market prices, a run of sensor readings. A project's adapter loads one block at a time. The
engine never looks inside it.

**Class**: a group of blocks that should behave alike: quiet against noisy data, one camera against
another, one season against another. Results are kept per class, because a method that works in quiet
data and fails in busy data should be recorded as exactly that.

**Required class**: a class where a hypothesis must show its worth before it is tested anywhere else
(`REQUIRED`).

**Test blocks**: the first `TEST_BLOCKS` blocks of a class, which the engine tests on. They must stand for
the whole class, so a project interleaves sources, sites or dates rather than sorting by name.

**Held-out block**: a block kept for the final test. The engine refuses to run any code on it.

### Arrangements and controls

**Arrangement**: one way of presenting a block's data. The **true arrangement** is the data as recorded.

**Control arrangement**, or **control**: the same data arranged so that the real thing cannot be in it,
while everything else is kept: frames in shuffled time order, an image mirrored, readings out of order,
the wrong choice of which observation is pointed at the target. The adapter defines them. A detector that
scores as high on controls as on the true arrangement has found something about the data, not the thing.

**Control run**: one control arrangement of one block, searched as a real block would be.

**Calibration runs**: the control runs used to set a threshold. **Held-out runs**: the control runs kept
apart to measure the false rate at that threshold. Which runs are which is decided by the **control
split** (`CONTROL_SPLIT`): alternate arrangements of the same blocks, separate blocks, or crossed halves.

### Hypotheses

**Hypothesis**: one proposal and its code, kept in its own folder with an id (`x0042_new`). A model writes
it, or the project writes it by hand as a **seed**.

**Record kind**: what sort of hypothesis it is. **Recovery** (plant something, detect it) is the main
kind; **observation** (a difference between real and control data) and **reasoning** are the engine's
others; a project can add its own kinds with their own roles and evaluation.

**Roles**: the pieces of code a record kind asks for. A recovery hypothesis has a **signal** (`signal.py`,
which plants examples of the proposed thing into a block's arrays) and a **detector** (`detector.py`,
which looks at one view of a block and returns scored detections).

**Planting**: what `signal.py` adds to the true arrangement, at a given **strength** (in units the
hypothesis states). The adapter records the **truth** (where each planted item is) and decides whether a
detection is a **hit**.

**View**: what a detector is shown: one arrangement of one block, planted or not, true or control, with
nothing to say which.

**Baseline**: the project's own method, run on exactly the same views and judged by exactly the same rule.
A result is always relative to it.

### Measurements

**Threshold**: the score a detection must exceed to count, set on calibration runs so that a share `RATE`
of them (or the stricter `CAL_RATE`) go over it. Detector and baseline each get their own threshold by the
same rule.

**Recovery share**: the share of planted items a method finds above its threshold, at each strength.

**Gap**: a strength where the detector finds at least `GAP_DETECTOR` (default half) of the planted items
and the baseline at most `GAP_BASELINE` (default a fifth). A gap is the engine's definition of "finds what
the project's method misses".

**False rate**: the share of held-out runs with anything over the threshold, with exact Poisson bounds.
Its **verdict** is "shown" (the upper bound is within `RATE`), "failed" (the lower bound is over it) or
"insufficient" (too few runs to say).

**Tried**: how many hypotheses of a kind, and in a class, have been tried so far, counted from the
register. The more ideas tried, the likelier one passes by chance; the project's acceptance rule is given
the count so its bar can rise with it.

### Stages and gates

**Screen**: an optional quick test on a few strengths and blocks first; an idea that finds too little
there is recorded as "screened out (not fully tested)". A share of screened-out ideas is tested in full
anyway, so the screen's own misses can be counted.

**Gate**: a rule that stops a hypothesis from going further: no gap in a required class, a failed false
rate (`FALSE_RATE_GATE`), the project's own acceptance (`accept`), no gap on the reference signal
(`REFERENCE_GATE`).

**Independent version**: a second planting code (`signal.py`) for the same idea, written by a different
model from the idea's words alone, never its code. The original detector must show the gap on these
plantings too, in the classes `REPLICATE` names. Only the planting is re-written, not the detector: it guards
against a detector tuned to its own author's plantings, and is not an independent replication of the
experiment.

**Reference signal**: plantings the project writes itself, modelled on the real thing it is after. Every
detector with a gap is also run on them, so a detector that only finds shapes it chose for itself is seen
for what it is.

**Search**: running a detector that passed on the real data, at its own threshold, to list **leads**:
places to look at, never findings.

**Outcome**: the one line the engine writes for each hypothesis: "gap", "no gap", "screened out", "gap, but
its false rate failed in clean", "gap, leads (exploratory)" and so on. It is computed from the
measurements, never written by a model.

### Records

**Register**: one row per hypothesis per outcome (`register.jsonl`): the idea, every stage's measures, the
outcome and the hashes of the code. Failures are kept like successes.

**Ledger**: every measurement with its provenance (`ledger.jsonl`): when, which commit of the engine,
which code.

**Stored runs**: each block's trials, kept under a key of everything that could change them, so a rerun
reuses what has not changed and redoes exactly what has.

### Models

**Proposer**: a model asked for hypotheses (by default Opus and Sonnet).

**Request**: one ask to one proposer: the project's brief, a kind of request (new, revisit, combine,
explain, replicate), a viewpoint and an assumption to break, and, depending on the memory condition, the
register of past results.

**Cell**: a batch of requests, two per proposer, the same task asked once with the register and once
without. Fixed at its first request, so results arriving during it change nothing in it. Cells are how
the worth of memory is measured.

**Memory condition**: what a request was shown: "full" (the register), "parents" (only the hypotheses it
builds on) or "none".

**Lessons**: a proposer's own reading of its result, kept only if its numbers match the measurements, and
shown to later proposers as interpretation, never as a finding.

**Critic**: every fourth request, a model is asked to criticise a hypothesis's plausibility and prior art.

### The final test

**Sealed data**: data no hypothesis touched, kept for confirmation.

**Budget**: the most candidate families that will ever be tested, declared before the first one is.
Each is tested once, at alpha divided by the budget.

**Family**: a candidate frozen for its final test: the SHA-256 of its files is recorded, and freezing
spends one test of the budget. A changed candidate, a second test or a changed budget is refused.

**Unit**: one number per sealed period (a month's excess, say) that the project computes from its own
sealed data and hands in. The final test reads no data itself.

## One hypothesis, start to end

1. The engine writes a request: the brief, a kind, a viewpoint, an assumption, and (for half the cell)
   the register.
2. A model answers with an idea and code. The engine reads the code blocks by role.
3. The guard refuses code that imports what the project does not allow, or reaches for files, frames or
   `ctypes`.
4. The project's `feasible` check may refuse an idea that cannot be judged at all. It is asked once more,
   told why.
5. The screen, if the project uses one, tries a few strengths on a few blocks.
6. The full test, per class: for each test block, the true arrangement planted at each strength, and every
   control arrangement, are given to the detector and the baseline in the sandbox. Thresholds are set,
   recovery shares measured, the false rate judged, the gap rule applied.
7. The gates decide whether it goes on. If it does, a different model writes independent planting code and
   the detector's gap must reproduce on it; then the reference signal; then the search, which lists leads.
8. The outcome goes into the register, with every measure. The proposer is asked for lessons; the outcome and gap it states with
   them are checked against the measured ones (the lessons' own text is not).
9. If the project's session judges a candidate worth confirming, it freezes it for the final test, once.

Every path ends in the register, including a refusal at step 3.
