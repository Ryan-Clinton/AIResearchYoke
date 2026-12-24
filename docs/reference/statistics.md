# Statistics reference: how the engine judges evidence

This page says exactly how the research engine turns a hypothesis's runs into numbers and verdicts: how a
threshold is set, what counts as found, what a gap is, how a false rate is measured and bounded, how control
runs are split, what the screen does, how the hypotheses tried are counted, and what the independent version
and the reference stage add. Every rule is taken from the code, and each section names the function that holds
it, so a reader can check the claim. The numbers in the examples were produced by running those functions.

Sources: `research/stats.py` (thresholds, Poisson bounds, verdicts, bootstrap) and `research/engine.py`
(`Engine.split`, `Engine.crossed`, `Engine.shares`, `Engine.gap`, `Engine.recovery_stage`, `Engine._recovery`,
`Engine._screened_out`, `Engine.tried`, `Engine.reference_tests`, `once_each`, `_found`). Tests:
`research/tests/test_engine.py`.

## Screening and evidence

Nothing the engine's discovery stages produce is evidence that an effect is real. The table says what each
output is.

| Output | What it is | Why |
|---|---|---|
| A gap (detector finds, baseline does not) | Screening | Shares of planted items at fixed cut-offs, with no interval, chosen among many hypotheses on the same data |
| Held-out false-rate verdict with the `arrangement` split | Screening | The held-out runs are other arrangements of the very blocks that set the threshold, so they are not independent of it |
| Held-out false-rate verdict with the `block` or `crossed` split | A measurement of the false rate, with exact Poisson bounds, on blocks that did not set the threshold | Still made on the test blocks used for discovery, so it supports the threshold, not the hypothesis |
| Independent version's confirmation | A check that the gap does not depend on one author's planting | It replicates the planting, not an observation of anything real |
| Reference stage | A check that the detector finds what the project wants found, not only shapes it planted itself | Same plantings for every hypothesis |
| Leads from the search | Exploratory | A threshold set on these data, by one of many hypotheses |
| A pass of the final test (`final.py`) | Evidence, within its stated assumptions | Sealed data that played no part in choosing the candidate, a budget declared in advance, one test per family; see `docs/guides/final-test.md` |

No outcome the engine writes says "validated" or "confirmed" of the data itself.

## Terms

- **Block**: one unit of a project's data (a file or folder), loaded by the project's adapter.
- **Arrangement**: a way of presenting a block to the code. The true arrangement is the data as they are. A
  control arrangement is one in which whatever is sought should not be present (times shuffled, frames
  rotated, ON and OFF swapped). The adapter's `controls(state)` lists them; there must be at least two
  (`Worker.__init__` refuses fewer).
- **Run**: the detector, or the project's baseline, on one arrangement of one block. A **control run** is a run
  on a control arrangement.
- **A run's score**: the highest score the code reported on that run, or "nothing" (`None`) when it reported
  no detection. `stats._value` treats nothing as minus infinity, so it is never over any threshold.
- **Calibration runs**: the control runs that set a threshold. **Held-out runs**: the control runs that test it.
- **Strength**: how strongly the hypothesis's `signal.py` plants its effect. The engine tries each value in
  `STRENGTHS` (default 0.3, 1.2, 4.8, 19, 75, 300; the scale is the planting code's own).
- **Item**: one thing a planting says it planted (1 to 50 a trial, `worker.MAX_TRUTH`), checked by the
  adapter's `truth()` and, if it has one, `verify()`.

## Settings that govern the statistics

All are set in the project's domain module; defaults are in `engine.DEFAULTS`.

| Setting | Default | Role |
|---|---|---|
| `RATE` | 0.1 | The target false rate: the share of control runs with anything over the threshold that a hypothesis is allowed. The held-out verdict is judged against it |
| `CAL_RATE` | None (means `RATE`) | The share of calibration runs the threshold lets over. Must be above 0 and at most `RATE` (`Domain.__init__`) |
| `GAP_DETECTOR` | 0.5 | Least share of planted items the detector must find at a gap strength |
| `GAP_BASELINE` | 0.2 | Most share the baseline may find at a gap strength |
| `STRENGTHS` | (0.3, 1.2, 4.8, 19.0, 75.0, 300.0) | Strengths at which each block gets one trial |
| `TEST_BLOCKS` | 10 | Blocks of each class used for the test (the first N of `blocks(cls)`) |
| `CONTROL_SPLIT` | `"arrangement"` | How control runs are divided between calibration and held out |
| `FALSE_RATE_GATE` | `"stop_failed"` | What the held-out verdict blocks: `"record"` (nothing), `"stop_failed"` (a failed verdict), `"must_show"` (anything not shown) |
| `REQUIRED` | the first class | Classes in which a gap must show before anything goes further |
| `REPLICATE` | `REQUIRED` | Classes in which the independent version must confirm the gap |
| `SCREEN` | None (off) | A cheap first pass; see "The screen" |
| `REFERENCE`, `REFERENCE_GATE` | None, `"record"` | The project's own planting, and whether missing it stops the hypothesis |
| `accept(cls, stage)` | none | The project's own acceptance test of a class's stage; it is given `stage["tried"]` |

## 1. Setting a threshold (`stats.threshold`)

Each control run contributes one number: its highest score. Given the calibration runs' scores and a rate r,
the threshold is chosen so that at most r of those runs are strictly over it:

    allowed = floor(r x n + 1e-9)          (n: number of calibration runs)
    sort the scores from highest to lowest (nothing counts as minus infinity)
    threshold = the score at position `allowed` (counting from 0), or minus infinity if allowed >= n

A run is over the threshold when its score is strictly greater (`stats.over`). The rate used is `CAL_RATE` when
set, else `RATE` (`recovery_stage`: `cal_rate = self.d.CAL_RATE or self.d.RATE`).

Consequences:

- **At most `allowed` calibration runs are over it, possibly fewer.** Ties at the threshold are not over it. With
  scores 5, 5, 5, 1 and r = 0.5, `allowed` is 2, the threshold is 5, and no run is over it. Ties make the
  threshold stricter, never looser.
- **The small constant guards against floating point.** 0.29 x 100 is 28.999999999999996 in binary floating
  point; `floor` alone gives 28, the code gives 29.
- **Too few calibration runs give the highest score.** With 5 runs at r = 0.1, `allowed` is 0, so the threshold
  is the highest calibration score and no calibration run is over it. A detector then needs to beat the worst
  control run it was calibrated on.
- **Minus infinity** results when every calibration run reported nothing and `allowed` is 0 or more: every
  detection is then over the threshold. `_finite` records it as `None` in the ledger.

Worked example (20 calibration runs, one of which reported nothing):

    scores: None, 0.4, 1.1, 2.0, 2.3, 2.7, 3.1, 3.3, 3.8, 4.0, 4.2, 4.9, 5.0, 5.5, 6.1, 6.6, 7.0, 8.2, 9.5, 12.0

| Rate | `allowed` | Threshold | Calibration runs over it |
|---|---|---|---|
| 0.1 | 2 | 8.2 | 2 (9.5 and 12.0) |
| 0.05 | 1 | 9.5 | 1 (12.0) |

The threshold is set per class, from that class's calibration runs only, and reused by every later stage of the
same hypothesis in that class (independent version, reference, search).

## 2. The baseline's cut

The baseline is the project's own method, run by trusted code in the worker. It is cut by the same rule:
`stats.threshold` on the baseline's calibration runs at the same rate (`recovery_stage`: `c =
stats.threshold(bcal, cal_rate)`), split the same way as the detector's. Detector and baseline are therefore
compared at the same nominal false rate on the same control arrangements. The baseline's own held-out false
rate is measured and recorded (`baseline_false_rate`) but does not gate anything.

The baseline's runs on a block do not depend on the hypothesis, so they are computed once a block and reused
(`OUT/baseline/`, keyed by the block's contents and the project's code, limits and interpreter). What is kept is
candidates and scores, never a cut: each hypothesis's test sets its own.

## 3. Recovery shares (`Engine.shares`, `_found`)

At each strength, on each test block, one trial plants the hypothesis's signal (with a seed made from the
hypothesis id, the block and the strength's index, `Engine._seed_of`), then runs the detector and the baseline on
the planted data. For each planted item the worker records the best detector score on it, the best baseline score
on it, and the same two on the plain (unplanted) data, using the adapter's `hit(item, detection)` to decide
whether a detection lies on the item.

An item counts as found (`_found`) when

    best score on the planted data > threshold   AND   NOT (best score on the plain data > threshold)

so a place the code already flagged before anything was planted does not count. The baseline uses its cut
in place of the threshold. The share at a strength is

    detector share = items found by the detector / items planted, pooled over every test block
    baseline share = items found by the baseline / items planted

rounded to 4 decimals, with the item count kept beside it. A trial's items are not independent of each other,
and the shares carry no interval.

## 4. The gap (`Engine.gap`)

A strength s is a gap strength when all three hold:

1. detector share at s >= `GAP_DETECTOR` (0.5);
2. baseline share at s <= `GAP_BASELINE` (0.2);
3. the detector's share pooled over s and every stronger strength tested,
   sum(share x items) / sum(items), is >= `GAP_DETECTOR`.

A class "shows a gap" when at least one strength qualifies. The third condition exists because one strength's
handful of trials can cross 0.5 by luck: a real detector finds no less as a planting grows stronger, so pooling
upwards costs it nothing, while a detector that finds about the same share at every strength fails it.

Worked examples (10 items a strength):

| Strength | Baseline | Detector | Gap? |
|---|---|---|---|
| 0.3 | 0.0 | 0.0 | no (detector under 0.5) |
| 1.2 | 0.0 | 0.1 | no |
| 4.8 | 0.0 | 0.3 | no |
| 19 | 0.0 | 0.7 | yes (pooled 19 to 300: 0.87) |
| 75 | 0.1 | 0.9 | yes |
| 300 | 0.4 | 1.0 | no (baseline over 0.2) |

`Engine.gap` returns [19.0, 75.0]. A detector with shares 0.2, 0.3, 0.5, 0.3, 0.4, 0.4 and a silent baseline
returns no gap: at 4.8 the detector reaches 0.5, but pooled over 4.8 to 300 it is 16 of 40, 0.4. (In practice
this rule came from a hypothesis with shares 0.6, 0.1 and 0.4 at the three strongest strengths, 11 of 30 pooled;
`test_a_gap_holds_at_the_stronger_plantings_too` keeps that case.)

`GAP_DETECTOR` and `GAP_BASELINE` are fixed cut-offs, not significance tests. A gap is a screening result.

## 5. False rate on held-out controls (`stats.false_rate`, `stats.verdict`)

The threshold is never tested on the runs that set it. The held-out runs (section 7 says which) are scored
against it and three things are recorded:

- `runs_over`: how many held-out runs had any score over the threshold, out of how many, with the rate a run
  and its one-sided 95% bounds. This is what the threshold controls and what the verdict is on.
- `false_candidates`: the total number of detections over the threshold across the held-out runs (a run can
  have many), with its bounds. This is what a search would have to look through.
- `calibration_over`: calibration runs over the threshold, for reference only.

### The Poisson bounds (`stats.poisson_upper`, `stats.poisson_lower`)

For k events seen, the one-sided 95% bounds on a Poisson mean are exact (found by bisection on the Poisson
distribution function, summed in logarithms so that large means do not underflow):

    upper(k): the mean m at which P(X <= k | m) = 0.05
    lower(k): the mean m at which P(X >= k | m) = 0.05      (0 when k = 0)

and the rate a run is the bound divided by n, the number of held-out runs (`stats.rate`). Values:

| k | lower(k) | upper(k) |
|---|---|---|
| 0 | 0 | 2.9957 |
| 1 | 0.0513 | 4.7439 |
| 2 | 0.3554 | 6.2958 |
| 3 | 0.8177 | 7.7537 |
| 5 | 1.9701 | 10.513 |
| 10 | 5.4254 | 16.9622 |

A count of runs over is binomial, not Poisson. At the small rates used here the Poisson bounds are close to the
exact binomial (Clopper-Pearson) bounds and slightly conservative on both sides: for 0 of 30 the Poisson upper
bound is 0.0999 against the binomial 0.0950; for 2 of 63, 0.0999 against 0.0966. "Shown" is therefore a little
harder to reach than a binomial bound would make it. For the count of false candidates, which can exceed one a
run, the Poisson model is the natural one, under the assumption that runs are independent.

### The three verdicts

With n held-out runs, k of them over, and target `RATE`:

| Verdict | Condition | Meaning |
|---|---|---|
| `shown` | upper(k) / n <= `RATE` | The false rate is under the target at 95% confidence |
| `failed` | lower(k) / n > `RATE` | The false rate is over the target at 95% confidence |
| `insufficient` | neither, or n = 0 | Not enough held-out runs to say either |

Worked values at `RATE` = 0.1 (from `stats.rate` and `stats.verdict`):

| k over | n runs | Rate | Lower 95% | Upper 95% | Verdict |
|---|---|---|---|---|---|
| 0 | 10 | 0 | 0 | 0.2996 | insufficient |
| 0 | 29 | 0 | 0 | 0.1033 | insufficient |
| 0 | 30 | 0 | 0 | 0.0999 | shown |
| 1 | 30 | 0.0333 | 0.0017 | 0.1581 | insufficient |
| 1 | 48 | 0.0208 | 0.0011 | 0.0988 | shown |
| 2 | 63 | 0.0317 | 0.0056 | 0.0999 | shown |
| 5 | 20 | 0.25 | 0.0985 | 0.5256 | insufficient |
| 6 | 20 | 0.3 | 0.1306 | 0.5921 | failed |

A complete record from `stats.false_rate` (10 held-out runs, the threshold 8.2 from section 1, one run over with
three detections over):

    {"runs_over": {"count": 1, "runs": 10, "per_run": 0.1, "lower95": 0.0051, "upper95": 0.4744},
     "verdict": "insufficient", "target": 0.1, "runs_needed_to_show": 30, "calibration_runs": 20,
     "calibration_over": 2,
     "false_candidates": {"count": 3, "runs": 10, "per_run": 0.3, "lower95": 0.0818, "upper95": 0.7754}}

The engine adds `unit` (which split was used) and `calibrated_at` (the rate the threshold was set at).

### Why `CAL_RATE` should be stricter than `RATE`

If the threshold lets `RATE` of the calibration runs over, the held-out runs come out over it at about `RATE`
too, and the upper bound on a rate equal to the target is above the target at any sample size. The verdict can
then never be "shown":

| n held out | k over (10%) | Upper 95% | Verdict |
|---|---|---|---|
| 30 | 3 | 0.2585 | insufficient |
| 100 | 10 | 0.1696 | insufficient |
| 300 | 30 | 0.1356 | insufficient |
| 1000 | 100 | 0.1181 | insufficient |

With `CAL_RATE` below `RATE` the held-out rate sits below the target and can be shown. A stricter threshold
also lowers what the detector finds, so gaps can shrink; the verdict is still against `RATE`.

## 6. How many runs are needed (`stats.runs_needed`)

The fewest held-out runs that can show a rate r with none over is

    runs_needed(r) = ceil(-ln(1 - 0.95) / r) = ceil(2.9957 / r)

| r | Runs needed with none over |
|---|---|
| 0.2 | 15 |
| 0.1 | 30 |
| 0.05 | 60 |
| 0.01 | 300 |

Fewer runs can set a threshold but cannot show the rate. With some runs over, more are needed. If the true
held-out rate is p and the count comes out at its expected value k = round(p x n), the first n that shows 0.1 is:

| True held-out rate p | Fewest n that shows 0.1 | k at that n |
|---|---|---|
| 0 | 30 | 0 |
| 0.02 | 48 | 1 |
| 0.05 | 106 | 5 |
| 0.08 | 656 | 52 |

Chance can make the count smaller or larger than expected, so these are typical figures, not guarantees. The
ledger records `runs_needed_to_show` with every false rate.

## 7. The control splits (`Engine.split`, `Engine.crossed`, `CONTROL_SPLIT`)

The split decides which control runs set the threshold and which test it. Blocks and arrangements are numbered
from 0 in the order the domain and adapter give them; "even" means index 0, 2, 4 and so on.

| Split | Calibration runs | Held-out runs | Held-out runs for B blocks of m arrangements |
|---|---|---|---|
| `arrangement` (default) | The even-indexed control runs of every block | The odd-indexed control runs of every block | B x floor(m / 2) |
| `block` | Every control run of the even-indexed blocks | The first control run (arrangement 0) of each odd-indexed block | floor(B / 2) |
| `crossed` | Every control run of the even-indexed blocks set the reported threshold; every control run of the odd-indexed blocks set a second one | One run of every block, its arrangement turning: block j holds out arrangement (j // 2) mod m. Odd blocks are judged at the even half's threshold, even blocks at the odd half's | B |

Worked example: 4 blocks, 4 control arrangements each, with block j's run i scoring 10j + i (so the scores
differ by block, as real data often do):

    arrangement: calibration [0, 2, 10, 12, 20, 22, 30, 32]        held out [1, 3, 11, 13, 21, 23, 31, 33]
    block:       calibration [0, 1, 2, 3, 20, 21, 22, 23]          held out [10, 30]
    crossed:     even half's threshold set on [0..3, 20..23]        held out [0, 10, 21, 31]
                 (blocks 0 and 2 judged at the odd half's threshold, blocks 1 and 3 at the even half's)

At a rate of 0.1 with 8 calibration runs, `allowed` is 0, so the even half's threshold is 23 and the odd half's
is 33. Under the `block` and `crossed` splits the odd blocks' held-out runs (10 and 31 under `crossed`) are judged
against 23, and 31 is over it: a threshold that does not carry across blocks shows. Under `arrangement` every
held-out run comes from a block whose other runs set the threshold, so that failure is hidden.

What each split holds out, and why each exists:

- **`arrangement`** holds out arrangements, not blocks. It is cheap (every block serves both roles) and right
  for screening. Runs of one block share its data, so they are not independent, and a threshold that does not
  carry to the class's other blocks passes unseen. Its ledger `unit` says "screening". (In practice: thresholds
  set on ten blocks of one source let 39 to 45 of 120 runs of other blocks over, against a target of 0.1.)
- **`block`** holds out whole blocks: the held-out runs come from blocks that played no part in the threshold.
  A gap claimed for a class as a whole needs this or `crossed`. It always holds out arrangement 0 of the odd
  blocks, so an arrangement unlike the real data (for example a rotation that reverses a drift) is tested only
  if it is arrangement 0, and it uses half the blocks for one run each. Showing 0.1 with none over takes 30
  held-out blocks, so about 60 test blocks a class.
- **`crossed`** holds out every block once, at the threshold the other half set, and turns the arrangement held
  out from block to block, so every arrangement appears among the held-out runs. It catches both thresholds
  that do not carry across blocks and a detector that answers to one control arrangement. Showing 0.1 with none
  over takes 30 test blocks a class. Notes on the code: the threshold reported, used for the gap and for the
  search, is the even half's; `calibration_runs` and `calibration_over` refer to the even half; when a
  threshold is given (independent and reference stages) every block's turned run is judged at it.

The false-candidate count under each split uses the same held-out runs and thresholds, from each run's full list
of scores (`control_scores`, at most 1000 kept a run).

Two diagnostics are recorded beside the split's result in every recovery stage:

- `over_by_arrangement`: for each arrangement index, how many blocks' control runs of that arrangement are over
  the threshold. One arrangement much worse than the others suggests it is unlike the real data.
- `true_arrangement_over`: detections over the threshold in the true arrangement of the test blocks.

## 8. Copied control runs (`once_each`)

A detector blind to the difference between two arrangements (for example one that squares a difference that an
arrangement only reverses in sign) gives the same run twice; counted twice, a copy tests the threshold it set.
`once_each` counts, for the detector and the baseline apart, control runs whose (non-empty) score list repeats an
earlier run of the same block. The count is recorded as `copied_control_runs` in each stage and the ledger. The
statistics still use every run: removing copies would move thresholds in every project whose controls repeat, so
for now only the count is used. A reader should treat a large count as a sign that the false rate is less
independent than it looks.

## 9. A silent detector

When a detector reports nothing on any run, planted or control, and finds nothing at any strength, the stage is
marked `silent`. Under a screen the outcome then says the detector "reported nothing on any run... check that it
ran as meant", since that is usually code that did not run as intended rather than a weak idea.

## 10. The screen (`SCREEN`, `Engine._screened_out`)

A screen is an optional cheap first pass:

    SCREEN = {"strengths": (...), "blocks": N, "audit_every": K}

- `strengths` must be some of `STRENGTHS`; `blocks` a whole number from 1 (2 with the `block` or `crossed`
  split) to `TEST_BLOCKS`; `audit_every` a whole number, 0 for never (`Domain._screen` checks all three).
- The screen runs the full recovery stage on the first N blocks of the main class (the first in `CLASSES`) at
  those strengths only, with its own threshold set on those blocks by the usual split. It is recorded in the
  ledger as `screen:CLASS`. It is not a gate: the project's `accept` is not asked, and `tried` is not computed
  for it.
- A hypothesis is **screened out** when the detector's share is under `GAP_DETECTOR` at every screen strength.
  The baseline is not considered. It is kept in the register with outcome "screened out (not fully tested)" and
  its measures.
- **The audit.** One in K of the screened-out is tested in full anyway, chosen by its id: the hypothesis is
  audited when int(first 16 hex digits of SHA-256(id), 16) mod K = 0. The choice is fixed by the id, so it
  cannot be steered by results. Over the audited ones, the share that go on to show a gap estimates the
  screen's miss rate. Its measures then say "audited: tested in full anyway". For example, with K = 4, the ids
  `x0001_new`, `x0004_new`, `x0007_new`, `x0009_new` and `x0011_new` are among those audited.
- **Trials are shared.** Seeds depend on the hypothesis, block and the strength's index in `STRENGTHS`, so a
  hypothesis that passes the screen reuses the screen's trials in its full test and runs only the missing
  strengths and blocks. The full test's shares are identical to those of a test without a screen
  (`test_a_screen_stops_a_weak_idea_and_its_trials_count_in_the_full_test`).

The screen is a draw from the same pool as every full test, so screened-out hypotheses count in `tried`.

## 11. Counting what was tried (`Engine.tried`)

The more hypotheses are tried on the same data, the likelier one passes by chance. The engine counts them, so a
project does not have to remember. `tried(record, hid)` returns

    {"kind": n, "class": {cls: n, ...}}

this hypothesis included. It is computed from the register (one row a hypothesis id, its last test).

Counted:

- every row of the same record kind (recovery, or a project's own kind) that reached the data;
- a screened-out hypothesis (a screen is a draw from the same pool);
- one that failed after running on any block, since what it showed first may have shaped what came next.

Not counted:

- a row that failed at stage `start`, `answer`, `guard` or `feasible`: refused before any of its code ran on
  data (an unreadable answer, a guard refusal, the project's `feasible()` refusing it);
- a second row for the same id: a hypothesis tested again counts once, and its independent version is a stage
  of its own row (the id before any `:` is used);
- hypotheses of another record kind;
- questions a person or session answers with its own scripts outside the engine. Those are not seen at all.

Per class, a row counts when it looked at that class's data: it has a stage named by the class, or it was
screened (the screen runs on the main class), or it failed in that class. The current hypothesis always adds one
to every class.

Where it appears: in each class stage that sets its own threshold (`stage["tried"]`, passed to `accept(cls,
stage)` and written to the ledger), and in the context given to a project kind's `evaluate`. It is not
computed for screens, independent or reference stages, observations or reasoning.

The engine does not itself raise the bar with `tried`. The correction is the project's, in `accept`. A project
might, for example, require the held-out upper bound to be under `RATE / tried["kind"]`; that is an example of a
project rule, not engine behaviour. The per-kind count is also the right family size for any later confirmation,
since every hypothesis tried was a candidate for it.

## 12. The gates and the order of stages (`Engine._recovery`)

For each class in `CLASSES` order, the full recovery stage runs and a class passes when it shows a gap, its
held-out verdict passes `FALSE_RATE_GATE`, and the project's `accept` returns nothing. The first required class
that does not pass stops the loop. Outcomes, in the order they are checked:

1. a required class with no gap: "no gap" (or "no gap in ...");
2. a required class refused by `accept`: "gap, but the project does not accept it in ...";
3. a required class whose verdict the gate blocks: "gap, but its false rate failed in ..." (`stop_failed`) or
   "... is not yet shown in ..." (`must_show`);
4. then the reference stage (if `REFERENCE` is set), the independent version, cross-tests, and the search.

With `FALSE_RATE_GATE = "stop_failed"` (the default) an `insufficient` verdict passes the gate. A gap reported
under it has no demonstrated false rate.

## 13. The independent version (a statistical safeguard)

The planting and the detector are usually written by the same author, who may plant exactly what the detector
looks for. After a gap passes the gates, another model writes its own `signal.py` from the idea's words alone
(`signal_independent.py`). In each class of `REPLICATE`:

- the detector is run on the independent planting with the class's threshold and the baseline's cut given (not
  set again), on the same test blocks, with seeds from the id plus `:independent`;
- the counted gap is the strengths that are gap strengths in both the original and the independent stage
  (`counted_gap`), each by the full rule of section 4;
- if any `REPLICATE` class's counted gap is empty, the outcome is "gap not confirmed by the independent version
  in ...", and there is no search.

The independent stage's own false rate is recorded but does not gate. With `REPLICATE` empty nothing is
replicated and the outcome and every lead say "unreplicated". Replication here is of the planting by another
author, not an independent observation of anything real.

## 14. The reference stage (a statistical safeguard)

A detector can show a gap on shapes its author planted while finding nothing the project is after. With
`REFERENCE` set (a `signal.py` the project wrote), every detector with a gap is run on that planting in each
required class:

- at its own threshold and cut from the class stage;
- with seeds made from the id `reference`, so every hypothesis meets exactly the same plantings, which makes
  detectors comparable;
- reusing the detector's plain and control runs from its class stage (they do not depend on the planting).

The result is kept as the `reference` stage. With `REFERENCE_GATE = "must_gap"` a hypothesis with no gap on the
reference in any required class stops there ("gap, but no gap on the project's reference signal in ...") before
its independent version is asked for; with `"record"` (the default) the result is kept beside the gap.

## 15. The search and its leads

When the gap is counted in every `REPLICATE` class, the detector runs on every block of each class that passed
the gate and showed a gap (`SEARCH = "where_gap"`) or of each class that passed the gate (`SEARCH = "all"`), in
the true arrangement, at that class's threshold. Each detection over the threshold is a lead, marked
exploratory, with its class and whether the gap was replicated there. A lead has been through no held-out test of
its own.

## 16. Observations (`stats.interval`)

An observation record's `measure(view)` returns one number. For each block, the engine takes the true
arrangement's value minus the mean over its control arrangements; across blocks it reports the mean and a
bootstrap 95% interval (2000 resamples of the blocks, seed 0, the 2.5th and 97.5th percentiles of the resampled
means). In each class the measure differs when the interval excludes 0, and has nothing to measure when more
than half the blocks give the same value in every arrangement. The outcome is "real differs from controls" when
it differs in every required class, "differs in X only" when it differs in some, "nothing to measure" when no
required class has anything to measure, and otherwise "no difference from controls". For example, differences 0.2, 0.5, -0.1,
0.4, 0.3, 0.6, 0.1, 0.2 give a mean of 0.275 and an interval of [0.1375, 0.4125]. A percentile bootstrap over
ten blocks is rough; this is screening too.

## 17. Assumptions and limits

- Held-out runs are treated as independent in the Poisson bounds. Under `arrangement` they are not; under
  `block` and `crossed` runs from different blocks are closer to it, but blocks themselves may share sources,
  dates or sites. The domain's block order matters: the first `TEST_BLOCKS` of a class should stand for the
  whole class (interleave sources rather than sorting by name).
- The threshold is estimated from a finite number of calibration runs, so its realised false rate varies; the
  held-out verdict measures that realised rate, it does not assume it.
- Shares carry no interval, gaps are fixed cut-offs, and several strengths and classes are examined: a gap is a
  screen, not a test.
- Copied control runs are counted, not removed.
- Nothing in the discovery stages accounts for how many hypotheses were tried unless the project's `accept` does.

## 18. Checking these claims

Run single tests with `-k` from `research/` (numpy and pytest needed):

| Claim | Test in `research/tests/test_engine.py` |
|---|---|
| Poisson bounds, large counts, `runs_needed(0.1) = 30` | `test_poisson_bounds_and_runs_needed`, `test_poisson_bounds_hold_for_large_counts` |
| Threshold lets the rate over and no more | `test_threshold_allows_the_rate_and_no_more` |
| Three verdicts, false candidates counted | `test_false_rate_verdicts` |
| Bootstrap interval | `test_interval` |
| Pooled gap rule | `test_a_gap_holds_at_the_stronger_plantings_too` |
| Stricter `CAL_RATE` lets a rate be shown | `test_calibrating_stricter_than_the_target_lets_a_false_rate_be_shown` |
| `block` and `crossed` splits | `test_controls_from_separate_blocks`, `test_crossed_split_holds_out_every_block_and_every_arrangement` |
| Gates | `test_false_rate_gate`, `test_false_rate_gate_stops_before_the_next_required_class`, `test_required_noisy_gate`, `test_the_project_can_refuse_a_gap` |
| Copied runs | `test_copied_control_runs_are_counted_and_recorded` |
| Screen, audit, silent | `test_a_screen_stops_a_weak_idea_and_its_trials_count_in_the_full_test`, `test_a_screen_can_be_audited_and_is_checked`, `test_a_detector_that_reports_nothing_anywhere_is_called_silent` |
| `tried` | `test_the_project_is_told_how_many_were_tried` |
| Independent version and replication | `test_example_mover_found_and_confirmed`, `test_replication_in_every_class_named`, `test_replication_settings_are_checked_and_unreplicated_is_said` |
| Reference stage | `test_the_projects_reference_signal_is_tested_on_every_detector` |

```bash
cd research
python -m pytest tests/test_engine.py -k "poisson or threshold or verdicts or gap_holds or crossed"
```

The figures on this page can be reproduced in a few lines, for example:

```python
import stats
print(stats.threshold([None, 0.4, 1.1, 2.0, 2.3, 2.7, 3.1, 3.3, 3.8, 4.0, 4.2, 4.9, 5.0, 5.5, 6.1,
                       6.6, 7.0, 8.2, 9.5, 12.0], 0.1))          # 8.2
print(stats.rate(1, 48), stats.verdict(1, 48, 0.1))             # upper95 0.0988, shown
print(stats.runs_needed(0.05))                                  # 60
```
