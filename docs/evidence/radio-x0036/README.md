# Radio x0036: a gap that holds, and a false rate not yet shown

**Project:** narrowband technosignatures in Breakthrough Listen open data (Green Bank, ON/OFF cadences).
Baseline: the project's standard narrowband search. Class `clean` required; `crowded` (bands with known
interference) reported. This is the re-test of 21 December 2026 under the stricter block split (thresholds
set on some blocks, judged on others), after the first controls were found to be unrepresentative.

**The idea** (Claude Sonnet, request kind `explain`, memory `full`): a wideband ON-only emission whose
position slides steadily across frequency, so no channel is lit in more than a fraction of the ON spectra; a
detector that sums power in a sliding box.

**Measurements** (`clean`, 40 plantings a strength):

| Strength | Detector | Baseline | Independent plantings: detector |
|---|---|---|---|
| 19 | 38% | 0% | 43% |
| 75 | 68% | 0% | 70% |
| 300 | 88% | 0% | 88% |

Gap at 75 and 300, reproduced on planting code another model wrote from the idea's words alone
(`signal_independent.py`, `independent_answer.md`). Held-out false rate: 1 of 20 control runs over the
threshold (95% bounds 0.003 to 0.24), verdict `insufficient` against a target of 0.1: 30 runs with none
over are needed to show it.

**What it shows.** A reproducible gap is not a calibrated detector. The verdict says exactly what the data
can and cannot support; the outcome stays exploratory. In this data most such gaps end in interference
(see [x0040](../radio-x0040/)).
