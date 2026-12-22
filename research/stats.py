"""The engine's statistics: thresholds set on calibration controls, false rates measured on held-out
controls with their Poisson bounds, and bootstrap intervals. Standard library and numpy only."""
import math

import numpy as np

CL = 0.95


def _poisson_cdf(k, lam):
    """P(X <= k) for a Poisson mean lam, summed in logs: exp(-lam) alone underflows to 0 past lam of about 745,
    which held every bound there."""
    if k < 0:
        return 0.0
    if lam <= 0:
        return 1.0
    ll, t = math.log(lam), -lam
    logs = [t]
    for i in range(1, k + 1):
        t += ll - math.log(i)
        logs.append(t)
    top = max(logs)
    return min(1.0, math.exp(top) * math.fsum(math.exp(x - top) for x in logs))


def poisson_upper(k, cl=CL):
    """The one-sided upper bound on a Poisson mean, k events seen."""
    lo, hi = 0.0, k + 10 + 10 * math.sqrt(k + 1)
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _poisson_cdf(k, mid) > 1 - cl else (lo, mid)
    return round(hi, 4)


def poisson_lower(k, cl=CL):
    """The one-sided lower bound on a Poisson mean, k events seen (0 for none)."""
    if k == 0:
        return 0.0
    lo, hi = 0.0, float(k)
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if 1 - _poisson_cdf(k - 1, mid) < 1 - cl else (lo, mid)
    return round(lo, 4)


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


def rate(k, n):
    """k events in n runs: the rate a run, with its 95% bounds."""
    return {"count": k, "runs": n, "per_run": round(k / n, 4) if n else None,
            "lower95": round(poisson_lower(k) / n, 4) if n else None,
            "upper95": round(poisson_upper(k) / n, 4) if n else None}


def verdict(k, n, target):
    """"shown": the upper bound is at or under the target; "failed": the lower bound is over it (the data say the
    rate is higher); "insufficient": neither, more control runs are needed."""
    if not n:
        return "insufficient"
    if poisson_upper(k) / n <= target:
        return "shown"
    if poisson_lower(k) / n > target:
        return "failed"
    return "insufficient"


def false_rate(held_out, calibration, thr, target, held_out_counts=None, held_out_thr=None):
    """The false rate at `thr`, measured on held-out runs that never set it: runs with anything over it (what the
    threshold controls, and what the verdict is on) and, given each run's count over it, false candidates in all
    (what a search would have to look at). The calibration runs' own count is beside it, for reference only.
    `held_out_thr`, one threshold a held-out run, when the runs were judged at different thresholds (crossed)."""
    n = len(held_out)
    k = over(held_out, thr) if held_out_thr is None else sum(
        1 for x, th in zip(held_out, held_out_thr) if _value(x) > th)
    out = {"runs_over": rate(k, n), "verdict": verdict(k, n, target), "target": target,
           "runs_needed_to_show": runs_needed(target), "calibration_runs": len(calibration),
           "calibration_over": over(calibration, thr)}
    if held_out_counts is not None:
        out["false_candidates"] = rate(sum(held_out_counts), n)
    return out


def interval(values, seed=0, n=2000):
    """The mean and a bootstrap 95% interval (None with fewer than two values)."""
    v = np.asarray(values, float)
    if len(v) < 2:
        return (float(v.mean()) if len(v) else None), None
    rng = np.random.default_rng(seed)
    means = v[rng.integers(0, len(v), (n, len(v)))].mean(axis=1)
    return round(float(v.mean()), 6), [round(float(x), 6) for x in np.percentile(means, [2.5, 97.5])]
