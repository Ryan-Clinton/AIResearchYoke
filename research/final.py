"""The final test: the one confirmation a candidate gets, on data that played no part in choosing it.

Discovery (the engine's stages) is a screen: a pass there is not evidence, since the bar was crossed by one of many
hypotheses on the data they were chosen on. What controls error is a test on sealed data, kept apart from
selection, under a budget declared before the first candidate reaches it. This module holds that budget and its
ledger for any project; the project computes the numbers it tests from its own sealed data (this module reads no
data), one a unit (a calendar month, a session, a block), and hands them in.

The rules it keeps, whatever the project:
- **A declared budget.** At most `families` families are ever frozen, each tested once at `alpha / families`. The
  budget is written when the ledger is made and cannot change afterwards: a ledger opened with another budget is
  refused.
- **Frozen before tested.** A family is frozen with the SHA-256 of every file that defines its candidate. Freezing
  spends one of the budget's families, tested or not, so many cannot be frozen and the best picked. A candidate
  whose files have changed since freezing is refused.
- **Once.** A family is tested once; a second test is refused, pass or fail. A failed family has spent its test.
  `begin(family, files)`, called before any sealed data are read, spends the test at once: a run that dies after
  reading them cannot start again (the family stays "began, no result", which counts as failed).
- **The project's own conditions.** `test(..., conditions={name: bool})` adds the project's other requirements
  (its own return above zero, no unit past a loss cap): the family passes only if the t test and every condition
  pass, and the ledger records each.
- **One-sided.** The test is a one-sided Student t on the units' mean, above zero (the project's excess over its
  own comparison, a unit). Units are taken as independent: a project whose units are not says so in `what`.
- **Prospective units** may be added to a frozen family at any time (`monitor`), as data arrive. They are
  reported, never tested: a running mean cannot be tested again and again without spending the budget.
- **Exposed units are left out.** `exposed(labels, what, by)` records sealed units something has already read (a
  warm-up window reaching into them, a check of a dry-run's own days, a bug). A family's test leaves out every unit
  recorded as exposed before its `begin` (or before the test, with no `begin`), and records which; an exposure
  recorded after the test began does not change it, so units cannot be dropped once their values are known.
  `overlaps(window, spans)` says which sealed spans a window (a read's start and end, warm-up included) touches.
- **Power is known before a family is spent.** `power(effect_over_sd, units, families, alpha)` is the chance the
  test passes for a true effect of that size, and `units_needed(...)` the units it would take; `freeze(...,
  planned=(units, effect_over_sd))` records it beside the family, so a family with little chance of an answer is
  seen as such before it uses one of the budget's tests.
- **Provenance.** Every test records common's commit, the time, the units and what they are.

    python final.py status LEDGER      the budget, each family's state and result

Used by Tradingbots' final test (docs/30), and offered to SignalSearchYoke and SungrazerYoke for theirs.
"""

import contextlib
import fcntl
import hashlib
import json
import math
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

# A console program started with no window of its own: from a process without a
# console (cj's launcher on Windows) each one otherwise flashes a window on the desktop.
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW

HERE = Path(__file__).resolve().parent


class Refused(Exception):
    """A step the ledger's rules do not allow."""


def common_commit():
    try:
        return subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                              text=True, timeout=10, creationflags=NO_WINDOW).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _process():
    """This process, as a begun test records it: a test is taken only by the process that began it."""
    return f"{socket.gethostname()}:{os.getpid()}"


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _betacf(a, b, x):
    """The continued fraction of the incomplete beta function (modified Lentz)."""
    tiny, qab, qap, qam = 1e-300, a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 1000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            return h
    raise ArithmeticError("the incomplete beta did not converge")


def betainc(a, b, x):
    """The regularized incomplete beta function I_x(a, b)."""
    if not 0.0 <= x <= 1.0:
        raise ValueError(f"x is {x}, not in [0, 1]")
    if x in (0.0, 1.0):
        return x
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def t_upper(t, df):
    """P(T > t) for Student's t with df degrees of freedom."""
    tail = 0.5 * betainc(df / 2.0, 0.5, df / (df + t * t))
    return tail if t > 0 else 1.0 - tail


def one_sided_t(values):
    """The one-sided t test of a mean above zero: {n, mean, sd, t, p}. A sample with no spread is refused."""
    n = len(values)
    if n < 2:
        raise Refused(f"{n} unit{'s' if n != 1 else ''}: the test needs at least 2")
    mean = sum(values) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
    if sd == 0:
        raise Refused("every unit has the same value: a t test has no spread to measure")
    t = mean / (sd / math.sqrt(n))
    return {"n": n, "mean": mean, "sd": sd, "t": t, "p": t_upper(t, n - 1)}


def t_critical(level, df):
    """The t above which a one-sided test at `level` passes, with df degrees of freedom (by bisection)."""
    lo, hi = 0.0, 1.0
    while t_upper(hi, df) > level:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_upper(mid, df) > level else (lo, mid)
    return (lo + hi) / 2


def power(effect_over_sd, units, families=1, alpha=0.05):
    """The chance the one-sided t test on `units` units passes at alpha / families when the true mean is
    `effect_over_sd` standard deviations of a unit above zero (the noncentral t approximated by a central one shifted
    by the effect; close for the sizes a final test uses)."""
    if units < 2:
        return 0.0
    df = units - 1
    return t_upper(t_critical(alpha / families, df) - effect_over_sd * math.sqrt(units), df)


def units_needed(effect_over_sd, families=1, alpha=0.05, target=0.8, most=100_000):
    """The fewest units for `power` to reach `target`, or None if not within `most`."""
    if effect_over_sd <= 0:
        return None
    lo, hi = 2, 2
    while power(effect_over_sd, hi, families, alpha) < target:
        if hi >= most:
            return None
        lo, hi = hi, min(most, hi * 2)
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (mid + 1, hi) if power(effect_over_sd, mid, families, alpha) < target else (lo, mid)
    return lo


def overlaps(window, spans):
    """The spans (start, end), ends included, that a window (start, end) touches: dates, times or numbers, any
    type that compares. A read's window includes everything it reads, warm-up and trailing data too."""
    a, b = window
    return [sp for sp in spans if a <= sp[1] and sp[0] <= b]


def shas(files):
    """{name: SHA-256} of a candidate's files: {name: text or bytes}, or {name: path}."""
    out = {}
    for name, v in files.items():
        data = Path(v).read_bytes() if isinstance(v, Path) else v.encode("utf-8") if isinstance(v, str) else v
        out[name] = hashlib.sha256(data).hexdigest()
    return out


class FinalTest:
    def __init__(self, ledger, families, alpha):
        if not isinstance(families, int) or isinstance(families, bool) or families < 1:
            raise ValueError(f"families is {families!r}: a whole number, 1 or more")
        if not 0 < alpha < 1:
            raise ValueError(f"alpha is {alpha!r}: between 0 and 1")
        self.path = Path(ledger)
        self.declared = {"families": families, "alpha": alpha, "per_family": alpha / families}
        with self._locked() as led:
            if led is None:
                self._write({"declared": dict(self.declared, utc=_now(), common=common_commit()), "families": {}})
            elif {k: led["declared"][k] for k in ("families", "alpha")} != {"families": families, "alpha": alpha}:
                raise Refused(f"the ledger's budget is {led['declared']['families']} families at "
                              f"{led['declared']['alpha']}, declared {led['declared']['utc']}; it cannot be changed "
                              f"to {families} at {alpha}")

    @contextlib.contextmanager
    def _locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_name(self.path.name + ".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else None

    def _write(self, led):
        tmp = self.path.with_name(self.path.name + ".part")
        tmp.write_text(json.dumps(led, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    def state(self):
        with self._locked() as led:
            return led

    def freeze(self, family, files, note="", planned=None):
        """Freeze a family's candidate (its files' SHA-256), spending one of the budget's families. `planned`,
        (units, effect_over_sd), records the test's power for that effect beside it."""
        got = shas(files)
        with self._locked() as led:
            fam = led["families"].get(family)
            if fam is not None:
                if fam["frozen"] != got:
                    raise Refused(f"{family} was frozen {fam['frozen_utc']} with other files: a changed candidate "
                                  "is a new family")
                return fam
            if len(led["families"]) >= led["declared"]["families"]:
                raise Refused(f"the budget of {led['declared']['families']} families is spent "
                              f"({', '.join(led['families'])})")
            fam = led["families"][family] = {"frozen": got, "frozen_utc": _now(), "note": note,
                                             "common": common_commit(), "test": None, "prospective": []}
            if planned is not None:
                n, eff = planned
                d = led["declared"]
                fam["planned"] = {"units": int(n), "effect_over_sd": float(eff),
                                  "power": round(power(float(eff), int(n), d["families"], d["alpha"]), 4),
                                  "units_for_80": units_needed(float(eff), d["families"], d["alpha"])}
            self._write(led)
            return fam

    def begin(self, family, files):
        """Spend the family's test before any sealed data are read: a second begin, or a test after a begin that
        left no result, is refused."""
        with self._locked() as led:
            fam = self._ready(led, family, files)
            fam["began"] = _now()
            fam["began_by"] = _process()
            self._write(led)
            return fam["began"]

    def _ready(self, led, family, files):
        fam = led["families"].get(family)
        if fam is None:
            raise Refused(f"{family} is not frozen: freeze it before its test")
        if fam["test"] is not None:
            raise Refused(f"{family} was tested {fam['test']['utc']} ({'passed' if fam['test']['passes'] else 'failed'}): "
                          "a family is tested once")
        if fam.get("began"):
            raise Refused(f"{family}'s test began {fam['began']} and left no result: the test is spent")
        if shas(files) != fam["frozen"]:
            raise Refused(f"{family}'s files have changed since it was frozen {fam['frozen_utc']}")
        return fam

    def test(self, family, files, units, what, conditions=None):
        """The family's one test: `units` is [(label, value), ...] from sealed data only, `what` says what a value
        is and how the units were chosen. Returns the recorded result."""
        if not what or not str(what).strip():
            raise Refused("say what the units are (`what`): the record must say what was tested")
        labels = [str(u[0]) for u in units]
        if len(set(labels)) != len(labels):
            raise Refused("a unit is given twice")
        values = [float(u[1]) for u in units]
        if not all(math.isfinite(v) for v in values):
            raise Refused("a unit's value is not a finite number")
        conditions = dict(conditions or {})
        if not all(isinstance(v, bool) for v in conditions.values()):
            raise Refused("each condition is True or False")
        with self._locked() as led:
            fam = led["families"].get(family)
            began = fam.pop("began", None) if fam is not None else None
            if began and fam.get("began_by") not in (None, _process()):
                fam["began"] = began
                raise Refused(f"{family}'s test began {began} in another process ({fam['began_by']}), which left no "
                              "result: the test is spent")
            try:
                self._ready(led, family, files)
            finally:
                if began:
                    fam["began"] = began
            out = self._exposed_before(led, began or _now())
            left_out = [lab for lab in labels if lab in out]
            values = [v for lab, v in zip(labels, values) if lab not in out]
            labels = [lab for lab in labels if lab not in out]
            res = one_sided_t(values)
            fam["test"] = dict(res, left_out_exposed=left_out, passes=res["p"] < led["declared"]["per_family"] and all(conditions.values()),
                               t_passes=res["p"] < led["declared"]["per_family"], conditions=conditions,
                               level=led["declared"]["per_family"], units=[list(u) for u in zip(labels, values)],
                               what=str(what), utc=_now(), common=common_commit())
            self._write(led)
            return fam["test"]

    def exposed(self, labels, what, by):
        """Record sealed units already read (`what`: how; `by`: the code or commit that read them). Every family's
        test that begins after this leaves them out."""
        labels = [str(x) for x in labels]
        if not labels or not str(what).strip() or not str(by).strip():
            raise Refused("an exposure names its units, what read them and how")
        with self._locked() as led:
            led.setdefault("exposed", []).append({"labels": labels, "what": str(what), "by": str(by), "utc": _now()})
            self._write(led)

    @staticmethod
    def _exposed_before(led, when):
        return {x for e in led.get("exposed", []) if e["utc"] <= when for x in e["labels"]}

    def monitor(self, family, label, value):
        """A prospective unit for a frozen family, reported beside its test and never tested."""
        value = float(value)
        if not math.isfinite(value):
            raise Refused("a unit's value is not a finite number")
        with self._locked() as led:
            fam = led["families"].get(family)
            if fam is None:
                raise Refused(f"{family} is not frozen")
            if any(u[0] == str(label) for u in fam["prospective"]):
                raise Refused(f"{family} already has prospective unit {label}")
            fam["prospective"].append([str(label), value, _now()])
            self._write(led)
            vals = [u[1] for u in fam["prospective"]]
            return {"n": len(vals), "mean": sum(vals) / len(vals)}


def status(path):
    led = json.loads(Path(path).read_text(encoding="utf-8"))
    d = led["declared"]
    lines = [f"budget: {d['families']} families at {d['alpha']} ({d['per_family']:.4g} each), declared {d['utc']}; "
             f"{len(led['families'])} frozen"]
    for name, f in led["families"].items():
        t = f["test"]
        res = (f"began {f['began']}, no result: spent" if t is None and f.get("began") else "untested" if t is None else
               f"{'PASSED' if t['passes'] else 'failed'} {t['utc']}: n {t['n']}, mean {t['mean']:.4g}, t {t['t']:.3f}, "
               f"p {t['p']:.4g} against {t['level']:.4g}"
               + "".join(f", {k} {'yes' if v else 'NO'}" for k, v in t.get("conditions", {}).items()))
        if f.get("planned"):
            pl = f["planned"]
            res += (f"; planned {pl['units']} units at {pl['effect_over_sd']:.3g} SD: power {pl['power']:.0%}"
                    f" ({pl['units_for_80'] or 'over 100,000'} units for 80%)")
        if t is not None and t.get("left_out_exposed"):
            res += f"; left out as exposed: {', '.join(t['left_out_exposed'])}"
        pro = f["prospective"]
        more = f"; prospective n {len(pro)}, mean {sum(u[1] for u in pro) / len(pro):.4g}" if pro else ""
        lines.append(f"- {name} (frozen {f['frozen_utc']}): {res}{more}")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "status":
        print(status(sys.argv[2]))
    else:
        sys.exit(__doc__)
