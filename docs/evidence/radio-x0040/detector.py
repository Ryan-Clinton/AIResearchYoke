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
