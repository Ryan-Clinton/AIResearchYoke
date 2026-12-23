```json
{"record": "recovery",
 "name": "duration-matched Kreutz-family stack over the whole block",
 "idea": "Faint point comets on Kreutz orbits whose light is spread over more pictures than the project's windows hold (4 for the orbit search, 8 for the velocity search). They are detected with a stack along the orbit family's own curved, accelerating tracks over any contiguous run of 3, 4, 6, 8, 12 or 16 pictures, with the window length matched to how long the comet is visible.\n\nSIGNAL: up to three point comets per block.\n- Orbit: parabolic Kreutz orbit in ecliptic J2000. q uniform 0.0045-0.009 AU. i = 144 + N(0,1.5) deg. node = 2 + d, with d ~ N(0,3) deg. Argument of perihelion = 82 + 0.8 d + N(0,1) deg.\n- Projection: through the first dated header's WCS, with the same projection code as x0022. The positions over the block (tau = times/900, from the first picture) are replaced by their quadratic fit in tau.\n- Placement: 480-1150 px from the Sun at the first picture. Every place 330-1230 px from the Sun. Every place within 10 deg of the lane, the circular median position angle of the reference orbit (q 0.0055, i 144, node 2, peri 82) over 460-1250 px. Mean speed 1-14 px a picture.\n- Validity: the centre pixel must be valid and at least 8 px inside the array in at least 15 of 16 pictures (12 after 900 trials). Comets at least 60 px apart (40 after 900 trials).\n- Shape: each picture gets a Gaussian of sigma 1.2 px, truncated at r = 5 px, multiplied by valid. Its raw peak is strength * b_j * units[j] at the comet's 64-px block.\n- Brightness: b_j = (rho_j / min_j rho_j)^(-beta), with beta uniform 0-3. So the picture nearest the Sun reads `strength` sigma and earlier ones read typically 0.6-1.0 of it.\n- Fallback if nothing can be placed: one comet starting 750 px out along the lane, moving sunward at 3 px a picture, b = 1.\n- Return one dict per comet: x0, y0, vx, vy, ax, ay from the quadratic fit.\n\nDETECTOR:\n- Map preparation: clip each map to +-4 (NaN set to 0). Smooth with a Gaussian of sigma 0.8 px, normalised by the smoothed finite mask; pixels with mask weight <= 0.6 are invalid. Subtract each pixel's mean over the valid pictures (only where it has at least 8). Divide each picture by its robust scatter over the search sector, then clip to +-5.\n- Search sector: end cells on a 2-px grid within 25 deg of the lane and 150-1250 px from the Sun. The inner limit is inside the occulter, so a comet that has already gone behind it is still searched.\n- Family field: from 25 family orbits (q in 0.0045..0.009, d in -5..5), take the median radial and tangential sky velocity and acceleration as functions of distance from the Sun, in 10-px bins. Each end cell gets a predicted velocity v and acceleration a at the newest picture.\n- Trials: track p(t) = p_end + v' dt + a' dt^2/2, with dt = tau_j - tau_last. v' = v(1+alpha) + n*beta and a' = a(1+alpha)^2. n is the unit vector perpendicular to v. alpha = k*2/(|v|*span), clipped to +-0.45, for k = -9..9. beta = m*2/span for m = -4..4. span is the block length in pictures. So the trial steps are 2 px at the far end of the block.\n- Window scores: read the prepared map at the rounded track pixel in each picture. For every run of L = 3, 4, 6, 8, 12, 16 consecutive pictures, score = sum / sqrt(number valid). A run needs at least max(2, ceil(0.75 L)) valid pictures and at least max(2, ceil(0.4 L)) pictures reading >= 1.\n- Normalisation: for each trial and L, normalise by the median and robust scatter of the run ending at the newest picture over a 1-in-5 sample of cells. Subtract 0.15 ln(number of run placements).\n- Output: take the maximum over L, run placement and trial. Report local maxima above 3 on the cell grid (7-cell window). Each gives the track's place, velocity and acceleration at the run's last picture, with n = L.",
 "assumption_broken": "That a comet's evidence lies within 4 (orbit search, 5.0) or 8 (velocity search, 7.5) consecutive pictures. Those thresholds set a floor of about 2.5 and 2.65 sigma a picture for a steady comet. A 2.2-2.4 sigma comet, the faint end of the reports the search misses, stacks to 4.4-4.8 over 4 pictures and 6.2-6.8 over 8, just under both thresholds. Over 16 pictures along its curved, accelerating family track it stacks to 8.8-9.6. A straight 8-picture velocity trial cannot simply be lengthened to 16, because Kreutz comets in the lane speed up by 5-15 px over 4 hours. The reverse case also costs the search: a comet visible in only 3 pictures is diluted by the empty 4th picture of a 4-picture window.",
 "why_real": "Diagnosis of x0022 from its numbers. In autumn its detector reached 0.67-1.0 at strengths 2.0-4.0 against a baseline of 0-0.2. In winter there was no gap, and the false rate was 'insufficient' in both seasons. The independent version of its signal was found by the project's search at 2.0 (0.67) and 2.5 (1.0), so the 'extent below the DoG scale' premise did not survive re-implementation. A cloud with an effective sigma of about 3 px still sits largely in the DoG's 1.2/4.0 passband. Its 3.5-px smoother and 33-cell local rms add up any extended residual, so where the lane crosses structured corona or stray light, which I take to be winter, its threshold rises and the gain disappears. This last point is an inference, not measured. Gaining on a cloud shape also gives nothing on point comets (x0022, x0037-x0039). The loss for point comets is in time, not space.\n\nWhy the target is real. The reports the search misses peak at 2.2-3.7 sigma a picture and hunters see many of them in only 2-3 pictures. A comet seen by eye in 2-3 pictures has almost always been in the field longer: it came in from about 1250 px at 1-5 px a picture and spent hours below the eye's limit. In significance units it changes only slowly, because its brightening (about r^-2 to r^-4) is largely cancelled by the rising K-corona photon noise towards the Sun (about rho^-1.3). So a block usually holds 8-16 pictures at 0.6-1.0 of its peak. Stacking all of them along the orbit family is the matched filter for this case, and it fires hours before the 2-3 pictures a hunter needs. The short runs (L = 3, 4) keep the case where the comet appears in only a few pictures before going behind the occulter, where a 4-picture window loses sqrt(4/3). Inbound-only, accelerating tracks also reject outbound CMEs, static streamers (removed by the per-pixel mean) and most star drift.",
 "prior_art": "Synthetic tracking and shift-and-stack along orbit families (Shao et al. 2014, Heinze et al. 2015, KBMOD; Whidden et al. 2019). Variable-duration matched filtering: the scan statistic and duration-searched transit detection such as BLS (Kovacs et al. 2002). LASCO Kreutz photometry (Biesecker et al. 2002; Knight et al. 2010) for the brightening law. I know of no CCOR-1 search that matches the window length to the visible duration along the Kreutz family.",
 "strength_unit": "Strength 1 is a point (Gaussian, sigma 1.2 px) whose peak reads 1 sigma in the significance map in the picture where the comet is nearest the Sun. Earlier pictures read (rho/rho_min)^-beta of that, with beta uniform 0-3, typically 0.6-1.0. A steady 2.0-strength comet stacks to about 8 over 16 pictures, against 4.0 for the 4-picture orbit search and 5.7 for the 8-picture velocity search. I expect the gap at about 1.5-2.0, with 2.0-2.5 corresponding to the faint end of reported missed comets."}
```

**Why x0022 failed, and what this changes.**

x0022's gain came from adding up area. Extended coronal structure also occupies area, and so did the independent re-implementation's clouds, which the project's DoG already sees at 2.0 and above. The point comets the reference plants gain nothing from area.

What the project's search actually leaves on the table for a point comet is time. Its 4- and 8-picture windows with fixed thresholds of 5.0 and 7.5 stop short of a steady 2.2-2.4 sigma comet. Along the Kreutz family, 16 pictures carry about twice the signal of 4 and about 1.4 times that of 8.

The detector below stacks along family-predicted accelerating tracks. It matches the window length to the visible duration (3 to 16 pictures), so it covers both:
- the long, faint approach, which gives an earlier alert;
- the short visit just before the occulter.

```python signal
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
```

```python detector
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
```