import math
import numpy as np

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


def plant(view, rng, strength):
    frames, valid, units = view["frames"], view["valid"], view["units"]
    nf = len(frames)
    H, W = frames[0].shape
    ub = int(view.get("unit_block", 64) or 64)
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    tau = tau - tau[0]
    try:
        sky = _sky(view)
        lane = _lane(sky)
    except Exception:
        sky, lane = None, math.pi / 2
    out, placed = [], []

    def gain(j, col, row):
        un = np.asarray(units[j], float)
        g = un[min(max(row // ub, 0), un.shape[0] - 1),
               min(max(col // ub, 0), un.shape[1] - 1)]
        if np.isfinite(g) and g > 0:
            return float(g)
        pos = un[np.isfinite(un) & (un > 0)]
        return float(np.median(pos)) if pos.size else None

    def paint(X, Y, b):
        for j in range(nf):
            col0, row0 = int(round(X[j])), int(round(H - 1 - Y[j]))
            c0, c1 = max(0, col0 - 5), min(W, col0 + 6)
            r0, r1 = max(0, row0 - 5), min(H, row0 + 6)
            if c0 >= c1 or r0 >= r1:
                continue
            g = gain(j, col0, row0)
            if g is None:
                continue
            gx = np.arange(c0, c1)[None, :] - X[j]
            gy = (H - 1 - np.arange(r0, r1))[:, None] - Y[j]
            r2 = gx * gx + gy * gy
            shape = np.where(r2 <= 25.0, np.exp(-r2 / (2.0 * 1.44)), 0.0)
            add = float(strength) * float(b[j]) * g * shape * valid[j][r0:r1, c0:c1]
            frames[j][r0:r1, c0:c1] += add.astype(frames[j].dtype)

    def emit(X, Y, fx, fy):
        out.append({"x0": float(X[0]), "y0": float(Y[0]),
                    "vx": float(fx[1]), "vy": float(fy[1]),
                    "ax": float(2 * fx[0]), "ay": float(2 * fy[0])})

    if sky is not None:
        for trial in range(1500):
            if len(placed) >= 3:
                break
            relaxed = trial > 900
            d = float(rng.normal(0.0, 3.0))
            try:
                ox, oy, ot = _orbit(sky, float(rng.uniform(0.0045, 0.009)),
                                    144.0 + float(rng.normal(0.0, 1.5)), 2.0 + d,
                                    82.0 + 0.8 * d + float(rng.normal(0.0, 1.0)))
            except Exception:
                break
            rho = np.hypot(ox, oy)
            want = float(rng.uniform(480.0, 1150.0))
            low = int(np.argmin(rho))
            k = np.nonzero(rho[:low + 1] >= want)[0]
            if len(k) == 0:
                continue
            tt = ot[k[-1]] + tau
            if tt[-1] > ot[-1]:
                continue
            px, py = np.interp(tt, ot, ox), np.interp(tt, ot, oy)
            fx, fy = np.polyfit(tau, px, 2), np.polyfit(tau, py, 2)
            px, py = np.polyval(fx, tau), np.polyval(fy, tau)
            rr_ = np.hypot(px, py)
            if rr_.min() < 330 or rr_.max() > 1230:
                continue
            if np.abs(_wrap(np.arctan2(py, px) - lane)).max() > math.radians(10):
                continue
            tm = tau.mean()
            v = math.hypot(2 * fx[0] * tm + fx[1], 2 * fy[0] * tm + fy[1])
            if not 1.0 <= v <= 14.0:
                continue
            X, Y = sx + px, sy + py
            good = 0
            for j in range(nf):
                col = int(round(X[j]))
                row = int(round(H - 1 - Y[j]))
                good += bool(8 <= col < W - 8 and 8 <= row < H - 8
                             and valid[j][row, col])
            if good < (nf - 4 if relaxed else nf - 1):
                continue
            if any(np.hypot(X - a, Y - c).min() < (40 if relaxed else 60)
                   for a, c in placed):
                continue
            beta = float(rng.uniform(0.0, 3.0))
            b = (rr_ / rr_.min()) ** (-beta)
            placed.append((X, Y))
            paint(X, Y, b)
            emit(X, Y, fx, fy)

    if not out:
        c, s = math.cos(lane), math.sin(lane)
        fx = np.array([0.0, -3.0 * c, 750.0 * c])
        fy = np.array([0.0, -3.0 * s, 750.0 * s])
        X = sx + np.polyval(fx, tau)
        Y = sy + np.polyval(fy, tau)
        paint(X, Y, np.ones(nf))
        emit(X, Y, fx, fy)
    return out
