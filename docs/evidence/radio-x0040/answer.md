```json
{"record": "recovery", "name": "Relaxed-selection wanderer: a random-walking line",
 "idea": "A faint emission line whose centre frequency performs an unbiased random walk (no mean drift), as a free-running oscillator does, seen only in ON looks. Per block plant 8 lines at well-separated places (at least 15,000 channels apart, at least 20,000 channels from either end of the slice). Each line has a centre position p[k] in channels, where k counts 18.25 s steps of real clock time from the start of the first look (k for spectrum t of look j is round((tstart_j - tstart_0)*86400/tsamp) + t). p[k+1] = p[k] + a Gaussian step of standard deviation 12 channels (about 33 Hz), independent each step; the walk runs on through the OFF looks, where nothing is planted. In ON spectrum k the line covers the path it travelled during that integration plus an intrinsic width of 8 channels: channels round(min(p[k],p[k+1]))-4 to round(max(p[k],p[k+1]))+3 inclusive, w channels in all (typically 10-30). Add to each of those channels the raw power strength*sigma/w, where sigma is the per-channel noise standard deviation of that single spectrum near the line (robust: 1.4826*MAD of adjacent-channel differences over +-2048 channels, divided by sqrt(2)). The total added power per spectrum is therefore strength*sigma, whatever the smear. OFF looks are untouched. Report one band per line: the channels it touched in the ON looks, padded by 64 channels (well under 2 kHz in practice). Detector: per look, divide by a smooth band shape, scale to unit noise per fine channel and clip each fine channel at +3.5 sigma, so a true narrow tone can contribute almost nothing. Sum in bins of 8 channels; zero bins that are bright in 13 or more of the 16 spectra (steady carriers); subtract each spectrum's median in blocks of 256 bins; smooth with a 3-bin box (24 channels). Run a Viterbi (dynamic-programming) search for the best-scoring connected path through the 16 spectra, allowing the path to move up to +-4 bins (32 channels) per spectrum in either direction at every step, with no straight-line constraint. Take the best path-end score in overlapping cells of 1024 channels (hop 512) and standardise it over all cells of the look (median, MAD). Score of a cell = smallest standardised score among the ON looks minus the largest among the OFF looks (when that is positive). One detection per cell after suppressing neighbours, at the mean path-end frequency of the ON looks.",
 "assumption_broken": "That a signal's frequency follows a straight line in time, which is the signature of a stabilised carrier seen through smooth orbital Doppler, and so presumes a transmitter built to be received. Here every step is in a new random direction: a straight drift line of any slope collects 1-3 of 16 pixels, each already smeared over ~20 channels, and the cadence test's drift extrapolation between ON looks points nowhere. It also breaks 'communication is the purpose': nothing in this signal is designed for a receiver.",
 "why_real": "Evolutionary biology's rule of relaxed selection: a costly trait decays when nothing selects for it (cave fish lose their eyes) and then wanders by neutral drift, a random walk whose variance grows linearly in time. Holding a carrier inside one 2.79 Hz channel at 1.5 GHz is a stability of 2 parts in a billion, a costly trait that exists only where a narrowband receiver rewards it. Emission that is a by-product of doing something else (heating, power transfer, propulsion, plasma processing, ranging, unlocked oscillators such as magnetrons) is under no such selection, and free-running oscillators show random-walk frequency noise. Most radiation from a technosphere is plausibly of this unselected kind, as most of ours is. The same test separates purpose from by-product: selected carriers are straight, unselected ones diffuse.",
 "prior_art": "Close in method, not known in this application. Hidden-Markov/Viterbi tracking of wandering tones is standard in sonar (Streit & Barrett 1990) and in continuous gravitational-wave searches for spin-wandering neutron stars (Suvorova et al. 2016). Random-walk FM is textbook oscillator noise (Allan variance literature). In SETI, non-linear drift has been discussed as a nuisance (Sheikh et al. 2019 on drift rates), and machine-learning searches (Ma et al. 2023) tolerate some curvature. I know of no ON/OFF cadence search of Breakthrough Listen fine-channel data for random-walk lines, nor of the relaxed-selection argument for them, though I may be unaware of some.",
 "strength_unit": "Strength 1 = the line adds, in each 18.25 s ON spectrum, a total power equal to one per-channel noise standard deviation of that single spectrum, spread evenly over the |step|+8 channels it crossed (about 20 on average). At strength 10 each lit channel is raised about 0.5 sigma, and the summed true path is about 7 sigma per look."}
```

```python signal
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
```

```python detector
import numpy as np

GROUP = 8      # fine channels per bin
BLOCK = 256    # bins per median block
KSTEP = 4      # allowed path step, bins per spectrum
CELL = 64      # half-cell, bins (cells are 2*CELL bins, hop CELL)


def _prep(spec):
    s = np.asarray(spec, dtype=np.float32)
    T, n = s.shape
    nb = (n // GROUP // BLOCK) * BLOCK
    if nb < 4 * BLOCK:
        return None
    m = s.mean(axis=0, dtype=np.float64)
    nblk = n // 512
    bm = np.median(m[:nblk * 512].reshape(nblk, 512), axis=1)
    centres = np.arange(nblk) * 512 + 255.5
    base = np.interp(np.arange(n), centres, bm)
    badch = ~np.isfinite(base) | (base <= 0)
    base[badch] = 1.0
    x = s / base.astype(np.float32)[None, :]
    g = np.median(x[:, ::16], axis=1).astype(np.float32)
    g[~np.isfinite(g) | (g <= 0)] = 1.0
    x /= g[:, None]
    x -= np.float32(1.0)
    sub = x[:, ::16]
    sig = 1.4826 * float(np.median(np.abs(sub - np.median(sub))))
    if not np.isfinite(sig) or sig <= 0:
        sig = 1.0
    x /= np.float32(sig)
    np.nan_to_num(x, copy=False, nan=0.0, posinf=3.5, neginf=-6.0)
    np.clip(x, -6.0, 3.5, out=x)
    if badch.any():
        x[:, badch] = 0.0
    zb = x[:, :nb * GROUP].reshape(T, nb, GROUP).sum(axis=2, dtype=np.float32)
    del x
    zb /= np.float32(np.sqrt(GROUP))
    # steady carriers: bright in nearly every spectrum
    need = max(2, int(np.ceil(0.8 * T)))
    bad = (zb > 2.5).sum(axis=0) >= need
    bad2 = bad.copy()
    bad2[1:] |= bad[:-1]
    bad2[:-1] |= bad[1:]
    med = np.median(zb.reshape(T, nb // BLOCK, BLOCK), axis=2)
    zb -= np.repeat(med, BLOCK, axis=1)
    zb[:, bad2] = 0.0
    good = zb[:, ~bad2]
    if good.size > 0:
        sd = 1.4826 * float(np.median(np.abs(good[:, ::4])))
    else:
        sd = 1.0
    if not np.isfinite(sd) or sd <= 0:
        sd = 1.0
    zb /= np.float32(sd)
    y = zb.copy()
    y[:, 1:] += zb[:, :-1]
    y[:, :-1] += zb[:, 1:]
    y /= np.float32(np.sqrt(3.0))
    return y


def _path_end(y):
    T = y.shape[0]
    V = y[0].astype(np.float32).copy()
    for t in range(1, T):
        best = V.copy()
        for d in range(1, KSTEP + 1):
            np.maximum(best[d:], V[:-d], out=best[d:])
            np.maximum(best[:-d], V[d:], out=best[:-d])
        V = best + y[t]
    return V / np.float32(np.sqrt(T))


def _cells(V):
    nh = V.shape[0] // CELL
    A = V[:nh * CELL].reshape(nh, CELL)
    m1 = A.max(axis=1)
    a1 = A.argmax(axis=1) + np.arange(nh) * CELL
    M = np.maximum(m1[:-1], m1[1:])
    arg = np.where(m1[:-1] >= m1[1:], a1[:-1], a1[1:])
    return M, arg


def detect(looks):
    zs = []
    args = []
    ons = []
    for lk in looks:
        y = _prep(lk["spectra"])
        if y is None:
            return []
        V = _path_end(y)
        del y
        M, arg = _cells(V)
        med = float(np.median(M))
        mad = 1.4826 * float(np.median(np.abs(M - med)))
        if not np.isfinite(mad) or mad <= 0:
            mad = 1.0
        zs.append((M - med) / mad)
        args.append(arg)
        ons.append(bool(lk["on"]))
    nc = min(z.shape[0] for z in zs)
    if nc < 1:
        return []
    zon = [zs[j][:nc] for j in range(len(looks)) if ons[j]]
    zoff = [zs[j][:nc] for j in range(len(looks)) if not ons[j]]
    aon = [args[j][:nc] for j in range(len(looks)) if ons[j]]
    if len(zon) == 0:
        return []
    s = np.min(np.stack(zon), axis=0)
    if len(zoff) > 0:
        s = s - np.maximum(0.0, np.max(np.stack(zoff), axis=0))
    s = np.where(np.isfinite(s), s, -1e9)

    fch1 = float(looks[0]["fch1"])
    foff = float(looks[0]["foff"])
    order = np.argsort(-s)
    taken = np.zeros(nc, dtype=bool)
    out = []
    for c in order:
        c = int(c)
        if s[c] <= 0:
            break
        if taken[c]:
            continue
        taken[max(0, c - 2):c + 3] = True
        b = float(np.mean([float(a[c]) for a in aon]))
        ch = GROUP * b + (GROUP - 1) / 2.0
        out.append({"frequency_mhz": fch1 + ch * foff, "score": float(s[c])})
        if len(out) >= 300:
            break
    return out
```