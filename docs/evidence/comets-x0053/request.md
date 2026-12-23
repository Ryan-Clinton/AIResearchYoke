# Finding the Kreutz comets the stacked search misses or sees late

You are one of the proposers of SungrazerYoke's research engine. The project hunts Kreutz sungrazing comets in
the GOES-19 CCOR-1 coronagraph's pictures, one every 15 minutes, and wants to see each comet before any other
hunter reports it. Its own search stacks significance maps along Kreutz orbits and along straight-line velocities.
Propose something real that it would miss, or find later, and how to find it.

## The data

A block is 16 consecutive CCOR-1 level-1B pictures (4 hours), full resolution, 1920 rows by 2048
columns, 0 where there is no data (the occulter, the corners; view["valid"] says where). Each picture has a significance map made by the
project's code: the picture less the median of the 16 before it, less a model of the stars, through a difference
of Gaussians (1.2 and 4.0 px), over its local noise, clipped at 5, NaN where it cannot be trusted. Kreutz comets
come in towards the Sun along a lane that moves with the season, at about 1 to 12 px a picture, speeding up, from
about 1250 px out to the occulter. The reported comets the search misses or sees late are points the size of the
blur that peak at 2.2 to 3.7 sigma a picture in the maps, many seen by hunters in only 2 or 3 pictures (18 December
2026, the 50 reports of the development weeks); comets under about 2 sigma are almost never reported. Stars drift across the field at about a pixel a picture. Coronal mass ejections, streamers, planets and stray
light are in the pictures too. Positions are in the report frame, as the Sungrazer Project measures them: x right, y down
from the top. In the arrays, column = x and row = 1919 - y (a FITS picture's first row is its bottom).

## Kinds of proposal

- "recovery": code that plants something and code that detects it. The engine plants it at strengths
  1.0 to 4.0 (in your units: make 10 roughly 'just detectable to a good detector')
  and runs SungrazerYoke's stacked search, its detection stage as production runs it: the orbit search over 4- and 8-frame windows (5.0) and the velocity search over 8-frame windows (7.5) in the Kreutz lane, on significance maps of full-resolution CCOR-1 frames and your detector, which knows nothing of what was planted. Your detector's threshold is
  set on the plain data in control arrangements (at most 0.08 of those runs over it), and its false rate is
  then measured on other control runs it was not set on. A gap is a strength where your detector finds at least
  50% and the project's method at most 20%, at the same false rate. It must
  show in: ccor1-autumn, ccor1-winter. Another model then writes its own version of your signal from your words
  alone (so write the idea precisely), and the gap counts only if your detector finds that version too; then
  your detector searches the real data, and what it finds is an exploratory lead. Your detector is also run, at its own threshold, on the project's own reference planting (what it most wants found) in ccor1-autumn, ccor1-winter: it must show a gap there too.
- "observation": code that measures one number on the plain data, nothing planted, for a property you think
  worth knowing; the result is that number in the true arrangement less its mean over the control arrangements,
  with an interval.
- "reasoning": no code: an argument, judged by a critic. It can be argued, never supported: to be supported it
  must become a computation the engine runs.
- "stream": window.py: a detector (detect(view), as detector.py) run picture by picture on the real sky over continuous weeks, its detections linked by the project's tracker and its alerts scored against the comets reported, beside the project's own search

All outcomes are kept, and later proposers read them. A detector that fires everywhere gets a high threshold and
finds nothing; a signal the project's method finds too shows no gap.

## The code

signal.py defines `plant(view, rng, strength)`. `view` is a dict: "frames", a list of 16 float32
arrays (1920, 2048), the raw pictures oldest first, 0 where there is no data; "valid", 16 boolean arrays saying
where there is; "maps", their 16 significance maps; "units", for each picture a
(30, 32) array: the raw amplitude, in blocks of 64 px, of a point shaped as the instrument's blur (a Gaussian of
sigma 1.2 px) that reads 1 sigma in that picture's map there; "unit_block", 64; "times", seconds from the first
picture; "sun", the Sun's centre (x, y); "geometry", each picture's FITS header as a dict (its WCS among it).
Change view["frames"] in place (the maps are made again from them by the project's code). `strength` is the peak
in sigma a picture. Return a list of 1-50 dicts {"x0", "y0", "vx", "vy", "ax", "ay"}: the comet's place at the
first picture and its motion in px a picture (and px a picture squared). At least 90% of what
you change in each picture must lie within 6 px of where a comet you return is IN THAT PICTURE: light elsewhere
along its path (a long tail, a streak, a trail left behind) counts as misplaced, and the planting is refused.
Something longer than that is returned as several comets spaced along it, each moving with it and each then scored
as a comet planted.

detector.py defines `detect(view)`: the same view (read-only, perhaps rearranged so no real path can be there),
returning up to 1000 dicts {"x", "y", "frame", "score", "vx", "vy", "n"}: where something is at picture `frame`
(0-15), higher more confident, its motion in px a 15 minutes (report frame; view["times"] shows where a picture is
missing) and how many pictures it rests on (2-16).
A detection lies on a planted comet when it is within 12 px of the comet's place at that picture.

An idea that recovers planted comets is then run on the real sky, picture by picture, over continuous weeks: the
same detect(view), given each time the 16 pictures ending at the newest one (nothing after it), with nothing kept
from one picture to the next. There the project's own tracker links its detections into alerts, which are scored
against the comets hunters reported. A detection without a finite "vx" and "vy" cannot be followed and is dropped,
and its strength there is read from the maps along its path over its last "n" pictures, so "score" only ranks your
detections. A path that bends may say so: "ax" and "ay", its steady acceleration in px per 15 minutes squared (report
frame, at most 1.0 in size), with "vx" and "vy" its motion at picture "frame"; it is then read along that curve.

numpy and scipy may be imported, nothing else. The code runs where it cannot start a thread or a process: scipy.fft starts a thread and fails there
("Resource temporarily unavailable", x0010 on 12 December 2026), so use numpy.fft for Fourier transforms.

Each call has 300 s of CPU and 3 GB. Imports allowed: bisect, collections, dataclasses, functools, heapq, itertools, math, numpy, scipy, statistics, typing. No files, no network, no state
kept between calls.

## What makes a good proposal

Aim at the comets hunters report. The real-sky test credits only an alert out before a hunter's report,
so a comet no one reports can win nothing there: x0017, x0021, x0027 and x0028 each recovered their own planted
comets (faint segments, rings, fragment trains) far better than the project's search, and on the real sky added no
comet first while adding false alerts (docs/results.md, 16-18 December 2026). Plant point-like comets as reports
show them unless you can say why real comets in these pictures have another shape (x0022 and x0037-x0039
planted soft comae and clouds; each gained on its own shape and none on the reference's point comets, 20-21 December 2026), and ask what makes the search
miss or delay a 2.5 to 3.5 sigma point: a short visit, a gap in the pictures, a path near the occulter, a threshold
it falls just under. Not the same stacking at another threshold. Something the project's search would not see, or would
see later: a comet that does not follow the orbit family, one whose brightness changes, one hidden by the
background or star model, a way to see a comet in fewer pictures. Say why it might be real. Your detector's false
alarms are also counted on the real sky, not only on the rearranged controls, so code that tells a rearranged block
from a real one gains nothing. Plant where Kreutz comets come: the project's velocity search looks only within 30
degrees of the lane (the orbit family's median position angle 460-1250 px from the Sun, through each picture's WCS;
it swings right round the Sun in a year) and from 460 px out, so a comet planted off the lane is missed there by
design and a gain on it would count for nothing: a trial planting any comet more than 30 degrees off the lane is
refused (research/rules.py; nearer the Sun than 460 px is allowed). On 5 December 2026 a curved-path idea won in
autumn only, because its comets sat 50 degrees off that season's lane. The check measures each comet's mean angle
over its 16 places against production's lane at the newest picture; your own estimate of the lane (one orbit, one
distance, the first picture) can differ from that by several degrees, more in winter, so keep comets within about
15 degrees of yours (13 December 2026: an independent version that allowed 20 put a comet at 31). Plant on every
block: if your own geometry finds no place for a comet, fall back to a simple inbound path along the lane rather
than raise, since one raise fails the whole hypothesis (an independent version of x0016 placed nothing on one winter
block and raised).

## Hypothesis 1: x0016_new, failed

```json
{
 "record": "recovery",
 "name": "headless comets: a moving ridge of dust with no head",
 "idea": "What is looked for: a comet with no condensation at the nucleus. Its only light is a narrow, straight, evenly bright ridge of dust BEHIND the place the orbit gives, moving rigidly with the comet. SIGNAL: three independent comets per block. Each follows a parabolic Kreutz orbit (ecliptic J2000: q uniform 0.0045-0.009 AU, i = 144 +- 1.5 deg, node = 2 + d with d normal of sigma 3 deg, argument of perihelion = 82 + 0.8 d +- 1 deg), inbound, projected to the pictures through the header's WCS for the date. The middle of the ridge is 560-1150 px from the Sun at the first picture, more than 430 px at the last, and within 20 deg of the lane's median position angle. Over the block the path is replaced by its quadratic fit in time. The ridge is a straight segment, length uniform 28-34 px. Its cross-section is a Gaussian of sigma 1.2 px, its brightness is constant along its length, and its ends are softened by the same 1.2 px blur. Its direction lies between the anti-sunward direction and the reverse of the projected velocity (the fraction between them uniform 0-1), as dust does, and is fixed through the block. The nucleus, 6-12 px sunward of the ridge's sunward end, gets no light at all. The ridge's raw height in each picture is 0.5 x strength x units (the raw amplitude of a 1.2 px point reading 1 sigma there), the same at every point of the ridge and in every picture. Return five comets per ridge, evenly spaced from 2 px inside one end to 2 px inside the other, all with the same velocity and acceleration. DETECTOR: clip the maps at +-3 and take out each pixel's mean over the block. Sum each picture along a 30 px segment at three angles between anti-sunward and anti-velocity. Then add those sums over all 16 pictures along accelerating paths close to the orbit family (5 speeds, 7 directions). Normalise by the scatter measured locally for each trial, and penalise candidates whose two halves in time disagree. Report each ridge at its middle and 10 px either side.",
 "assumption_broken": "That a comet is brightest at the place the orbit family predicts, and is a point there. The project scores one map pixel per picture along each path. Here the predicted place is dark, and the light is spread over about 30 px behind it, too faint at any one pixel to stack to the threshold. The project never adds light along the tail within a picture.",
 "why_real": "Visual hunters know diffuse or tail-only sungrazers: a faint short line that slides between pictures with no star-like head. Small Kreutz nuclei can break up or run out of gas while their dust carries on at nearly the orbital motion, spread by radiation pressure between the anti-sunward and the reverse-velocity directions. C/2011 W3 (Lovejoy) lost its head and kept its tail after perihelion. At CCOR-1's scale 30 px is roughly half a solar radius, short for a sungrazer's tail. How often faint INBOUND Kreutz comets look like this is not known, and is what the search on real data would explore. Expected gain: 30 px of ridge holds roughly 8-10 independent noise samples, so one picture gains up to about 3 in signal-to-noise over one pixel, before losses. This gain is separate from that of 16 pictures over 8, which is at most 1.4. The ridge also tolerates errors in along-track speed, so few trial paths are needed.",
 "prior_art": "Close in parts: matched filters for trailed asteroids and satellite streaks, shift-and-add or synthetic tracking (Shao et al. 2014; Heinze et al. 2015), and studies of sungrazer dust tails (Sekanina 2000; Knight et al. 2010). I know of no blind coronagraph search that stacks a co-moving, headless tail. In this project x0011 stacked separate point fragments following one orbit at different times, and x0012 planted dust left fixed in the pictures. This is continuous dust moving with the comet, at an angle to its path.",
 "strength_unit": "Strength 1 is a ridge whose raw height would read 0.5 sigma a picture in the map at each point along it, before the running background takes any of it away. Strengths 1.0-4.0 are therefore 0.5-2.0 sigma a picture. The unit is halved because the x0011 trains showed the project's search already finding 30% at 1 sigma in winter.",
 "kind": "new",
 "viewpoint": "an observer who has hunted comets in coronagraph pictures by eye",
 "assumption_key": "a comet is brightest at the place the orbit family predicts",
 "parents": [],
 "saw_register": true,
 "memory": "full",
 "proposer": "claude-opus-5-5",
 "cell": 3,
 "position": 3,
 "memory_sha": "df4933308f74c86e",
 "request_sha": "f4d82ee0ff5753e5"
}
```

Measured: - x0016_new [recovery, new, an observer who has hunted comets in coronagraph pictures by eye] headless comets: a moving ridge of dust with no head: breaks 'That a comet is brightest at the place the orbit family predicts, and is a point there. The project scores one map pixel per picture along each path. Here the predicted place is dark, and the light is spread over about 30 px behind it, too faint at any one pixel to stack to the threshold. The project never adds light along the tail within a picture.'. failed (at stage independent: plant: what it changed is not what it said: comet 0 lies 31 degrees from the Kreutz lane; production searches 30 either side of it, so plant inside it); gap [1.5, 2.0, 2.5]; ccor1-winter_gap [1.0]; false_rate {'ccor1-autumn': 'insufficient', 'ccor1-winter': 'insufficient'}; critic plausibility 2/5, prior art: close. By strength: 1.0: baseline 0.0, detector 0.3467, 1.5: baseline 0.02, detector 0.8267, 2.0: baseline 0.04, detector 0.9933, 2.5: baseline 0.1933, detector 1.0, 3.0: baseline 0.4467, detector 0.9933, 4.0: baseline 0.72, detector 0.9933

```python signal
import math
import numpy as np
from scipy.special import erf

MU = 0.01720209895 ** 2  # AU^3 / day^2
SIG = 1.2
GAIN = 0.5               # sigma a picture per unit of strength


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
    """Earth direction, sky axes in the ecliptic frame, and sky(rad) -> report px."""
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
    to_px = np.array([inv[0], -inv[1]])
    to_px = to_px * np.array([[flip, 1.0]])
    return e, west, north, to_px


def _orbit(sky, q, inc, node, peri, n=700):
    """Inbound parabola: px offsets from the Sun (report frame), time in pictures."""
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
    ub = int(view.get("unit_block", 64))
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    tau = tau - tau[0]
    sky = _sky(view)
    lane = _lane(sky)
    out, placed = [], []
    yy_all = np.arange(H)

    for trial in range(1500):
        if len(placed) >= 3:
            break
        relaxed = trial > 900
        d = float(rng.normal(0.0, 3.0))
        ox, oy, ot = _orbit(sky, float(rng.uniform(0.0045, 0.009)),
                            144.0 + float(rng.normal(0.0, 1.5)), 2.0 + d,
                            82.0 + 0.8 * d + float(rng.normal(0.0, 1.0)))
        rho = np.hypot(ox, oy)
        want = float(rng.uniform(560.0, 1150.0))
        low = int(np.argmin(rho))
        k = np.nonzero(rho[:low + 1] >= want)[0]
        if len(k) == 0:
            continue
        tt = ot[k[-1]] + tau
        if tt[-1] > ot[-1]:
            continue
        px, py = np.interp(tt, ot, ox), np.interp(tt, ot, oy)
        fx, fy = np.polyfit(tau, px, 2), np.polyfit(tau, py, 2)
        # (px, py) is the middle of the ridge; the dark nucleus runs ahead of it
        px, py = np.polyval(fx, tau), np.polyval(fy, tau)
        rr = np.hypot(px, py)
        if rr.min() < 430 or rr.max() > 1230:
            continue
        if np.abs(_wrap(np.arctan2(py, px) - lane)).max() > math.radians(20):
            continue
        tm = tau.mean()
        vx, vy = 2 * fx[0] * tm + fx[1], 2 * fy[0] * tm + fy[1]
        v = math.hypot(vx, vy)
        if not 1.0 <= v <= 14.0:
            continue
        mx, my = np.polyval(fx, tm), np.polyval(fy, tm)
        anti = math.atan2(my, mx)
        ang = anti + float(rng.uniform(0, 1)) * _wrap(math.atan2(-vy, -vx) - anti)
        c, s = math.cos(ang), math.sin(ang)
        L = float(rng.uniform(28.0, 34.0))
        X, Y = sx + px, sy + py
        good = 0
        for j in range(nf):
            ok = True
            for q in (-L / 2 - 4, 0.0, L / 2 + 4):
                col = int(round(X[j] + q * c))
                row = int(round(H - 1 - (Y[j] + q * s)))
                if not (12 <= col < W - 12 and 12 <= row < H - 12
                        and valid[j][row, col]):
                    ok = False
            good += ok
        if good < (nf - 4 if relaxed else nf):
            continue
        if any(np.hypot(X - a, Y - b).min() < (60 if relaxed else 90)
               for a, b in placed):
            continue
        placed.append((X, Y))

        half = int(L / 2 + 9)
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
            gy = (H - 1 - yy_all[r0:r1])[:, None] - Y[j]
            along = gx * c + gy * s
            across = -gx * s + gy * c
            w = math.sqrt(2.0) * SIG
            shape = (np.exp(-across ** 2 / (2 * SIG ** 2)) * 0.5
                     * (erf((along + L / 2) / w) - erf((along - L / 2) / w)))
            shape[shape < 1e-3] = 0.0
            add = GAIN * float(strength) * g * shape * valid[j][r0:r1, c0:c1]
            frames[j][r0:r1, c0:c1] += add.astype(frames[j].dtype)

        for q in np.linspace(-L / 2 + 2, L / 2 - 2, 5):
            out.append({"x0": float(X[0] + q * c), "y0": float(Y[0] + q * s),
                        "vx": float(fx[1]), "vy": float(fy[1]),
                        "ax": float(2 * fx[0]), "ay": float(2 * fy[0])})
    return out
```

```python detector
import math
import numpy as np
from scipy import ndimage

MU = 0.01720209895 ** 2  # AU^3 / day^2
DU, DW = 2.0, 1.6        # px, the grid along and across the lane
SPEEDS = (0.70, 0.85, 1.0, 1.18, 1.40)
TURNS = (-9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0)
TAILS = (0.0, 0.5, 1.0)  # from anti-sunward (0) to anti-velocity (1)
STEPS = np.arange(-15.0, 15.1, 3.0)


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
    """Lane angle; and, against distance from the Sun, speed, turn from sunward, pull."""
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
    """Centre and scale of v in each block, outliers held in."""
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
    # whatever stays at one place through the block is not a comet
    cnt = G.sum(0)
    mean = Z.sum(0) / np.maximum(cnt, 1.0)
    Z -= mean[None, :] * G
    few = cnt < 6
    Z[:, few] = 0.0
    G[:, few] = 0.0

    rho = np.hypot(U, V)
    alpha = np.arctan2(V, U)
    turn = np.interp(rho, fr, fturn)

    # light summed along the tail, in each picture
    RZ = np.zeros((len(TAILS), nf, nu * nw), np.float32)
    RG = np.zeros((len(TAILS), nf, nu * nw), np.float32)
    for k, f in enumerate(TAILS):
        ang = alpha + f * turn
        ca, sa = np.cos(ang), np.sin(ang)
        for q in STEPS:
            iu = np.clip(np.rint((U + q * ca - us[0]) / DU), 0, nu - 1)
            iw = np.clip(np.rint((V + q * sa - ws[0]) / DW), 0, nw - 1)
            idx = (iu * nw + iw).astype(np.int64).ravel()
            for j in range(nf):
                RZ[k, j] += Z[j].take(idx)
                RG[k, j] += G[j].take(idx)
    # the edge cells stand for "outside"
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

    ns = float(len(STEPS))
    first = np.arange(nf) < nf // 2
    need_half = 0.35 * ns * (nf / 2.0)
    need_all = 0.6 * ns * nf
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
            sz = np.zeros((len(TAILS), 2, len(cells)), np.float32)
            sg = np.zeros((len(TAILS), 2, len(cells)), np.float32)
            for j in range(nf):
                d = np.float32(dt[j])
                h2 = np.float32(0.5 * dt[j] ** 2)
                iu = np.rint((cu + vu * d + au * h2 - us[0]) / DU).astype(np.int64)
                iw = np.rint((cw + vw * d + aw * h2 - ws[0]) / DW).astype(np.int64)
                np.clip(iu, 0, nu - 1, out=iu)
                np.clip(iw, 0, nw - 1, out=iw)
                idx = iu * nw + iw
                part = 0 if first[j] else 1
                for k in range(len(TAILS)):
                    sz[k, part] += RZ[k, j].take(idx)
                    sg[k, part] += RG[k, j].take(idx)
            for k in range(len(TAILS)):
                number = len(trials)
                trials.append((sp, tn, k))
                g1, g2 = sg[k, 0], sg[k, 1]
                ok = (g1 >= need_half) & (g2 >= need_half) & (g1 + g2 >= need_all)
                if ok.sum() < 1000:
                    continue
                t = (sz[k, 0] + sz[k, 1]) / np.sqrt(np.maximum(g1 + g2, 1.0))
                diff = (sz[k, 0] / np.sqrt(np.maximum(g1, 1.0))
                        - sz[k, 1] / np.sqrt(np.maximum(g2, 1.0))) / math.sqrt(2.0)
                loc = _local(t, block, nb, ok)
                if loc is None:
                    continue
                mid, sd = loc[0][block], loc[1][block]
                score = (t - mid) / sd
                score = score - np.maximum(np.abs(diff) / sd - 1.5, 0.0)
                better = ok & (score > best)
                best[better] = score[better]
                which[better] = number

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
        sp, tn, k = trials[which[c]]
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
        for q, less in ((0.0, 0.0), (-10.0, 0.001), (10.0, 0.002)):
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


## Hypothesis 2: x0017_combine, gap, leads (exploratory)

```json
{
 "record": "recovery",
 "name": "trailing-dust smudges, head faint or absent",
 "idea": "Looks for faint Kreutz comets whose light is mostly a short, narrow ridge trailing the nucleus, with a weak head or none. It joins x0015 (string along the track, f=1) and x0016 (headless ridge between anti-sunward and anti-velocity) in one family: length 18-34 px, any angle between those two directions, head optional. NOMINAL ORBIT: parabola with q=0.0055 AU, i=144, node=2, argument of perihelion=82 (ecliptic J2000), inbound, projected through the header WCS for the date. The lane angle is the median position angle of its points 460-1250 px from the Sun. At each distance rho from the Sun it also gives a speed s(rho) in px a picture, the angle turn(rho) of its velocity from the sunward direction, and the sunward component pull(rho) of its acceleration. SIGNAL: three independent comets per block. For each, draw the ridge's sunward end at the first picture at rho uniform 650-1100 px and position angle lane + uniform(-12,12) deg. Its velocity points at the sunward direction rotated by turn(rho) + uniform(-6,6) deg, with speed s(rho) x uniform(0.8,1.25). Its acceleration is sunward, of size pull(rho). It moves rigidly along x = x0 + v t + a t^2/2, t in pictures. From that sunward end the ridge runs straight for a length uniform 18-34 px, in the direction anti-sunward + f x (angle from anti-sunward to anti-velocity), f uniform 0-1, fixed through the block. Its cross-section is a Gaussian of sigma 1.2 px and its ends are softened by the same blur. Its height falls linearly from 1 at the sunward end to k at the far end, k uniform 0.5-1. With probability 0.5 there is also a head: a sigma 1.2 px point at the sunward end, of height h x the ridge's, h uniform 0.3-1. With no head, nothing is drawn there, and the ridge starts g px (uniform 0-8) farther along its own direction. A ridge height of 1 means 0.5 x strength x units. Return five comets evenly spaced from the ridge's sunward end to 2 px inside its far end, all with the ridge's velocity and acceleration. PLACEMENT must never fail: keep drawing (up to 600 times) until the ridge is on valid pixels in all 16 pictures and at least 90 px from earlier ridges. If none qualifies, use the draw with the most valid pictures. DETECTOR: clip the maps at +-3, resample them on a grid aligned with the lane, and remove each pixel's mean over the block. In each picture, sum along segments of two lengths (18 and 30 px) at three angles (f = 0, 0.5, 1). Stack those sums over all 16 pictures along accelerating paths around the nominal orbit (5 speed factors 0.7-1.4, 7 direction offsets within 9 deg). Normalise by the local scatter of each trial, penalise disagreement between the two halves in time, and report each peak at its middle and at one point either side along the ridge.",
 "assumption_broken": "That a comet is a point, brightest at the place the orbit predicts, so that one map pixel a picture collects its light. Here the light is spread over 20-30 px behind that place, at an unknown angle, and the predicted place may be dark.",
 "why_real": "Small Kreutz nuclei crumble or stop producing on the way in, and their dust stays near them, spread between the anti-sunward and reverse-velocity directions. Visual hunters report diffuse, elongated or tail-only objects that slide between pictures. A real population is unlikely to separate cleanly into head-bright strings and headless ridges, so one detector should cover the whole range. How common this is among faint inbound comets is unknown. The real-sky search is what would explore it.",
 "prior_art": "Close in method: matched filters for trailed sources (Veres et al. 2012; Nir, Zackay & Ofek 2018), shift-and-stack (Shao et al. 2014; Heinze et al. 2015), sungrazer tail studies (Sekanina 2000), and x0015 and x0016 here. It is a line filter joined to a stack, so much of any gain comes from adding up more light per picture. I know of no blind coronagraph search of this kind.",
 "strength_unit": "Strength 1 is a ridge whose raw height at its sunward end would read 0.5 sigma a picture in the map, before the running background removes any. Strengths 1-4 are 0.5-2 sigma a picture, plus the head where there is one.",
 "kind": "combine",
 "viewpoint": "image processing",
 "assumption_key": "the background and star model take out everything that is not moving",
 "parents": [
  "x0015_new",
  "x0016_new"
 ],
 "saw_register": true,
 "memory": "full",
 "proposer": "claude-sonnet-5-5",
 "cell": 4,
 "position": 0,
 "memory_sha": "d733b9af29cfa1e1",
 "request_sha": "0c4668ddab831551"
}
```

Measured: - x0017_combine [recovery, combine, image processing] trailing-dust smudges, head faint or absent: breaks 'That a comet is a point, brightest at the place the orbit predicts, so that one map pixel a picture collects its light. Here the light is spread over 20-30 px behind that place, at an unknown angle, and the predicted place may be dark.'. gap, leads (exploratory); gap [1.5, 2.0, 2.5, 3.0]; ccor1-winter_gap [1.5]; false_rate {'ccor1-autumn': 'insufficient', 'ccor1-winter': 'insufficient'}; independent_gap {'ccor1-autumn': [1.5, 2.0, 2.5], 'ccor1-winter': [1.5]}. By strength: 1.0: baseline 0.0, detector 0.1733, 1.5: baseline 0.0, detector 0.72, 2.0: baseline 0.0, detector 0.8533, 2.5: baseline 0.12, detector 0.9467, 3.0: baseline 0.14, detector 0.9533, 4.0: baseline 0.52, detector 0.9867

```python signal
import math
import numpy as np
from scipy.special import erf

MU = 0.01720209895 ** 2  # AU^3 / day^2
SIG = 1.2
GAIN = 0.5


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
            L = float(rng.uniform(18, 34))
            X = sx + x0 + vx * tau + 0.5 * ax * tau ** 2
            Y = sy + y0 + vy * tau + 0.5 * ay * tau ** 2
            good = 0
            for j in range(nf):
                ok = True
                for q in (0.0, 0.5 * L, L + 8):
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
        k = float(rng.uniform(0.5, 1.0))
        head = float(rng.uniform(0.3, 1.0)) if rng.uniform() < 0.5 else 0.0
        gap = 0.0 if head > 0 else float(rng.uniform(0, 8))
        L_lit = L - gap if L - gap > 14 else 14.0

        half = int(gap + L_lit + 8)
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
            ends = 0.5 * (erf((along - gap) / w) - erf((along - gap - L_lit) / w))
            frac = np.clip((along - gap) / L_lit, 0.0, 1.0)
            shape = np.exp(-across ** 2 / (2 * SIG ** 2)) * ends * (1 - (1 - k) * frac)
            shape = shape + head * np.exp(-(gx ** 2 + gy ** 2) / (2 * SIG ** 2))
            shape[shape < 1e-3] = 0.0
            add = GAIN * float(strength) * g * shape * valid[j][r0:r1, c0:c1]
            frames[j][r0:r1, c0:c1] += add.astype(frames[j].dtype)

        for q in np.linspace(0.0, gap + L_lit - 2, 5):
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
DU, DW = 2.0, 1.6        # px, the grid along and across the lane
SPEEDS = (0.70, 0.85, 1.0, 1.18, 1.40)
TURNS = (-9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0)
TAILS = (0.0, 0.5, 1.0)          # from anti-sunward (0) to anti-velocity (1)
HALVES = (9.0, 15.0)             # half lengths of the two segments
OFFSET = (7.0, 10.0)             # side reports along each segment
STEPS = np.arange(-15.0, 15.1, 3.0)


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

    shapes = [(k, l) for l in range(len(HALVES)) for k in range(len(TAILS))]
    nk = len(TAILS)
    RZ = np.zeros((len(shapes), nf, nu * nw), np.float32)
    RG = np.zeros((len(shapes), nf, nu * nw), np.float32)
    for k, f in enumerate(TAILS):
        ang = alpha + f * turn
        ca, sa = np.cos(ang), np.sin(ang)
        for q in STEPS:
            iu = np.clip(np.rint((U + q * ca - us[0]) / DU), 0, nu - 1)
            iw = np.clip(np.rint((V + q * sa - ws[0]) / DW), 0, nw - 1)
            idx = (iu * nw + iw).astype(np.int64).ravel()
            for j in range(nf):
                z, g = Z[j].take(idx), G[j].take(idx)
                for l, half in enumerate(HALVES):
                    if abs(q) <= half + 0.1:
                        RZ[l * nk + k, j] += z
                        RG[l * nk + k, j] += g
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
            sz = np.zeros((len(shapes), 2, len(cells)), np.float32)
            sg = np.zeros((len(shapes), 2, len(cells)), np.float32)
            for j in range(nf):
                d = np.float32(dt[j])
                h2 = np.float32(0.5 * dt[j] ** 2)
                iu = np.rint((cu + vu * d + au * h2 - us[0]) / DU).astype(np.int64)
                iw = np.rint((cw + vw * d + aw * h2 - ws[0]) / DW).astype(np.int64)
                np.clip(iu, 0, nu - 1, out=iu)
                np.clip(iw, 0, nw - 1, out=iw)
                idx = iu * nw + iw
                part = 0 if first[j] else 1
                for m in range(len(shapes)):
                    sz[m, part] += RZ[m, j].take(idx)
                    sg[m, part] += RG[m, j].take(idx)
            for m, (k, l) in enumerate(shapes):
                number = len(trials)
                trials.append((sp, tn, k, l))
                ns = 2 * int(HALVES[l] // 3) + 1
                g1, g2 = sg[m, 0], sg[m, 1]
                ok = ((g1 >= 0.35 * ns * (nf / 2.0)) & (g2 >= 0.35 * ns * (nf / 2.0))
                      & (g1 + g2 >= 0.6 * ns * nf))
                if ok.sum() < 1000:
                    continue
                t = (sz[m, 0] + sz[m, 1]) / np.sqrt(np.maximum(g1 + g2, 1.0))
                diff = (sz[m, 0] / np.sqrt(np.maximum(g1, 1.0))
                        - sz[m, 1] / np.sqrt(np.maximum(g2, 1.0))) / math.sqrt(2.0)
                loc = _local(t, block, nb, ok)
                if loc is None:
                    continue
                mid, sd = loc[0][block], loc[1][block]
                score = (t - mid) / sd
                score = score - np.maximum(np.abs(diff) / sd - 1.5, 0.0)
                better = ok & (score > best)
                best[better] = score[better]
                which[better] = number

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
        sp, tn, k, l = trials[which[c]]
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
        for q, less in ((0.0, 0.0), (-OFFSET[l], 0.001), (OFFSET[l], 0.002)):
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


## This request (explain)

The detector of x0016_new finds the signal of x0017_combine at strengths ['2.5', '3.0'], where the project's baseline finds x0017_combine's signal in at most a fifth. Why do these share a property? Propose the hypothesis that explains it. Your hypothesis is linked to both.

## Your answer

First a JSON block:

```json
{"record": "recovery", "name": "a few words",
 "idea": "what it is, precisely enough for someone else to write the code from it",
 "assumption_broken": "which assumption of the project's method it breaks",
 "why_real": "why something might produce it", "prior_art": "what you know of that is close, or 'none known'",
 "strength_unit": "for a recovery: what strength 1 means"}
```

The "record" is exactly one word, one of: recovery, observation, reasoning, stream.

then, each whole: for a recovery, a ```python signal block and a ```python detector block; for an observation, a ```python measure block; for a stream, a ```python window block; for reasoning, the argument in plain text. The role's name goes on the fence line
itself, after `python`, for a recovery:

```python signal
...
```

```python detector
...
```


You have no tools here and cannot run code. Do not write tool calls or shell commands, and do not report test results: nothing you write is executed before your answer is read. You reply once, with no second turn, so this one reply must hold the complete answer.
