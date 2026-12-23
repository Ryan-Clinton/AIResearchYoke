import numpy as np

B = 32768
EDGE = 512
WIDTHS = (32768, 65536)

def _clipped_cumsum(look):
    p = np.asarray(look["spectra"], dtype=np.float64).mean(axis=0)
    p = np.nan_to_num(p, nan=0.0, posinf=0.0, neginf=0.0)
    n = p.shape[0]
    nb = n // B
    body = p[:nb * B]
    med = np.median(body.reshape(nb, B), axis=1)
    c = np.minimum(body, np.repeat(med, B) * 3.0)
    return np.concatenate([[0.0], np.cumsum(c)]), nb * B

def detect(looks):
    cums_on, cums_off = [], []
    nuse = None
    for lk in looks:
        cs, nu = _clipped_cumsum(lk)
        nuse = nu if nuse is None else min(nuse, nu)
        (cums_on if lk["on"] else cums_off).append(cs)
    if not cums_on or not cums_off or nuse is None:
        return []
    f0 = float(looks[0]["fch1"])
    fo = float(looks[0]["foff"])
    cands = []
    for Wd in WIDTHS:
        stride = Wd // 2
        starts = np.arange(EDGE, nuse - EDGE - Wd + 1, stride)
        if len(starts) < 8:
            continue
        on = np.mean([c[starts + Wd] - c[starts] for c in cums_on], axis=0)
        off = np.mean([c[starts + Wd] - c[starts] for c in cums_off], axis=0)
        d = (on - off) / (0.5 * (on + off) + 1e-30)
        d = d - np.median(d)
        mad = 1.4826 * np.median(np.abs(d)) + 1e-12
        z = d / mad - np.sqrt(2.0 * np.log(len(starts)))
        for i in range(len(starts)):
            cands.append((float(z[i]), f0 + fo * (starts[i] + Wd / 2.0)))
    cands.sort(key=lambda x: -x[0])
    return [{"frequency_mhz": float(f), "score": float(s)} for s, f in cands[:1000]]
