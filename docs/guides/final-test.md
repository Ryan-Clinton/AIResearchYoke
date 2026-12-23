# The final test: a sealed, one-shot confirmation

The engine's discovery stages are a screen. A gap, a shown false rate or a replicated planting says a candidate
is worth testing; it is not evidence that the effect is real, because the bar was crossed by one of many
hypotheses on the data they were chosen on. A candidate's one confirmation is the final test in
`research/final.py`: one test, on sealed data that played no part in choosing it, under a budget declared before
the first candidate reaches it.

This guide explains each rule, how to use the module, and what it does not do. A complete worked example, with
its real output, is near the end. Tests: `research/tests/test_final.py`.

## The idea in one paragraph

Declare in advance the most candidate families you will ever test (the budget, `families`) and the overall
error rate (`alpha`). Each family is tested once at `alpha / families` (a Bonferroni split, so the chance of any
false pass across the whole budget is at most `alpha`). Before a family's test, its candidate is frozen by the
SHA-256 of its files. The project computes one number a unit (a month's excess over its own comparison, say)
from sealed data and hands the numbers in; the module runs a one-sided t test that their mean is above zero, and
the family passes only if that test and every condition the project sets pass. `final.py` never reads data.

## The rules

| Rule | How it is kept | Refused with |
|---|---|---|
| The budget is declared once | `FinalTest(ledger, families, alpha)` writes it when the ledger is made; opening the ledger with another budget is refused | "the ledger's budget is ... it cannot be changed" |
| Freezing spends one of the budget | `freeze` records the files' SHA-256; a family counts against the budget whether or not it is ever tested, so many cannot be frozen and the best chosen | "the budget of N families is spent" |
| A frozen candidate cannot change | `freeze`, `begin` and `test` compare the files' SHA-256 with the frozen ones | "was frozen ... with other files: a changed candidate is a new family", "files have changed since it was frozen" |
| Once | A family with a result cannot be tested again, pass or fail | "a family is tested once" |
| The test is spent before data are read | `begin` records the start; a second `begin` is refused | "test began ... and left no result: the test is spent" |
| Every condition must hold | `test(..., conditions={name: bool})`; each must be `True` or `False` | "each condition is True or False" |
| Units are named once, finite, and described | labels unique, values finite, `what` not empty | "a unit is given twice", "not a finite number", "say what the units are" |
| Exposed units are left out | units recorded by `exposed` before the test began are dropped from it | |
| Prospective units are never tested | `monitor` records them beside the family | "already has prospective unit ..." |

## Step by step

### 1. Work out the power before freezing (`power`, `units_needed`)

Freezing spends one of the budget, so first check that the test has a fair chance of an answer. From open data
(never the sealed data), estimate the effect a unit and its spread, and express the effect in standard
deviations of one unit (`effect_over_sd`). Then:

    power(effect_over_sd, units, families=1, alpha=0.05)
        the chance the one-sided t test on `units` units passes at alpha / families when the true mean is
        effect_over_sd standard deviations above zero
    units_needed(effect_over_sd, families=1, alpha=0.05, target=0.8, most=100_000)
        the fewest units for power to reach `target` (None if not within `most`, or if the effect is not above 0)

`power` approximates the noncentral t distribution by a central t shifted by effect_over_sd x sqrt(units):

    power = P(T_(units-1) > t_crit - effect_over_sd x sqrt(units)),   t_crit = the one-sided critical value at alpha / families

`test_power_matches_a_simulation_and_scipy` checks it against 4000 simulated tests (within 0.04) and the critical
values against scipy.

With a budget of 3 families at 0.05:

| Effect (SD a unit) | Power with 12 units | Units for 80% power |
|---|---|---|
| 0.3 | 0.10 | 101 |
| 0.6 | 0.37 | 27 |
| 0.9 | 0.75 | 14 |

A family frozen at 10% power spends one of the budget's tests on an answer that is almost certainly "failed".
(In practice, a project worked out 15%, 18% and 24 to 34% for three candidates by hand; this function exists so
that the figure is seen before freezing, not after.) Pass `planned=(units, effect_over_sd)` to `freeze` and the
ledger keeps the power and the units for 80% beside the family.

### 2. Declare the budget (`FinalTest`)

```python
ft = final.FinalTest("results/final.json", families=3, alpha=0.05)
```

`families` is a whole number of 1 or more; `alpha` is between 0 and 1. The ledger records `families`, `alpha`,
`per_family` (alpha / families), the time and the code's commit. Choose `families` before the first candidate
reaches the test, as the most families you will ever test on this sealed data. The engine's count of hypotheses
tried (`tried`, see `docs/reference/statistics.md`, section 11) says how many candidates discovery drew from; the
budget bounds how many of them may ever be confirmed.

### 3. Freeze a family (`freeze`)

```python
fam = ft.freeze("drift-detector", {"detector.py": Path("candidate/detector.py")}, note="...", planned=(12, 0.9))
```

`files` maps a name to its content: a `Path` is read as bytes, a `str` is hashed as text, `bytes` as they are.
Pass `Path` objects for files on disk: a `str` is taken as the content itself, not as a path. Include every file
that defines the candidate (code, settings, the list of inputs). Freezing the same family again with identical
files returns the existing record and spends nothing (a new `planned` is ignored then); with different files it is
refused.

### 4. Record any sealed units already read (`exposed`, `overlaps`)

Sealed data can be read by accident: a warm-up window that reaches into the first sealed month, a check of a dry
run's own days, a bug. Record each such read:

```python
ft.exposed(["2027-01"], "a 60-day warm-up read into January", "commit abc1234")
```

Every family's test that begins after this leaves those units out and lists them (`left_out_exposed`). Only
exposures recorded before the test began count, so a unit cannot be dropped after its value is seen.

`overlaps(window, spans)` returns the sealed spans that a read's window touches, ends included, for any values
that compare (dates as ISO text, times, numbers). Give the read's whole window, warm-up and trailing data
included, and call it in any script that reads near a seal.

### 5. Begin, then read the sealed data (`begin`)

```python
ft.begin("drift-detector", files)
```

`begin` checks that the family is frozen, untested, not begun, and its files unchanged, then records the start.
Call it before reading any sealed data: the test is spent from that moment, and a second `begin` is refused, so
a run that reads the data, dies and starts again from the top cannot get a second look. `python final.py status`
shows such a family as "began ..., no result: spent".

### 6. Hand in the units and test (`test`)

```python
result = ft.test("drift-detector", files, units, what="monthly excess ...", conditions={"...": True})
```

- `units`: a list of `(label, value)`, one a unit, computed by the project from sealed data only. Labels must be
  unique and values finite.
- `what`: what a value is and how the units were chosen. It is kept with the result.
- `conditions`: the project's other requirements (its own return above zero, no unit past a loss cap), each
  `True` or `False`. The family passes only if every one is `True`.

The test (`one_sided_t`) on the units left after exposures are removed:

    n = number of units (at least 2), mean = their mean, sd = their sample standard deviation (n - 1)
    t = mean / (sd / sqrt(n))
    p = P(T_(n-1) > t)           (Student's t, from the regularised incomplete beta function)
    t_passes = p < alpha / families
    passes   = t_passes and every condition is True

A sample with fewer than 2 units, or with no spread, is refused and nothing is recorded. `t_upper` matches
`scipy.stats.t.sf` to a relative 1e-9 (`test_the_t_distribution_matches_scipy`).

The recorded result holds `n`, `mean`, `sd`, `t`, `p`, `level`, `t_passes`, `passes`, `conditions`, `units` (the
ones tested), `left_out_exposed`, `what`, the time and the commit.

### 7. Prospective units (`monitor`)

Units that arrive after freezing (new months as they happen) can be recorded beside a frozen family at any time:

```python
ft.monitor("drift-detector", "2028-01", 0.4)        # returns {"n": ..., "mean": ...}
```

They are reported, never tested: a running mean tested again and again would spend the budget many times over.
A label may be recorded once.

### 8. The ledger (`python final.py status LEDGER`)

The ledger is one JSON file, written whole through a `.part` file and `os.replace`, under an exclusive `flock`
on `LEDGER.lock`, so two processes cannot interleave. `status` prints the budget and, for each family, its state
(untested; began with no result, spent; passed or failed with n, mean, t, p and the level), its conditions, the
planned power, units left out as exposed, and the prospective units.

```bash
python research/final.py status results/final.json
```

## A complete worked example

The script below runs every step on a scratch ledger. The candidate is two small files in `candidate/`; the
unit values are simulated, standing in for the project's own computation on sealed data.

```python
import json
import random
from pathlib import Path

import final  # research/final.py, with research/ on the path

LEDGER = Path("ledger/final.json")

# 1. Power, before anything is frozen: the effect's size in SDs of one unit, worked out on open data.
for eff in (0.3, 0.6, 0.9):
    print(f"effect {eff} SD: power with 12 units {final.power(eff, 12, families=3, alpha=0.05):.2f}, "
          f"units for 80% {final.units_needed(eff, families=3, alpha=0.05)}")

# 2. The budget: at most 3 families, each tested once at 0.05 / 3.
ft = final.FinalTest(LEDGER, families=3, alpha=0.05)

# 3. Freeze the candidate: the SHA-256 of every file that defines it. This spends one of the 3.
files = {"detector.py": Path("candidate/detector.py"), "settings.json": Path("candidate/settings.json")}
fam = ft.freeze("drift-detector", files, note="register x0042, gap at 19 and 75", planned=(12, 0.9))
print("planned:", fam["planned"])

# 4. A sealed unit something already read (a warm-up window reaching into it), recorded before the test begins.
sealed = [(f"2027-{m:02d}-01", f"2027-{m:02d}-28") for m in range(1, 13)]
print("a read of 2026-11-01..2027-01-15 touches:", final.overlaps(("2026-11-01", "2027-01-15"), sealed))
ft.exposed(["2027-01"], "a 60-day warm-up read into January", "commit abc1234")

# 5. Spend the test, then (only then) read the sealed data and compute one number a unit.
ft.begin("drift-detector", files)
rng = random.Random(7)
units = [(f"2027-{m:02d}", round(0.9 + rng.gauss(0, 1.0), 3)) for m in range(1, 13)]   # the project's own numbers
result = ft.test("drift-detector", files, units, what="monthly excess detections over the baseline, per month",
                 conditions={"no month below -3": min(v for _, v in units) > -3})
print(json.dumps({k: result[k] for k in ("n", "mean", "sd", "t", "p", "level", "t_passes", "passes",
                                        "left_out_exposed", "conditions")}, indent=1))

# 6. Units that arrive later are recorded beside the family, never tested.
print("prospective:", ft.monitor("drift-detector", "2028-01", 0.4))

# 7. What the ledger refuses.
for what, act in (
        ("a second test", lambda: ft.test("drift-detector", files, units, "again")),
        ("a changed candidate", lambda: ft.freeze("drift-detector", {"detector.py": "def detect(v): return []"})),
        ("another budget", lambda: final.FinalTest(LEDGER, families=4, alpha=0.05))):
    try:
        act()
    except final.Refused as e:
        print(f"refused ({what}): {e}")
ft.freeze("family-2", {"detector.py": "two"})
ft.freeze("family-3", {"detector.py": "three"})
try:
    ft.freeze("family-4", {"detector.py": "four"})
except final.Refused as e:
    print(f"refused (a fourth family): {e}")
print(final.status(LEDGER))
```

Run from a scratch folder holding `candidate/detector.py` and `candidate/settings.json`:

```bash
PYTHONPATH=path/to/research python example.py
```

Its output (times are when it ran):

```text
effect 0.3 SD: power with 12 units 0.10, units for 80% 101
effect 0.6 SD: power with 12 units 0.37, units for 80% 27
effect 0.9 SD: power with 12 units 0.75, units for 80% 14
planned: {'units': 12, 'effect_over_sd': 0.9, 'power': 0.7467, 'units_for_80': 14}
a read of 2026-11-01..2027-01-15 touches: [('2027-01-01', '2027-01-28')]
{
 "n": 11,
 "mean": 1.1026363636363636,
 "sd": 0.6011617540607973,
 "t": 6.083273052020951,
 "p": 5.9139519873962405e-05,
 "level": 0.016666666666666666,
 "t_passes": true,
 "passes": true,
 "left_out_exposed": [
  "2027-01"
 ],
 "conditions": {
  "no month below -3": true
 }
}
prospective: {'n': 1, 'mean': 0.4}
refused (a second test): drift-detector was tested 2026-12-23T11:25:56Z (passed): a family is tested once
refused (a changed candidate): drift-detector was frozen 2026-12-23T11:25:56Z with other files: a changed candidate is a new family
refused (another budget): the ledger's budget is 3 families at 0.05, declared 2026-12-23T11:25:56Z; it cannot be changed to 4 at 0.05
refused (a fourth family): the budget of 3 families is spent (drift-detector, family-2, family-3)
budget: 3 families at 0.05 (0.01667 each), declared 2026-12-23T11:25:56Z; 3 frozen
- drift-detector (frozen 2026-12-23T11:25:56Z): PASSED 2026-12-23T11:25:56Z: n 11, mean 1.103, t 6.083, p 5.914e-05 against 0.01667, no month below -3 yes; planned 12 units at 0.9 SD: power 75% (14 units for 80%); left out as exposed: 2027-01; prospective n 1, mean 0.4
- family-2 (frozen 2026-12-23T11:25:56Z): untested
- family-3 (frozen 2026-12-23T11:25:56Z): untested
```

Reading it: January was exposed before the test began, so 11 of the 12 units were tested. Their mean, 1.10 with
a standard deviation of 0.60, gives t = 6.08 on 10 degrees of freedom and p = 0.000059, under the level of
0.0167, and the one condition held, so the family passed. Families 2 and 3 were frozen only to show the budget
running out: each spent one of the three, though neither was tested. In real use, freeze a family only when you
mean to test it.

## What the module does not do

`final.py` keeps the budget and the ledger honest. It cannot check what happens outside it, and these are the
project's part:

- **It does not read data or know which data are sealed.** Seal them in the domain's `held_out(block)`, which the
  engine refuses to run on, and keep every other script away from them. `exposed` and `overlaps` record and find
  accidental reads; they do not prevent them.
- **It does not check where the unit values came from.** They must be computed from sealed data only, by the
  frozen candidate, in a way fixed before `begin`. Freeze the code that computes them with the candidate.
- **It assumes the units are independent** and that their mean is close enough to normal for a t test. Months of
  one series are often correlated; a project whose units are not independent must say so in `what` and widen
  its own reading of the result.
- **It tests above zero, one-sided.** The value a unit must therefore be an excess over the project's own
  comparison (its baseline, its benchmark), so that zero means no effect.
- **It does not compare the planned and actual number of units.**
- **`begin` is enforced only for a run that calls it.** `begin` records the process that called it, and after a
  `begin` with no result only that process may `test`: another is refused and the test is spent. A script that
  never calls `begin` is not stopped by this, so make every test script call it first. (Ledgers written before
  23 Dec 2026 hold no process and keep the older rule: one later `test` is accepted.)
- **It is accounting, not a vault.** The ledger is a file. It makes every spent test, frozen hash and exposure a
  matter of record, and refuses a second test through its own interface, but anything with write access to the
  project (its own code, an agent session, a person) can edit the ledger, its budget or the sealed data, and
  `test` accepts whatever unit values its caller hands it. What it guarantees is that honest use leaves a
  complete, checkable trail, not that dishonest use is impossible. Keeping sealed data out of reach is the
  project's part (above); a deployment that needs more keeps the ledger and the sealed data where the research
  sessions cannot write.
- **Timestamps are to the second and compared as text.** An exposure recorded in the same second as `begin`
  counts as before it.
- **It needs `fcntl`**, so it runs on Linux and other Unix systems, not native Windows.

## Questions a session asks itself

The engine counts the model hypotheses it tries. It does not count questions a person or session answers with
its own scripts on the same data (a rerun, an effect measured on held-out data). Those spend evidence too. A way
to keep them honest:

- write each question down, and commit it, before its script runs: its data, its statistic, and how each possible
  answer will be read;
- read each result against 0.05 divided by the number of questions asked so far on that data;
- label anything looked at after the result as post hoc.

After a few dozen questions on the same span, another question is more likely to find chance than an effect:
that is the point to stop, or to move to data nobody has looked at. Where a source revises its data after
publishing, record each day's figures as first published, so a later test does not use numbers tidied up after
the fact.

## Checking these claims

```bash
cd research
python -m pytest tests/test_final.py
```

| Claim | Test in `research/tests/test_final.py` |
|---|---|
| t distribution and critical values match scipy | `test_the_t_distribution_matches_scipy`, `test_power_matches_a_simulation_and_scipy` |
| The one-sided test, and too few or identical units refused | `test_the_one_sided_test` |
| A planted effect passes and none fails | `test_a_planted_edge_passes_and_none_fails` |
| Tested once; a changed candidate refused | `test_a_family_is_tested_once_and_its_candidate_cannot_change` |
| The budget declared once; freezing spends it | `test_the_budget_is_declared_once_and_freezing_spends_it` |
| Prospective units never tested | `test_prospective_units_are_reported_never_tested` |
| Every condition must hold | `test_the_projects_conditions_must_all_hold` |
| `begin` spends the test | `test_begin_spends_the_test_before_any_data_are_read` |
| Planned power recorded | `test_freezing_records_the_planned_power` |
| `overlaps` | `test_overlaps` |
| Exposed units left out only if recorded before the test began | `test_exposed_units_are_left_out_only_if_recorded_before_the_test_began` |

## In practice

Terminal-style reconstructions of real exchanges, redrawn word for word from the saved sessions; [the showcase](../showcase.md) has all fifteen, by capability.

<img src="../img/conversations/a-test-that-cannot-be-retried.png" alt="A confirmation test that cannot be retried" width="640">

**A confirmation test that cannot be retried.** The engine's final test spends itself before any sealed data are read, so a crash cannot be retried; the trading project adopts it the same night, with its budget declared in advance. **Outcome:** a sealed test spends itself before reading data; a crash cannot buy a retry. **Verified by:** Tradingbots commits abe2e0c and 9d15fa0; research/final.py in AIResearchYoke ('a test is taken only by the process that began it'). **Limits:** No strategy from the engine has been taken through the final test; the frozen strategies the reply mentions are the project's own, frozen outside the engine. [As text](../../tools/pictures/pictures.md#14-a-confirmation-test-that-cannot-be-retried) · [in the showcase](../showcase.md#a-confirmation-test-that-cannot-be-retried)
