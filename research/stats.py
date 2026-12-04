"""The engine's statistics: thresholds set on calibration controls, false rates measured on held-out
controls with their Poisson bounds, and bootstrap intervals. Standard library and numpy only."""
import math

import numpy as np

CL = 0.95


def poisson_upper(k, cl=CL):
    """The one-sided upper bound on a Poisson mean, k events seen."""
    def cdf(lam):
        term = total = math.exp(-lam)
        for i in range(1, k + 1):
            term *= lam / i
            total += term
        return total
    lo, hi = 0.0, k + 10 + 10 * math.sqrt(k + 1)
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) > 1 - cl else (lo, mid)
    return round(hi, 4)


def runs_needed(rate, cl=CL):
    """Held-out control runs with nothing over the threshold needed before `rate` a run is shown at `cl`:
    about 30 for 0.1. Fewer runs can set a threshold but cannot show the rate."""
    return math.ceil(-math.log(1 - cl) / rate)


def _value(x):
    return -math.inf if x is None else float(x)


def threshold(scores, rate):
    """The score over which at most `rate` of these runs go (strictly over). Each score is one control run's
    highest (None: nothing reported). -inf when the runs allow everything."""
    allowed = int(math.floor(rate * len(scores) + 1e-9))
    s = sorted((_value(x) for x in scores), reverse=True)
    return s[allowed] if allowed < len(s) else -math.inf


def over(scores, thr):
    return sum(1 for x in scores if _value(x) > thr)


def false_rate(held_out, calibration, thr, rate):
    """The false rate at `thr`: measured on the held-out runs (never used to set it), with the calibration runs'
    own count beside it for reference. `shown`: the held-out upper bound is at or under `rate`."""
    k, n = over(held_out, thr), len(held_out)
    upper = round(poisson_upper(k) / n, 4) if n else None
    return {"held_out_runs": n, "held_out_over": k, "per_run": round(k / n, 4) if n else None,
            "per_run_upper95": upper, "shown": bool(upper is not None and upper <= rate),
            "runs_needed_to_show": runs_needed(rate), "target": rate,
            "calibration_runs": len(calibration), "calibration_over": over(calibration, thr)}


def interval(values, seed=0, n=2000):
    """The mean and a bootstrap 95% interval (None with fewer than two values)."""
    v = np.asarray(values, float)
    if len(v) < 2:
        return (float(v.mean()) if len(v) else None), None
    rng = np.random.default_rng(seed)
    means = v[rng.integers(0, len(v), (n, len(v)))].mean(axis=1)
    return round(float(v.mean()), 6), [round(float(x), 6) for x in np.percentile(means, [2.5, 97.5])]
