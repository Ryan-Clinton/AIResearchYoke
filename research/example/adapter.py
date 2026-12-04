"""The example's adapter, run inside the sandbox (worker.py's docstring says what an adapter defines). The control
arrangements are the readings in four fixed wrong orders: anything that needs the true order loses it there."""
import math
from pathlib import Path

import numpy as np

IMPORTS = ()
ORDERS = tuple(tuple(int(i) for i in np.random.default_rng(k).permutation(16)) for k in range(4))   # fixed wrong orders
NEAR = 2


def load(block):
    return {"readings": np.load(Path(block) / "readings.npy")}


def arrays(state):
    return [state["readings"]]


def controls(state):
    return list(ORDERS)


def view(state, arrays_, key):
    r = arrays_[0]
    return {"readings": r if key is None else r[list(key)]}


def planted(obj):
    return [obj["readings"]]


def truth(value):
    if not isinstance(value, list):
        return "plant must return a list"
    out = []
    for t in value:
        try:
            x, v = float(t["x"]), float(t["v"])
        except (TypeError, KeyError, ValueError):
            return "each item needs a number x and a number v"
        if not (math.isfinite(x) and math.isfinite(v)):
            return "x and v must be finite"
        out.append({"x": x, "v": v})
    return out


def hit(item, d):
    if "x" not in d:
        return False
    e = d.get("epoch", 0.0)
    return abs(d["x"] - (item["x"] + item["v"] * e)) <= NEAR


def baseline(state, arrays_, key, changed):
    """One reading at a time: each reading's sensors as z against that reading's own median and scatter; its
    strongest 20 places."""
    r = view(state, arrays_, key)["readings"].astype(np.float64)
    out = []
    for e, row in enumerate(r):
        med = np.median(row)
        sig = 1.4826 * np.median(np.abs(row - med)) or 1.0
        z = (row - med) / sig
        for x in np.argsort(z)[::-1][:20]:
            out.append({"x": float(x), "epoch": float(e), "score": float(z[x])})
    return out
