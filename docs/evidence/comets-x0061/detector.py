import math
import numpy as np
from scipy import ndimage

MU = 0.01720209895 ** 2  # AU^3 / day^2


def _num(h, k, default=None):
    try:
        v = float(h.get(k))
        return v if math.isfinite(v) else default
    except (TypeError, ValueError):
        return default


def _days(h):
    for k in ("DATE-OBS", "DATE_OBS", "DATE-BEG", "DATE-AVG", "DATE-END", "DATE"):
        try:
            y, m, d = [int(c) for c in str(h.get(k, "")).strip()[:10].split("-")]
            if y > 1990:
                return (367 * y - (7 * (y + (m + 9) // 12)) // 4
                        + (275 * m) // 9 + d - 730530)
        except (ValueError, TypeError):
            continue
    return None


def _sky(view):
    h, day = None, None
    for g in view["geometry"]:
        day = _days(g)
        h = g
        if day is not None:
            break
    if day is None:
        raise ValueError("no date in the headers")
    g0 = math.radians(357.529 + 0.98560028 * day)
    lon = math.radians(280.459 + 0.98564736 * day + 1.915 * math.sin(g0)
                       + 0.020 * math.sin(2 * g0) + 180.0)
    e = np.array([math.cos(lon), math.sin(lon), 0.0])
    suf, kind = "", "HPLN"
    for want in ("HPLN", "RA"):
        hit = [s for s in ("", "A", "B", "C", "S")
               if str(h.get("CTYPE1" + s, "")).strip().upper().startswith(want)]
        if hit:
            suf, kind = hit[0], want
            break
    if kind == "HPLN":
        inc, node = math.radians(7.25), math.radians(75.76)
        pole = np.array([math.sin(inc) * math.sin(node),
                         -math.sin(inc) * math.cos(node), math.cos(inc)])
        flip = 1.0
    else:
        eps = math.radians(23.44)
        pole = np.array([0.0, math.sin(eps), math.cos(eps)])
        flip = -1.0
    north = pole - pole.dot(e) * e
    north /= np.linalg.norm(north)
    west = np.cross(north, e)
    c1 = _num(h, "CDELT1" + suf, None)
    c2 = _num(h, "CDELT2" + suf, None)
    pc = [_num(h, "PC%d_%d%s" % (i, j, suf)) for i in (1, 2) for j in (1, 2)]
    cd = [_num(h, "CD%d_%d%s" % (i, j, suf)) for i in (1, 2) for j in (1, 2)]
    if c1 and c2 and any(v is not None for v in pc):
        pc = [d if v is None else v for v, d in zip(pc, (1.0, 0.0, 0.0, 1.0))]
        m = np.array([[c1 * pc[0], c1 * pc[1]], [c2 * pc[2], c2 * pc[3]]])
    elif any(v is not None for v in cd):
        m = np.array([0.0 if v is None else v for v in cd]).reshape(2, 2)
    else:
        c1 = c1 or 19.3 * flip
        c2 = c2 or 19.3
        rot = 0.0
        for k in ("CROTA2" + suf, "CROTA", "CROTA1" + suf):
            v = _num(h, k)
            if v is not None:
                rot = math.radians(v)
                break
        m = np.array([[c1 * math.cos(rot), -c2 * math.sin(rot)],
                      [c1 * math.sin(rot), c2 * math.cos(rot)]])
    size = math.sqrt(abs(np.linalg.det(m)))
    m = m * (math.pi / 180.0 if size < 0.2 else 1.0 / 206264.8)
    inv = np.linalg.inv(m)
    to_px = np.array([inv[0], -inv[1]]) * np.array([[flip, 1.0]])
    return e, west, north, to_px


def _orbit(sky, q, inc, node, peri, n=700):
    e, west, north, to_px = sky
    D = np.linspace(-9.0, -0.9, n)
    nu = 2 * np.arctan(D)
    r = q * (1 + D * D)
    i, o = math.radians(inc), math.radians(node)
    u = math.radians(peri) + nu
    cu, su = np.cos(u), np.sin(u)
    P = np.array([r * (math.cos(o) * cu - math.sin(o) * su * math.cos(i)),
                  r * (math.sin(o) * cu + math.cos(o) * su * math.cos(i)),
                  r * su * math.sin(i)])
    depth = 1.0 - e.dot(P)
    xy = to_px.dot(np.array([west.dot(P) / depth, north.dot(P) / depth]))
    t = math.sqrt(2 * q ** 3 / MU) * (D + D ** 3 / 3.0) * 96.0
    return xy[0], xy[1], t


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _lane(sky):
    x, y, t = _orbit(sky, 0.0055, 144.0, 2.0, 82.0)
    rho = np.hypot(x, y)
    k = (rho >= 460) & (rho <= 1250)
    if not k.any():
        k = rho > 0
    a = np.arctan2(y[k], x[k])
    c = math.atan2(np.sin(a).mean(), np.cos(a).mean())
    return c + float(np.median(_wrap(a - c)))


LS = (3, 4, 6, 8, 12, 16)
KS = tuple(range(-9, 10))
MS = tuple(range(-4, 5))
STEP = 2.0
HALF = math.radians(25.0)


def _field(sky):
    R, VR, VT, AR, AT = [], [], [], [], []
    for q in (0.0045, 0.0056, 0.0067, 0.0078, 0.009):
        for d in (-5.0, -2.5, 0.0, 2.5, 5.0):
            try:
                x, y, t = _orbit(sky, q, 144.0, 2.0 + d, 82.0 + 0.8 * d, n=1400)
                vx = np.gradient(x, t)
                vy = np.gradient(y, t)
                ax = np.gradient(vx, t)
                ay = np.gradient(vy, t)
            except Exception:
                continue
            rho = np.hypot(x, y)
            ok = (np.isfinite(rho) & np.isfinite(ax) & np.isfinite(ay)
                  & (rho > 60) & (rho < 1500))
            if not ok.any():
                continue
            ux = x / np.maximum(rho, 1e-9)
            uy = y / np.maximum(rho, 1e-9)
            R.append(rho[ok])
            VR.append((vx * ux + vy * uy)[ok])
            VT.append((vy * ux - vx * uy)[ok])
            AR.append((ax * ux + ay * uy)[ok])
            AT.append((ay * ux - ax * uy)[ok])
    if not R:
        raise ValueError("no orbit samples")
    R = np.concatenate(R)
    edges = np.arange(60.0, 1511.0, 10.0)
    cen = 0.5 * (edges[1:] + edges[:-1])
    bi = np.digitize(R, edges) - 1
    fields = []
    for arr in (VR, VT, AR, AT):
        arr = np.concatenate(arr)
        med = np.full(cen.size, np.nan)
        for b in np.unique(bi):
            if 0 <= b < cen.size:
                med[b] = np.median(arr[bi == b])
        good = np.isfinite(med)
        if not good.any():
            raise ValueError("empty field")
        fields.append(np.interp(cen, cen[good], med[good]))
    return cen, fields


def detect(view):
    maps = view["maps"]
    nf = len(maps)
    if nf < 3:
        return []
    H, W = np.asarray(maps[0]).shape
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    T = tau - tau[-1]
    T2 = 0.5 * T * T
    span = max(-float(T[0]), 1.0)
    try:
        sky = _sky(view)
        lane = _lane(sky)
        cen, (fvr, fvt, far, fat) = _field(sky)
    except Exception:
        return []

    # end cells (position at the newest picture), 2-px grid
    rr = np.arange(0, H, 2)
    cc = np.arange(0, W, 2)
    RR, CC = np.meshgrid(rr, cc, indexing="ij")
    Xg = CC.astype(float)
    Yg = (H - 1 - RR).astype(float)
    dx = Xg - sx
    dy = Yg - sy
    rho = np.hypot(dx, dy)
    da = _wrap(np.arctan2(dy, dx) - lane)
    sel = (np.abs(da) < HALF) & (rho >= 150) & (rho <= 1250)
    gi, gk = np.nonzero(sel)
    if gi.size < 500:
        return []
    N = gi.size
    Xc = Xg[gi, gk]
    Yc = Yg[gi, gk]
    Rf = RR[gi, gk]
    Cf = CC[gi, gk]
    rc = np.maximum(rho[gi, gk], 1.0)
    ux = dx[gi, gk] / rc
    uy = dy[gi, gk] / rc
    vr = np.interp(rc, cen, fvr)
    vt = np.interp(rc, cen, fvt)
    ar = np.interp(rc, cen, far)
    at_ = np.interp(rc, cen, fat)
    vx0 = vr * ux - vt * uy
    vy0 = vr * uy + vt * ux
    ax0 = ar * ux - at_ * uy
    ay0 = ar * uy + at_ * ux
    spd = np.maximum(np.hypot(vx0, vy0), 0.5)
    nx = -vy0 / spd
    ny = vx0 / spd

    # prepared maps
    HW = H * W
    Z = np.zeros((nf, HW), np.float32)
    OK = np.zeros((nf, HW), bool)
    for j in range(nf):
        m = np.asarray(maps[j], np.float32)
        fin = np.isfinite(m)
        val = np.where(fin, np.clip(m, -4.0, 4.0), 0.0).astype(np.float32)
        s = ndimage.gaussian_filter(val, 0.8, mode="constant")
        w = ndimage.gaussian_filter(fin.astype(np.float32), 0.8, mode="constant")
        ok = w > 0.6
        Z[j] = np.where(ok, s / np.maximum(w, 0.6), 0.0).ravel()
        OK[j] = ok.ravel()
    cnt = OK.sum(0).astype(np.float32)
    mean = Z.sum(0) / np.maximum(cnt, 1.0)
    mean[cnt < 8] = 0.0
    samp = (Rf[::5].astype(np.int64) * W + Cf[::5].astype(np.int64))
    for j in range(nf):
        z = (Z[j] - mean) * OK[j]
        okj = OK[j][samp]
        v = z[samp][okj]
        if v.size > 100:
            med = float(np.median(v))
            sd = 1.4826 * float(np.median(np.abs(v - med)))
        else:
            med, sd = 0.0, 1.0
        sd = max(sd, 0.05)
        Z[j] = np.clip((z - med) / sd, -5.0, 5.0) * OK[j]
    del mean, cnt

    best = np.full(N, -np.inf, np.float32)
    bK = np.zeros(N, np.int8)
    bM = np.zeros(N, np.int8)
    bL = np.zeros(N, np.int8)
    bE = np.zeros(N, np.int8)
    sub = np.arange(0, N, 5)
    Gc = np.zeros((nf + 1, N), np.float32)
    Cc = np.zeros((nf + 1, N), np.float32)
    Pc = np.zeros((nf + 1, N), np.float32)

    for kk in KS:
        f = 1.0 + np.clip(kk * STEP / (spd * span), -0.45, 0.45)
        for mm in MS:
            bet = mm * STEP / span
            vx = vx0 * f + nx * bet
            vy = vy0 * f + ny * bet
            ax = ax0 * f * f
            ay = ay0 * f * f
            for j in range(nf):
                xj = Xc + vx * T[j] + ax * T2[j]
                yj = Yc + vy * T[j] + ay * T2[j]
                col = np.rint(xj).astype(np.int64)
                row = np.rint((H - 1) - yj).astype(np.int64)
                inb = (col >= 0) & (col < W) & (row >= 0) & (row < H)
                flat = np.where(inb, row * W + col, 0)
                o = OK[j][flat] & inb
                g = np.where(o, Z[j][flat], 0.0).astype(np.float32)
                Gc[j + 1] = Gc[j] + g
                Cc[j + 1] = Cc[j] + o
                Pc[j + 1] = Pc[j] + (g >= 1.0)
            tb = np.full(N, -np.inf, np.float32)
            tL = np.zeros(N, np.int8)
            tE = np.zeros(N, np.int8)
            for L in LS:
                if L > nf:
                    continue
                need = max(2, int(math.ceil(0.75 * L)))
                needp = max(2, int(math.ceil(0.4 * L)))
                nE = nf - L + 1
                pen = 0.15 * math.log(nE)
                sL = np.full(N, -np.inf, np.float32)
                eL = np.zeros(N, np.int8)
                med, sd = 0.0, 1.0
                for e in range(L - 1, nf):
                    s = Gc[e + 1] - Gc[e + 1 - L]
                    n = Cc[e + 1] - Cc[e + 1 - L]
                    p = Pc[e + 1] - Pc[e + 1 - L]
                    sc = s / np.sqrt(np.maximum(n, 1.0))
                    sc[(n < need) | (p < needp)] = -np.inf
                    if e == nf - 1:
                        ref = sc[sub]
                        ref = ref[np.isfinite(ref)]
                        if ref.size >= 200:
                            med = float(np.median(ref))
                            sd = max(1.4826 * float(np.median(np.abs(ref - med))), 0.3)
                    up = sc > sL
                    sL[up] = sc[up]
                    eL[up] = e
                z = (sL - med) / sd - pen
                up = z > tb
                tb[up] = z[up]
                tL[up] = L
                tE[up] = eL[up]
            up = tb > best
            best[up] = tb[up]
            bK[up] = kk
            bM[up] = mm
            bL[up] = tL[up]
            bE[up] = tE[up]

    grid = np.full((rr.size, cc.size), -np.inf, np.float32)
    grid[gi, gk] = best
    idg = np.full((rr.size, cc.size), -1, np.int64)
    idg[gi, gk] = np.arange(N)
    top = ndimage.maximum_filter(grid, size=7, mode="constant", cval=-np.inf)
    pk = (grid == top) & (grid > 3.0)
    pi_, pk_ = np.nonzero(pk)
    if pi_.size == 0:
        return []
    ids = idg[pi_, pk_]
    ids = ids[ids >= 0]
    order = np.argsort(-best[ids])[:1000]
    out = []
    for q in order:
        c = int(ids[q])
        kk, mm, L, e = int(bK[c]), int(bM[c]), int(bL[c]), int(bE[c])
        if L < 2:
            continue
        f = 1.0 + float(np.clip(kk * STEP / (spd[c] * span), -0.45, 0.45))
        bet = mm * STEP / span
        vx = vx0[c] * f + nx[c] * bet
        vy = vy0[c] * f + ny[c] * bet
        ax = ax0[c] * f * f
        ay = ay0[c] * f * f
        te = float(T[e])
        x = Xc[c] + vx * te + 0.5 * ax * te * te
        y = Yc[c] + vy * te + 0.5 * ay * te * te
        vxe = vx + ax * te
        vye = vy + ay * te
        amag = math.hypot(ax, ay)
        if amag > 1.0:
            ax, ay = ax / amag, ay / amag
        det = {"x": float(x), "y": float(y), "frame": int(e),
               "score": float(best[c]), "vx": float(vxe), "vy": float(vye),
               "ax": float(ax), "ay": float(ay), "n": int(min(max(L, 2), 16))}
        if all(math.isfinite(v) for v in det.values()):
            out.append(det)
    return out[:1000]
