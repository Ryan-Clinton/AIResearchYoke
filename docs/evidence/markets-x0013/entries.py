import math
import numpy as np
import tbind


def _rsum(x, W):
    # trailing sum over the last W columns, inclusive of the current one; causal
    x = np.where(np.isfinite(x), x, 0.0).astype(np.float64)
    n, T = x.shape
    cs = np.zeros((n, T + 1))
    cs[:, 1:] = np.cumsum(x, axis=1)
    lo = np.zeros((n, T))
    if T > W:
        lo[:, W:] = cs[:, 1:T - W + 1]
    return cs[:, 1:] - lo


def _shift(x, k):
    out = np.full_like(x, np.nan)
    if k < x.shape[1]:
        out[:, k:] = x[:, :x.shape[1] - k]
    return out


def _residual_z(view):
    tf = view["1h"]
    c = np.asarray(tf["close"], dtype=np.float64)
    n, T = c.shape
    r = np.full((n, T), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        r[:, 1:] = np.log(c[:, 1:] / c[:, :-1])
    b = view["btc"]
    W = 480
    if b is not None and b >= 0:
        rb = np.broadcast_to(r[b], (n, T))
        m = np.isfinite(r) & np.isfinite(rb)
        xi = np.where(m, r, 0.0)
        xb = np.where(m, rb, 0.0)
        cnt = _rsum(m.astype(float), W)
        sx = _rsum(xi, W)
        sb = _rsum(xb, W)
        sxb = _rsum(xi * xb, W)
        sbb = _rsum(xb * xb, W)
        with np.errstate(divide="ignore", invalid="ignore"):
            cov = sxb / cnt - sx * sb / (cnt * cnt)
            var = sbb / cnt - (sb / cnt) ** 2
            beta = cov / var
        beta[(cnt < 0.6 * W) | ~np.isfinite(beta)] = np.nan
        beta = np.clip(beta, 0.0, 3.0)
        beta = _shift(beta, 1)
        e = r - beta * np.where(np.isfinite(rb), rb, np.nan)
        e[b] = np.nan
    else:
        e = r.copy()
    fin = np.isfinite(e)
    cnt = _rsum(fin.astype(float), W)
    s1 = _rsum(e, W)
    s2 = _rsum(e * e, W)
    with np.errstate(divide="ignore", invalid="ignore"):
        sig = np.sqrt(np.maximum(s2 / cnt - (s1 / cnt) ** 2, 0.0))
    sig[(cnt < 0.6 * W) | (sig <= 0)] = np.nan
    c4 = _rsum(fin.astype(float), 4)
    S = _rsum(e, 4)
    S[c4 < 4] = np.nan
    with np.errstate(divide="ignore", invalid="ignore"):
        z = S / (2.0 * sig)
    # coin's own autocorrelation of non-overlapping 4h residual moves
    Sl = _shift(S, 4)
    ok = np.isfinite(S) & np.isfinite(Sl)
    p = np.where(ok, S * Sl, 0.0)
    q = np.where(ok, S * S, 0.0)
    WA = 720
    num = _rsum(p, WA)
    den = _rsum(q, WA)
    na = _rsum(ok.astype(float), WA)
    with np.errstate(divide="ignore", invalid="ignore"):
        ac = num / den
    ac[(na < 400) | (den <= 0)] = np.nan
    return z, ac


def entries(view):
    tf = view["1h"]
    start = int(tf["start"])
    z, ac = _residual_z(view)
    zp = _shift(z, 1)
    with np.errstate(invalid="ignore"):
        mask = (z < -2.0) & (zp >= -2.0) & (ac < -0.05)
    mask &= np.isfinite(z) & np.isfinite(zp) & np.isfinite(ac)
    mask[:, :start] = False
    sig = {}
    for i in range(mask.shape[0]):
        idx = np.nonzero(mask[i])[0]
        if idx.size:
            sig[str(i)] = [int(k) for k in idx]
    return {"timeframe": "1h", "list": "40", "signals": sig}
