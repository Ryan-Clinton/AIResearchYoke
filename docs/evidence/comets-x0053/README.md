# Comets x0053: a detector that only finds its own shapes

**Project:** sungrazing comets in GOES-19 CCOR-1 coronagraph images. Baseline: the project's production
detection pipeline. Classes `ccor1-autumn` and `ccor1-winter`, both required.

**The question.** Two earlier ideas (x0016, x0017) had shown gaps. Asked to explain why (request kind
`explain`, memory `parents`), Claude Opus proposed that both were picking up a short tail of light behind
the comet's head, and wrote a detector that sums light along the track behind it (`signal.py`, `detector.py`).

**On its own plantings** (tailed comets, 150 a strength), a gap in both seasons:

| Strength | Autumn: detector / baseline | Winter: detector / baseline |
|---|---|---|
| 2.0 | 16% / 0% | 57% / 9% |
| 2.5 | 65% / 0% | 92% / 7% |
| 3.0 | 79% / 0% | 92% / 8% |

**On the project's reference signal** (point-like comets modelled on the real ones the pipeline misses, 20
a strength): 0% at every strength in both seasons, where the baseline found up to 20% (autumn) and 37%
(winter) at strength 4. Outcome: `gap, but no gap on the project's reference signal in ccor1-autumn,
ccor1-winter`.

**Was the reference wrong?** If real missed comets had tails, the reference would be unfair to x0053. The
project measured the 8 real comets the pipeline never alerted on (`real-comet-tails.json`, rows with
`"never": true`): light behind the head minus light ahead, mean -0.0562, standard error 0.0745. No tail.
The reference stood and no more model calls were spent on tails.

**What it shows.** A detector can be excellent on the signal its author imagined and useless on the real
thing. The reference gate is code the model cannot change; the measurement that settled the dispute is
kept beside it.
