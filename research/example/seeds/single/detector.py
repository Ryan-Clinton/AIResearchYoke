import numpy as np


def detect(view):
    r = view["readings"].astype(np.float64)
    out = []
    for e, row in enumerate(r):
        med = np.median(row)
        sig = 1.4826 * np.median(np.abs(row - med)) or 1.0
        z = (row - med) / sig
        for x in np.argsort(z)[::-1][:20]:
            out.append({"x": float(x), "epoch": float(e), "score": float(z[x])})
    return out
