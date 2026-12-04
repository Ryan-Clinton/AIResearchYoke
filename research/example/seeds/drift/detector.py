"""Shift and add: each reading's z, summed along every path of -3 to 3 sensors a reading, over the square root of the readings."""
import numpy as np


def detect(view):
    r = view["readings"].astype(np.float64)
    med = np.median(r, axis=1, keepdims=True)
    sig = 1.4826 * np.median(np.abs(r - med), axis=1, keepdims=True)
    z = (r - med) / np.where(sig > 0, sig, 1.0)
    n_e, n_s = z.shape
    out = []
    for v in range(-3, 4):
        total = np.zeros(n_s)
        for e in range(n_e):
            total += np.roll(z[e], -v * e)
        total /= np.sqrt(n_e)
        lo, hi = max(0, -3 * (n_e - 1)), n_s - 3 * (n_e - 1)
        for x in np.argsort(total[lo:hi])[::-1][:30] + lo:
            out.append({"x": float(x), "epoch": 0.0, "score": float(total[x])})
    return out
