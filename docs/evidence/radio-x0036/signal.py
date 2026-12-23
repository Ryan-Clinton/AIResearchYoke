import numpy as np

W = 6000
SPAN = 24000

def plant(looks, rng, strength):
    n = int(looks[0]["spectra"].shape[1])
    margin = 1000
    hi_lo = n - margin - SPAN - W
    lo0 = int(rng.integers(margin, max(margin + 1, hi_lo)))
    rev = bool(rng.integers(0, 2))
    e = 5.0 * 3e-4 * float(strength)
    on_idx = [j for j in range(len(looks)) if looks[j]["on"]]
    on_idx.sort(key=lambda j: looks[j]["tstart"])
    total = sum(looks[j]["spectra"].shape[0] for j in on_idx)
    denom = max(1, total - 1)
    m = 0
    for j in on_idx:
        s = looks[j]["spectra"]
        for t in range(s.shape[0]):
            off = int(round(SPAN * m / denom))
            if rev:
                off = SPAN - off
            st = lo0 + off
            s[t, st:st + W] *= np.float32(1.0 + e)
            m += 1
        looks[j]["spectra"] = s
    f0 = float(looks[0]["fch1"])
    fo = float(looks[0]["foff"])
    fa = f0 + fo * lo0
    fb = f0 + fo * (lo0 + SPAN + W)
    return [{"band": [float(min(fa, fb)), float(max(fa, fb))]}]
