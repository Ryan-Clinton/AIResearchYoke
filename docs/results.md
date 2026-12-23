# What has been run, and what stopped each hypothesis

Counted from each project's register on the morning of 23 December 2026: the last row of each entry. An entry is a
model's hypothesis, a project's hand-written seed, or a re-test of either under changed settings. Nothing has
passed a final test on sealed data. The value so far is in what the engine has refused to call a result,
and in what the projects learned about their own data along the way.

## Sungrazing comets (SungrazerYoke): 73 entries, 63 model hypotheses (live since 5 December 2026)

Goal: faint sungrazing comets in coronagraph pictures that the project's own pipeline misses.

| Outcome | Count |
|---|---|
| No gap over the pipeline (in one season, or at all) | 25 |
| Screened out: under 50% found on the first blocks | 12 |
| Failed (its code, or its planting check) | 11 |
| Gap on its own plantings, but none on the project's reference comets | 9 |
| Gap, but its false rate on held-out controls failed | 5 |
| No more comets found before their report (a project-specific kind) | 5 |
| No difference from controls, or a difference (observation kinds) | 4 |
| Gap, leads (exploratory) | 2 |

What it taught: the comets the pipeline misses are seen in 0 to 8 pictures (median 3), faint and uneven.
Ideas that stack many pictures win on comets the pipeline already finds. The reference signal, added on
18 December after four gaps on self-chosen shapes that would have added no comet, now stops those.
The strongest so far, x0061 (22 December), showed a gap in both seasons on its own plantings and in
autumn on the reference, and was stopped by the winter reference.

## Radio technosignatures (SignalSearchYoke): 44 entries, 40 model hypotheses (live since 11 December 2026)

Goal: narrowband radio signals in Breakthrough Listen's open data that a standard search misses.

| Outcome | Count |
|---|---|
| Gap, leads (exploratory) | 25 |
| No gap | 7 |
| Failed | 5 |
| Gap, but its false rate failed | 3 |
| No difference from controls | 3 |
| Gap not confirmed by the independent version | 1 |

What it taught: a gap over the baseline is easy to get in this data and means little on its own. Every
lead checked so far lies in a known band of human interference (satellite navigation, air-route radar,
Iridium, Globalstar) or was closed as gain drift. The project's work found that its first control
arrangements were wrong (18 December), that thresholds set on one star's blocks do not carry to others
(19 December), and that radar bands put control runs over the threshold far more often than elsewhere
(9 of 24 against 3 of 136 for x0036). Each changed the engine or the project's settings, and the affected
hypotheses were tested again.

## Market strategies (Tradingbots): 19 entries, 13 model hypotheses (built 11 December 2026)

Goal: trading strategies with an edge over random entry, on quarters of market data with coin names,
times and price levels hidden.

| Outcome | Count |
|---|---|
| No market class passes | 11 |
| No class passes: too few trades to tell | 6 |
| Failed | 2 |

What it taught: most proposals trade too rarely to be judged at all, which is why the project now
refuses those before any data are touched (`feasible`). Before freezing a candidate for its sealed final
test, the project worked out the test's power by hand for three candidates on 15 December (15%, 18% and 24 to 34%; an earlier estimate, after the first campaign on 12 December, is a separate event): a
test spent at that power answers a question known in advance. That became `final.power` and
`final.units_needed`.

## Case studies

Each is traceable by its register id in the project's register.

**SungrazerYoke x0061: the strongest so far, and still stopped.** Opus revisited an earlier idea: stack
pictures along the paths of the Kreutz comet family, over 3 to 16 pictures depending on how long a comet
stays visible. In autumn it found 83 to 100% of planted comets at strengths 2.0 to 3.0, where the
production pipeline found 0 to 20%. In winter, a gap at 1.5. On the project's reference comets (modelled
on the real missed ones) it had a gap in autumn, but in winter it never reached half, and the
`must_gap` gate stopped it. The project then checked whether its 16-picture cap was to blame. It wasn't:
the winter shortfall was almost all comets running into the occulter, an inner-field problem the
pipeline also has. Result: a recorded near-miss with a measured reason, not a claim.

**SungrazerYoke x0053: a model's explanation, tested and set aside.** Asked why two earlier ideas had
gaps, Opus proposed that they were picking up short tails behind the comet's head. On its own tailed
plantings it had a gap in both seasons; on the point-like reference, zero. Was the reference wrong? The
project measured the eight real comets the pipeline never alerted on: no tail light (behind minus ahead
-0.056, standard error 0.075). The reference stood, x0053 stayed stopped, and no more model calls were
spent on tails.

**SungrazerYoke x0055: a false-rate failure that exposed a flaw in the controls.** A gap on point comets,
but 6 of 20 held-out control runs over the threshold: failed. Two other hypotheses failed the same way.
The coordinating session asked for a re-judgement from stored scores, which showed the arrangement split itself
was the problem: thresholds set on some control arrangements, judged on others. A block split was tried
on stored scores and failed in a different way (with ten blocks, the halves differ by a standard
deviation). The engine gained a crossed split, and at a stricter calibration rate all three passed the
false rate and none went further. No new model calls were needed for any of it.

**SignalSearchYoke x0036: a gap that holds, in data full of human interference.** Under the block split,
a clean-class gap at strengths 75 and 300 (68 and 88% against 0), held-out false rate 1 in 20,
confirmed by an independent version. Its control runs show what the project is up against: in radar
bands, 9 of 24 control runs went over the threshold, against 3 of 136 elsewhere.

**SignalSearchYoke x0040: two leads closed.** Two frequencies, 2018.371 and 2031.413 MHz, were over the
threshold. Neither had any excess when the telescope pointed at the star (z 0.2 and 0.4), and both
followed a neighbouring band's level: the receiver's gain drifting. Closed, with the measurements kept.

**SungrazerYoke x0063: silent everywhere.** No detections on real data or any control. The engine now
calls that "silent" rather than "weak", since a detector that never fires has most likely not run as
intended. Its code had five silent exits; the project ran a traced copy to find which fired, because a
failing coordinate step would silence other ideas the same way.

**Tradingbots: power before spending a sealed test.** Three candidates were close to being frozen for
the final test. Worked out by hand on 15 December 2026, their chances of passing if their effect were real were 15%, 18%
and 24 to 34%. Spending a one-shot test at that power wastes it, so the engine gained `final.power` and
`final.units_needed`, and the ledger shows the power beside each frozen family.

## Across all three

- 136 entries, 116 of them hypotheses written by Claude models (Opus, Sonnet and Fable), every one kept with its measurements,
  code and request.
- Outcomes are written by the engine. A re-test is a new entry, and the old one is marked superseded,
  never edited. No result is called a discovery.
- Several of the engine's safeguards were added because a project's results looked too good or made no sense: the
  reference signal, the block and crossed control splits, the silent-detector outcome, test blocks that
  stand for the whole class. Each was decided from stored scores, before any new model calls.

Not measured yet: whether the register of past results makes proposals better. Half of every batch is
asked without it so that it can be measured (in the default `MEMORY = "balanced"` mode; the market deployment asks every request with the register), and there are not yet enough comparable results to say.
