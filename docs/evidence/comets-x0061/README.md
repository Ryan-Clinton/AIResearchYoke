# Comets x0061: the strongest so far, and still stopped

**Project:** as [x0053](../comets-x0053/). **Proposer:** Claude Opus, revisiting an earlier idea (request
kind `revisit`, memory `parents`, viewpoint "an observer who has hunted comets in coronagraph pictures by
eye").

**The idea.** Stack pictures along the curved, accelerating paths of the Kreutz comet family over any run of
3 to 16 pictures, so a comet visible for longer than the pipeline's 4- or 8-picture windows adds up.

**On its own plantings** (30 a strength):

| Strength | Autumn: detector / baseline | Winter: detector / baseline |
|---|---|---|
| 1.5 | 40% / 0% | 63% / 10% |
| 2.0 | 83% / 0% | 90% / 60% |
| 2.5 | 100% / 10% | 97% / 73% |
| 3.0 | 100% / 20% | 97% / 87% |

Gaps (detector at least 50%, baseline at most 20%) at 2.0 to 3.0 in autumn and at 1.5 in winter. Held-out
false rate: 1 of 10 control runs over the threshold in each class, verdict `insufficient` (10 runs cannot
show a rate of 0.1).

**On the reference signal** (20 a strength): autumn 50% against 0% at 2.5 and 65% against 10% at 4.0, a gap;
winter never above 32%, no gap. The `must_gap` gate requires both: outcome `gap, but no gap on the project's
reference signal in ccor1-winter`.

**After.** The project checked whether the 16-picture cap caused the winter shortfall. It did not: nearly
all the missed reference comets ran into the occulter, an inner-field problem the pipeline shares. A
near-miss with a measured reason, recorded, not claimed.
