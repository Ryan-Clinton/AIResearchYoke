```json
{"record": "recovery",
 "name": "along-track light behind the head: one-sided tail sum with an optional head",
 "idea": "WHY THE TWO SHARE A PROPERTY. x0016's ridge and x0017's smudge put most of each picture's light in a straight line 14-34 px long. The line starts at the orbit's place or a few px behind it, and points into the wedge between anti-sunward and anti-velocity. For an inbound Kreutz comet that wedge is within about 35 deg of the track, behind the head. x0016's detector sums each picture along a centred 30 px segment at f = 0, 0.5, 1 in that wedge, then stacks along the orbit family. Wherever its segment lands on an x0017 ridge it covers most of it. It loses some to x0017's shorter ridges (18 px), the fade to k, and the head-or-gap offset, so it needs strength 2.5-3 rather than 1.5. The project scores one map pixel a picture, so it collects only the brightest pixel of the line. The shared property is therefore not 'headless' or 'smudge'. It is that per-picture light lies along a short line anchored at the head and trailing it in the tail wedge, and only a within-picture line sum collects it. HYPOTHESIS: real faint Kreutz comets reported at 2.2-3.7 sigma have a head the hunters measure, plus a short faint tail behind it, below one-pixel noise. A one-sided line sum anchored at the head, with the head weighted extra, collects head plus tail. It reaches threshold in fewer pictures than the one-pixel stack, and finds headless ridges as a special case. NOMINAL ORBIT and FAMILY: parabola q=0.0055 AU, i=144, node=2, argument of perihelion=82 (ecliptic J2000), inbound, projected through the header WCS for the date. The lane is the median position angle of its points 460-1250 px from the Sun. Against distance rho it gives speed s(rho) px/picture, the turn(rho) of the velocity from sunward, and the sunward acceleration pull(rho). SIGNAL: three comets per block. For each, draw the head at the first picture at rho uniform 650-1100 px and position angle lane + uniform(-12,12) deg. The velocity direction is sunward rotated by turn(rho) + uniform(-6,6) deg, speed s(rho) x uniform(0.8,1.25), acceleration sunward of size pull(rho). It moves as x = x0 + v t + a t^2/2 (t in pictures). Keep drawing (up to 600) until the head, the tail's middle and 8 px past the tail's end are on valid pixels in all 16 pictures, and the path is at least 90 px from earlier comets. Otherwise use the draw with the most valid pictures; never raise. Tail direction: anti-sunward + f x (angle from anti-sunward to anti-velocity), f uniform 0-1, fixed through the block. Tail length L uniform 14-30 px. With probability 0.7 there is a head: a Gaussian point of sigma 1.2 px at the head, raw height 0.35 x strength x units. The tail then starts g px behind the head, g uniform 0-3. With probability 0.3 there is no head (nothing drawn there) and g is uniform 4-10. The tail is a straight segment from g to g+L along the tail direction. Its cross-section is a Gaussian of sigma 1.2 px, its ends are softened by the same blur (erf), and its raw height is 0.30 x strength x units at its start, falling linearly to k times that at its end, k uniform 0.4-1. Return five comets evenly spaced from the head (0) to g+L-2 px along the tail, all with the head's velocity and acceleration. DETECTOR: clip the maps at +-3 and resample them on a grid aligned with the lane (2.0 px along, 1.6 px across). Take out each grid pixel's mean over the block, and drop pixels with fewer than 6 valid pictures. Build seven per-picture channels. Six are ONE-SIDED tail sums: from the anchor (q=0) to q=14 or q=26 px in 2 px steps, at f = 0, 0.5, 1 between anti-sunward and anti-velocity. The seventh is the anchor pixel alone. Stack all channels over the 16 pictures along accelerating family paths (speed factors 0.70, 0.85, 1.0, 1.18, 1.40 on s(rho); direction offsets -9..9 deg in 3 deg steps; acceleration factor squared x pull), separately in the first and second halves of the block. For each trial, tail channel and head weight w in {0, 2}, form S = tail + w x point. Its variance is count_tail + (w^2 + 2w) count_point, because the anchor pixel is in both. Score = S/sqrt(var), normalised by the robust scatter in local blocks of cells. Subtract max(0, |half1 - half2| / sd - 1.5). Keep the best score per cell within 29 deg of the lane and 410-1250 px from the Sun. Take local maxima above 3 (window 21 x 15 cells), top 40. Report each at the anchor, at L/2 and at L along the tail, at the last picture, with the trial's velocity and acceleration and n=16.",
 "assumption_broken": "That a comet's light in one picture is collected by one map pixel at the orbit's place. The project's orbit and velocity stacks add one pixel a picture. A head at 1-1.5 sigma with a tail of comparable height per pixel trailing it puts most of its light where the stack never looks. x0016's and x0017's detectors share exactly one thing that explains their cross-recovery: a within-picture line sum in the tail wedge behind the predicted place.",
 "why_real": "Sungrazers in coronagraph pictures commonly show a short tail pointing away from the Sun. For inbound Kreutz comets the tail lies near the track behind the head, between the anti-sunward and anti-velocity directions as radiation pressure and orbital motion set it. Hunters' reports measure the head, so a comet reported at 2.2-3.7 sigma a picture may carry a tail too faint per pixel to notice. Summed over 15-25 px it carries as much light as the head, or more. Some small nuclei fade or disintegrate on the way in and keep the dust: these are x0016's headless ridges, here the 30% no-head case. It is not known how many reported faint Kreutz comets have such a tail at CCOR-1's scale. That is what the real-sky run would show. If none have, this detector reduces to the head-weighted point stack plus noise, and it should lose to production on the reference points.",
 "prior_art": "Close: matched filters for trailed sources (Veres et al. 2012; Nir, Zackay & Ofek 2018), shift-and-stack (Shao et al. 2014; Heinze et al. 2015), sungrazer dust-tail modelling (Sekanina 2000; Knight et al. 2010), and here x0015 (string along track), x0016 (centred headless ridge) and x0017 (centred smudge family). New here: the line is one-sided and anchored at the head, with an explicit head weight and the right covariance, so head-plus-tail comets are scored as one object.",
 "strength_unit": "Strength 1: a head whose raw height would read 0.35 sigma in the map (when present), and a tail whose raw height at its start would read 0.30 sigma a pixel, both before the running background takes any of it. Strengths 1-4 are a head of 0.35-1.4 sigma and a tail of 0.3-1.2 sigma a pixel over 14-30 px."}
```

```python signal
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
```

```python detector
import math
import numpy as np
from scipy import ndimage

MU = 0.01720209895 ** 2  # AU^3 / day^2
DU, DW = 2.0, 1.6
SPEEDS = (0.70, 0.85, 1.0, 1.18, 1.40)
TURNS = (-9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0)
TAILS = (0.0, 0.5, 1.0)          # anti-sunward (0) .. anti-velocity (1)
LENGTHS = (14.0, 26.0)           # one-sided, from the anchor backwards
STEPS = np.arange(0.0, 26.1, 2.0)
HEADW = (0.0, 2.0)               # extra weight on the anchor pixel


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


def _local(v, block, nb, ok):
    b = block[ok]
    x = v[ok].astype(np.float64)
    cnt = np.bincount(b, minlength=nb).astype(float)
    safe = np.maximum(cnt, 1.0)
    mean = np.bincount(b, x, nb) / safe
    sd = np.sqrt(np.maximum(np.bincount(b, x * x, nb) / safe - mean ** 2, 1e-12))
    for _ in range(2):
        m, s = mean[b], sd[b]
        z = np.minimum(np.maximum(x, m - 2.5 * s), m + 2.5 * s)
        mean = np.bincount(b, z, nb) / safe
        sd = np.sqrt(np.maximum(np.bincount(b, z * z, nb) / safe - mean ** 2, 1e-12))
    full = cnt >= 200
    if not full.any():
        return None
    typical = float(np.median(sd[full]))
    mean = np.where(full, mean, 0.0)
    sd = np.where(full, np.maximum(sd, 0.7 * typical), 1.3 * typical)
    return mean.astype(np.float32), np.maximum(sd, 1e-6).astype(np.float32)


def detect(view):
    maps = view["maps"]
    nf = len(maps)
    H, W = np.asarray(maps[0]).shape
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    dt = tau - tau.mean()
    lane, fr, fspeed, fturn, fpull = _family(view)
    o = (math.cos(lane), math.sin(lane))
    p = (-o[1], o[0])

    us = np.arange(340.0, 1262.0, DU)
    ws = np.arange(-640.0, 640.1, DW)
    nu, nw = len(us), len(ws)
    U, V = np.meshgrid(us, ws, indexing="ij")
    col = sx + U * o[0] + V * p[0]
    row = H - 1 - (sy + U * o[1] + V * p[1])
    inside = (col >= 1) & (col <= W - 2) & (row >= 1) & (row <= H - 2)
    ci = np.clip(np.rint(col), 0, W - 1).astype(np.int32)
    ri = np.clip(np.rint(row), 0, H - 1).astype(np.int32)

    Z = np.zeros((nf, nu * nw), np.float32)
    G = np.zeros((nf, nu * nw), np.float32)
    for j in range(nf):
        m = np.asarray(maps[j], np.float32)
        fin = np.isfinite(m)
        good = inside & fin[ri, ci]
        clean = np.where(fin, np.clip(m, -3.0, 3.0), 0.0).astype(np.float32)
        s = ndimage.map_coordinates(clean, [row, col], order=1, mode="constant")
        good[0, :] = good[-1, :] = False
        good[:, 0] = good[:, -1] = False
        Z[j] = np.where(good, s, 0.0).ravel()
        G[j] = good.ravel()
    cnt = G.sum(0)
    mean = Z.sum(0) / np.maximum(cnt, 1.0)
    Z -= mean[None, :] * G
    few = cnt < 6
    Z[:, few] = 0.0
    G[:, few] = 0.0

    rho = np.hypot(U, V)
    alpha = np.arctan2(V, U)
    turn = np.interp(rho, fr, fturn)

    nk, nl = len(TAILS), len(LENGTHS)
    NC = nk * nl + 1
    PT = NC - 1
    RZ = np.zeros((NC, nf, nu * nw), np.float32)
    RG = np.zeros((NC, nf, nu * nw), np.float32)
    RZ[PT] = Z
    RG[PT] = G
    for k, f in enumerate(TAILS):
        ang = alpha + f * turn
        ca, sa = np.cos(ang), np.sin(ang)
        for q in STEPS:
            iu = np.clip(np.rint((U + q * ca - us[0]) / DU), 0, nu - 1)
            iw = np.clip(np.rint((V + q * sa - ws[0]) / DW), 0, nw - 1)
            idx = (iu * nw + iw).astype(np.int64).ravel()
            for j in range(nf):
                z, g = Z[j].take(idx), G[j].take(idx)
                for l, L in enumerate(LENGTHS):
                    if q <= L + 0.1:
                        RZ[l * nk + k, j] += z
                        RG[l * nk + k, j] += g
    del Z, G
    edge = np.zeros((nu, nw), bool)
    edge[0, :] = edge[-1, :] = True
    edge[:, 0] = edge[:, -1] = True
    edge = edge.ravel()
    RZ[:, :, edge] = 0.0
    RG[:, :, edge] = 0.0

    use = ((np.abs(alpha) <= math.radians(29.0)) & (rho >= 410) & (rho <= 1250)
           & (cnt.reshape(nu, nw) >= 6))
    cells = np.nonzero(use.ravel())[0]
    if len(cells) < 1000:
        return []
    cu = U.ravel()[cells].astype(np.float32)
    cw = V.ravel()[cells].astype(np.float32)
    cr = rho.ravel()[cells]
    cal = alpha.ravel()[cells]
    cturn = turn.ravel()[cells]
    cspeed = np.interp(cr, fr, fspeed)
    cpull = np.interp(cr, fr, fpull)
    nbw = nw // 45 + 1
    iu0, iw0 = cells // nw, cells % nw
    block = (iu0 // 48) * nbw + iw0 // 45
    nb = int(block.max()) + 1

    first = np.arange(nf) < nf // 2
    best = np.full(len(cells), -np.inf, np.float32)
    which = np.zeros(len(cells), np.int32)
    trials = []

    for sp in SPEEDS:
        for tn in TURNS:
            ang = cal + math.pi + cturn + math.radians(tn)
            v = sp * cspeed
            vu = (v * np.cos(ang)).astype(np.float32)
            vw = (v * np.sin(ang)).astype(np.float32)
            a = sp * sp * cpull
            au = (-a * np.cos(cal)).astype(np.float32)
            aw = (-a * np.sin(cal)).astype(np.float32)
            sz = np.zeros((NC, 2, len(cells)), np.float32)
            sg = np.zeros((NC, 2, len(cells)), np.float32)
            for j in range(nf):
                d = np.float32(dt[j])
                h2 = np.float32(0.5 * dt[j] ** 2)
                iu = np.rint((cu + vu * d + au * h2 - us[0]) / DU).astype(np.int64)
                iw = np.rint((cw + vw * d + aw * h2 - ws[0]) / DW).astype(np.int64)
                np.clip(iu, 0, nu - 1, out=iu)
                np.clip(iw, 0, nw - 1, out=iw)
                idx = iu * nw + iw
                part = 0 if first[j] else 1
                for m in range(NC):
                    sz[m, part] += RZ[m, j].take(idx)
                    sg[m, part] += RG[m, j].take(idx)
            gp1, gp2 = sg[PT, 0], sg[PT, 1]
            for l in range(nl):
                ns = int(LENGTHS[l] // 2) + 1
                for k in range(nk):
                    m = l * nk + k
                    g1, g2 = sg[m, 0], sg[m, 1]
                    ok = ((g1 >= 0.35 * ns * (nf / 2.0)) & (g2 >= 0.35 * ns * (nf / 2.0))
                          & (g1 + g2 >= 0.6 * ns * nf))
                    if ok.sum() < 1000:
                        continue
                    for hw in HEADW:
                        s1 = sz[m, 0] + hw * sz[PT, 0]
                        s2 = sz[m, 1] + hw * sz[PT, 1]
                        v1 = np.maximum(g1 + (hw * hw + 2 * hw) * gp1, 1.0)
                        v2 = np.maximum(g2 + (hw * hw + 2 * hw) * gp2, 1.0)
                        t = (s1 + s2) / np.sqrt(v1 + v2)
                        diff = (s1 / np.sqrt(v1) - s2 / np.sqrt(v2)) / math.sqrt(2.0)
                        loc = _local(t, block, nb, ok)
                        if loc is None:
                            continue
                        mid, sd = loc[0][block], loc[1][block]
                        score = (t - mid) / sd
                        score = score - np.maximum(np.abs(diff) / sd - 1.5, 0.0)
                        number = len(trials)
                        trials.append((sp, tn, k, l, hw))
                        better = ok & (score > best)
                        best[better] = score[better]
                        which[better] = number

    if not trials:
        return []
    grid = np.full(nu * nw, -np.inf, np.float32)
    grid[cells] = best
    grid = grid.reshape(nu, nw)
    top = ndimage.maximum_filter(grid, size=(21, 15), mode="constant", cval=-np.inf)
    peak = ((grid == top) & (grid > 3.0)).ravel()[cells]
    order = np.nonzero(peak)[0]
    order = order[np.argsort(-best[order])][:40]

    out = []
    d = float(dt[-1])
    for c in order:
        sp, tn, k, l, hw = trials[which[c]]
        ang = cal[c] + math.pi + cturn[c] + math.radians(tn)
        v = sp * cspeed[c]
        a = sp * sp * cpull[c]
        vu, vw = v * math.cos(ang), v * math.sin(ang)
        au, aw = -a * math.cos(cal[c]), -a * math.sin(cal[c])
        pu = cu[c] + vu * d + 0.5 * au * d * d
        pw = cw[c] + vw * d + 0.5 * aw * d * d
        eu, ew = vu + au * d, vw + aw * d
        tail = cal[c] + TAILS[k] * cturn[c]
        ax, ay = au * o[0] + aw * p[0], au * o[1] + aw * p[1]
        size = math.hypot(ax, ay)
        if size > 0.99:
            ax, ay = ax * 0.99 / size, ay * 0.99 / size
        L = LENGTHS[l]
        for q, less in ((0.0, 0.0), (0.5 * L, 0.001), (L, 0.002)):
            qu, qw = pu + q * math.cos(tail), pw + q * math.sin(tail)
            det = {"x": float(sx + qu * o[0] + qw * p[0]),
                   "y": float(sy + qu * o[1] + qw * p[1]),
                   "frame": nf - 1, "score": float(best[c] - less),
                   "vx": float(eu * o[0] + ew * p[0]),
                   "vy": float(eu * o[1] + ew * p[1]),
                   "ax": float(ax), "ay": float(ay),
                   "n": int(min(max(nf, 2), 16))}
            if all(math.isfinite(z) for z in det.values()):
                out.append(det)
    return out
```