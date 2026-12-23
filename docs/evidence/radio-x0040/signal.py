import numpy as np


def plant(looks, rng, strength):
    n = int(looks[0]["spectra"].shape[1])
    tsamp = float(looks[0]["tsamp"])
    t0 = min(float(lk["tstart"]) for lk in looks)
    koff = [int(round((float(lk["tstart"]) - t0) * 86400.0 / tsamp)) for lk in looks]
    kmax = max(koff[j] + int(looks[j]["spectra"].shape[0]) for j in range(len(looks))) + 2

    margin = 20000
    usable = n - 2 * margin
    nsig = int(min(8, usable // 30000))
    if nsig < 1:
        nsig = 1
        margin = n // 3
        usable = n - 2 * margin
    cell = usable / float(nsig)

    out = []
    for i in range(nsig):
        start = margin + (i + 0.25 + 0.5 * rng.random()) * cell
        steps = rng.normal(0.0, 12.0, kmax)
        p = start + np.concatenate([[0.0], np.cumsum(steps)])
        p = np.clip(p, start - 3000.0, start + 3000.0)
        c0 = int(round(start))
        lo_all = None
        hi_all = None
        for j, lk in enumerate(looks):
            if not bool(lk["on"]):
                continue
            spec = lk["spectra"]
            T = int(spec.shape[0])
            for t in range(T):
                k = koff[j] + t
                a = p[k]
                b = p[k + 1]
                lo = int(round(min(a, b))) - 4
                hi = int(round(max(a, b))) + 3
                w = hi - lo + 1
                seg = np.asarray(spec[t, c0 - 2048:c0 + 2048], dtype=np.float64)
                d = np.diff(seg)
                sigma = 1.4826 * float(np.median(np.abs(d - np.median(d)))) / np.sqrt(2.0)
                if not np.isfinite(sigma) or sigma <= 0:
                    sigma = float(np.std(seg)) if seg.size else 0.0
                spec[t, lo:hi + 1] += np.float32(strength * sigma / w)
                lo_all = lo if lo_all is None else min(lo_all, lo)
                hi_all = hi if hi_all is None else max(hi_all, hi)
        if lo_all is None:
            lo_all = c0 - 8
            hi_all = c0 + 8
        fch1 = float(looks[0]["fch1"])
        foff = float(looks[0]["foff"])
        f1 = fch1 + (lo_all - 64) * foff
        f2 = fch1 + (hi_all + 64) * foff
        out.append({"band": [min(f1, f2), max(f1, f2)]})
    return out
