```json
{"record": "strategy", "name": "Residual dip-buy only on coins that have been mean-reverting",
 "idea": "Timeframe 1h, list 40. For each coin i and hour t, take the hourly log return r_i,t = ln(close_t / close_{t-1}) and BTC's r_b,t. Estimate the coin's beta to BTC over the trailing 480 hours (OLS slope on hours where both trade, clipped to [0, 3]), shifted one hour so it uses data up to t-1 only. Define the residual e_i,t = r_i,t - beta_i,t-1 * r_b,t. If BTC is absent, beta = 0. BTC itself gets no residual. Let S_t be the 4-hour sum of residuals (all 4 present), sigma_t the trailing 480-hour std of e, and z_t = S_t / (2 * sigma_t). Let AC_t = sum over the trailing 720 hours of S_t * S_{t-4}, divided by the sum over the same hours of S_t^2. This is the coin's own lag-one autocorrelation of non-overlapping 4h residual moves, and it needs at least 400 valid hours. ENTRY at the close of hour t when z_t < -2 and z_{t-1} >= -2 (fresh cross) and AC_t < -0.05. In words: the coin just fell more than 2 of its own sigmas against what its BTC beta explains, and its own recent history says its residual moves tend to reverse. Coins whose residual moves persist (AC >= -0.05) are never bought on the same drop. EXIT: an exit signal while z_t > 0 (the residual drop has been made up). Time limit 12 hours, stoploss -6%, ROI 4% at 0 min, 2% after 240 min, 0.5% after 480 min.",
 "assumption_broken": "That every listed coin responds to a given price event the same way. Both frozen strategies apply one rule to all coins: Cluc buys every dip, Wolf buys every breakout. Here the reaction to an idiosyncratic shock is a per-coin property, estimated causally, and that property decides whether the coin is traded at all. The drop is also measured against the market (beta-adjusted residual) rather than as a raw price move, so a coin falling with BTC is not a 'dip'.",
 "why_real": "Among top-40 coins, idiosyncratic hourly moves have two different sources. On deep, market-made, arbitraged coins they are mostly liquidity shocks: a large seller, a liquidation cascade on one perp, an exchange-specific flow. Market makers and stat-arb desks absorb these and are paid by the reversal, so residuals mean-revert. On thinner, narrative-driven coins they are often information or attention (unlock news, listings, hype rotation), which gets priced in slowly, so residuals persist. Which kind a coin is changes slowly (venue structure, maker presence, holder base), so a trailing 30-day estimate of the coin's own residual autocorrelation should predict the next shock's sign of continuation. Who loses: impatient sellers and forced liquidations on liquid coins, who pay the reversal. Why it could fail: (1) a trailing 30-day autocorrelation of 4h sums from about 180 observations is noisy (SE around 0.075), so the -0.05 gate may barely separate coins. (2) The reversal in liquid coins may be smaller than 0.2% round-trip costs plus spread at 1h scale. (3) In down blocks, residual drops on 'reverting' coins can be the start of delistings or collapses (dead coins are included), which the -6% stop only partly caps. (4) Pro desks may already take most of the reversal within minutes, leaving nothing at the next 1h open.",
 "prior_art": "Short-term cross-sectional reversal in equities (Lehmann 1990, Lo-MacKinlay 1990), residual/idiosyncratic reversal (Blitz et al. 2013), and the liquidity-vs-information split of reversals (Avramov-Chordia-Goyal 2006, Nagel 2012). In crypto: reports of short-horizon reversal in large caps vs momentum in small caps. Gating per-asset on its own estimated autocorrelation is a known stat-arb practice, but I know of no published test on rolling top-40 crypto lists."}
```

```python entries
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
```

```python exits
import math
import numpy as np
import tbind


def _rsum(x, W):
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
    return z


def exits(view):
    z = _residual_z(view)
    with np.errstate(invalid="ignore"):
        mask = np.isfinite(z) & (z > 0.0)
    rules = {
        "stoploss": -0.06,
        "roi": {0: 0.04, 240: 0.02, 480: 0.005},
        "time_limit": 720,
    }
    return {"rules": rules, "signals": tbind.runs(mask)}
```