"""Five faint bumps, each moving v sensors a reading, each with S/N `strength` over the 16 readings."""
import numpy as np


def plant(view, rng, strength):
    r = view["readings"]
    n_e, n_s = r.shape
    amp = strength / np.sqrt(n_e)
    out = []
    for lo in (50, 140, 230, 320, 410):
        v = int(rng.integers(-3, 4))
        x0 = int(rng.integers(lo, lo + 40))
        for e in range(n_e):
            r[e, x0 + v * e] += amp
        out.append({"x": x0, "v": v})
    return out
