import math
import numpy as np
from scipy.special import erf

MU = 0.01720209895 ** 2  # AU^3 / day^2
SIG = 1.2
HEAD = 0.35
TAIL = 0.30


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


def _family(view):
    x, y, t = _orbit(_sky(view), 0.0055, 144.0, 2.0, 82.0)
    rho = np.hypot(x, y)
    k = (rho >= 460) & (rho <= 1250)
    if not k.any():
        k = rho > 0
    a = np.arctan2(y[k], x[k])
    c = math.atan2(np.sin(a).mean(), np.cos(a).mean())
    lane = c + float(np.median(_wrap(a - c)))
    vx, vy = np.gradient(x, t), np.gradient(y, t)
    ax, ay = np.gradient(vx, t), np.gradient(vy, t)
    pull = np.clip(-(ax * x + ay * y) / np.maximum(rho, 1.0), 0.0, 0.6)
    turn = _wrap(np.arctan2(vy, vx) - np.arctan2(-y, -x))
    turn = np.clip(turn, -math.radians(50), math.radians(50))
    speed = np.clip(np.hypot(vx, vy), 1.0, 14.0)
    last = max(int(np.argmin(rho)), 5)
    sl = slice(2, last + 1)
    r = np.maximum.accumulate(rho[sl][::-1])
    r = r + np.arange(len(r)) * 1e-6
    return lane, r, speed[sl][::-1], turn[sl][::-1], pull[sl][::-1]


def plant(view, rng, strength):
    frames, valid, units = view["frames"], view["valid"], view["units"]
    nf = len(frames)
    H, W = frames[0].shape
    ub = int(view.get("unit_block", 64))
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    tau = tau - tau[0]
    lane, fr, fspeed, fturn, fpull = _family(view)
    out, placed = [], []

    for _ in range(3):
        best = None
        for trial in range(600):
            rho = float(rng.uniform(650, 1100))
            al = lane + math.radians(float(rng.uniform(-12, 12)))
            turn = float(np.interp(rho, fr, fturn))
            va = al + math.pi + turn + math.radians(float(rng.uniform(-6, 6)))
            sp = float(np.interp(rho, fr, fspeed)) * float(rng.uniform(0.8, 1.25))
            pull = float(np.interp(rho, fr, fpull))
            vx, vy = sp * math.cos(va), sp * math.sin(va)
            ax, ay = -pull * math.cos(al), -pull * math.sin(al)
            x0, y0 = rho * math.cos(al), rho * math.sin(al)
            f = float(rng.uniform(0, 1))
            ang = al + f * _wrap(va + math.pi - al)
            c, s = math.cos(ang), math.sin(ang)
            L = float(rng.uniform(14, 30))
            X = sx + x0 + vx * tau + 0.5 * ax * tau ** 2
            Y = sy + y0 + vy * tau + 0.5 * ay * tau ** 2
            good = 0
            for j in range(nf):
                ok = True
                for q in (0.0, 0.5 * L + 5, L + 18):
                    col = int(round(X[j] + q * c))
                    row = int(round(H - 1 - (Y[j] + q * s)))
                    if not (8 <= col < W - 8 and 8 <= row < H - 8 and valid[j][row, col]):
                        ok = False
                        break
                good += ok
            clear = all(np.hypot(X - a, Y - b).min() >= 90 for a, b in placed)
            rank = good + (100 if clear else 0)
            if best is None or rank > best[0]:
                best = (rank, X, Y, vx, vy, ax, ay, c, s, L)
            if good == nf and clear:
                break
        _, X, Y, vx, vy, ax, ay, c, s, L = best
        placed.append((X, Y))
        k = float(rng.uniform(0.4, 1.0))
        has_head = bool(rng.uniform() < 0.7)
        gap = float(rng.uniform(0, 3)) if has_head else float(rng.uniform(4, 10))
        hh = HEAD if has_head else 0.0

        half = int(gap + L + 8)
        for j in range(nf):
            col0, row0 = int(round(X[j])), int(round(H - 1 - Y[j]))
            c0, c1 = max(0, col0 - half), min(W, col0 + half + 1)
            r0, r1 = max(0, row0 - half), min(H, row0 + half + 1)
            if c0 >= c1 or r0 >= r1:
                continue
            un = np.asarray(units[j], float)
            g = un[min(max(row0 // ub, 0), un.shape[0] - 1),
                   min(max(col0 // ub, 0), un.shape[1] - 1)]
            if not (np.isfinite(g) and g > 0):
                pos = un[np.isfinite(un) & (un > 0)]
                if pos.size == 0:
                    continue
                g = float(np.median(pos))
            gx = np.arange(c0, c1)[None, :] - X[j]
            gy = (H - 1 - np.arange(r0, r1))[:, None] - Y[j]
            along = gx * c + gy * s
            across = -gx * s + gy * c
            w = math.sqrt(2.0) * SIG
            ends = 0.5 * (erf((along - gap) / w) - erf((along - gap - L) / w))
            frac = np.clip((along - gap) / L, 0.0, 1.0)
            shape = (TAIL * np.exp(-across ** 2 / (2 * SIG ** 2)) * ends
                     * (1 - (1 - k) * frac))
            shape = shape + hh * np.exp(-(gx ** 2 + gy ** 2) / (2 * SIG ** 2))
            shape[shape < 1e-3 * TAIL] = 0.0
            add = float(strength) * g * shape * valid[j][r0:r1, c0:c1]
            frames[j][r0:r1, c0:c1] += add.astype(frames[j].dtype)

        for q in np.linspace(0.0, gap + L - 2, 5):
            out.append({"x0": float(X[0] + q * c), "y0": float(Y[0] + q * s),
                        "vx": float(vx), "vy": float(vy),
                        "ax": float(ax), "ay": float(ay)})
    return out
