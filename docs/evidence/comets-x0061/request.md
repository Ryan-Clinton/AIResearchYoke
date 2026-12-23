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
  set on the plain data in control arrangements (at most 0.04 of those runs over it), and its false rate is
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

## Hypothesis 1: x0022_explain, no gap in ccor1-winter

```json
{
 "record": "recovery",
 "name": "diffuse coma clouds: round extent below the DoG scale",
 "idea": "A faint Kreutz comet whose light is a round, diffuse cloud of about 9-12 px radius (a coma or a puff of dust released near the nucleus), not a point and not a line. Its centre follows the orbit family. Each map pixel holds well under 1 sigma, but the cloud covers 250-450 px. SIGNAL: up to three comets per block. Each follows a parabolic Kreutz orbit in ecliptic J2000: q uniform 0.0045-0.009 AU, i = 144 + N(0,1.5) deg, node = 2 + d with d ~ N(0,3) deg, argument of perihelion = 82 + 0.8 d + N(0,1) deg. It is projected through the first dated header's WCS and replaced over the 16 pictures by its quadratic fit in time. The cloud centre is 560-1150 px from the Sun at the first picture, stays more than 430 px out, and stays within 8 deg of the lane (the circular median position angle of the reference orbit over 460-1250 px) in every picture. Its speed is 1-14 px a picture. Clouds are at least 90 px apart (60 px after 900 trials). If none can be placed, plant one cloud on a fallback path: centre at 800 - 4 tau px from the Sun along the lane, moving sunward at 4 px a picture. The cloud's radius R is uniform 9-12 px and fixed through the block. The profile is (1 - (r/R)^2)^2 inside r < R and 0 outside, which is peaked, with an effective sigma of about 3 px. The raw peak in each picture is 0.4 x strength x units at the centre's block, zero where there is no data. The cloud has constant brightness and is rigid. Return 9 comets per cloud: the centre, plus 8 points at radius R - 4.5 px every 45 deg (random phase). All 9 share the velocity and acceleration, so every lit pixel is within 6 px of one of them. DETECTOR: clip each map to +-3 and smooth it with a Gaussian of sigma 3.5 px, normalised by the smoothed valid mask. Subsample by 2, take out each pixel's mean over the block, and divide by a local rms (33-cell box, floored at 0.7 of the median). Keep cells in the lane sector (within 29 deg of the lane, 410-1250 px from the Sun). Shift-and-stack 8-picture windows (0-7, 4-11, 8-15) along constant velocities: 13 directions (6 deg steps, within +-36 deg of straight sunward along the lane) and 9 speeds (2-11.6 px a picture). Normalise each trial by its robust scatter over the sector and penalise disagreement between the two halves of the window. Report local maxima above 3 at the window's last picture with the trial's velocity.",
 "assumption_broken": "That the comet's light is concentrated at the predicted place at the scale of the DoG (1.2 and 4.0 px), so that reading one map pixel per picture along a path gathers it. A round cloud of 9-12 px radius is at most 0.5 sigma in each map pixel and mostly sits at the DoG's long scale. The project's stack reads about one beam (about 2.4 px) of it and gains nothing from the other 100+ px. The stack also needs a velocity-lane trial near the cloud's centre, which is not helped by its width.",
 "why_real": "Why the two earlier signals share the effect: in both, the light of one comet lies on many map pixels, each far below the noise. Summing over that area in one picture gains about sqrt(area/beam) before any stacking over time, whatever the shape. x0016's detector sums 30 px along a segment, which collects x0015's 20 px string too, while the project reads one pixel. A segment is a special case of extent, so the property that explains the overlap is spatial extent, not linearity or orientation. If that is right, a round cloud, which has no preferred direction (so no tail angle or track guess is needed), should show the same gain with a matched smoother, and one aperture sum should gather it from every direction. Sungrazers do show diffuse comae and puffs of dust. Small Kreutz fragments that break up shed clouds of debris that stay near the nucleus for hours. Near the Sun the sublimation of dust and grains brightens the coma sharply. A round extended source is also what a hunter picks up as a faint fuzzy patch that moves, with no head.",
 "prior_art": "Matched-filter detection of extended sources, aperture photometry, and synthetic tracking (Shao 2014, Heinze 2015). SOHO/LASCO hunters report diffuse Kreutz comets by eye. I know of no blind CCOR-1 stack that matches the aperture to a round cloud.",
 "strength_unit": "Strength 1: the cloud's raw peak is 0.4 times the raw amplitude of a 1.2 px point that reads 1 sigma at that place. The map value at the cloud's centre is then about 0.25-0.4 sigma, a little lower than the raw ratio because the 4 px DoG removes part of a 3 px cloud. Strengths 1.0-4.0 are therefore about 0.3-1.6 sigma at the peak, over a patch of a few hundred pixels.",
 "kind": "explain",
 "viewpoint": "statistics of faint signals",
 "assumption_key": "a comet moves in a straight line at a steady speed over a window",
 "parents": [
  "x0016_new",
  "x0015_new"
 ],
 "saw_register": false,
 "memory": "parents",
 "proposer": "claude-sonnet-5-5",
 "cell": 5,
 "position": 1,
 "cell_shown": [
  "x0021_explain"
 ],
 "memory_sha": null,
 "question": "explain:x0016_new:x0015_new",
 "trigger": {
  "cross": {
   "1.0": {
    "baseline": 0.0,
    "detector": 0.0
   },
   "1.5": {
    "baseline": 0.0,
    "detector": 0.6667
   },
   "2.0": {
    "baseline": 0.6667,
    "detector": 0.6667
   },
   "2.5": {
    "baseline": 1.0,
    "detector": 0.6667
   },
   "3.0": {
    "baseline": 1.0,
    "detector": 1.0
   },
   "4.0": {
    "baseline": 1.0,
    "detector": 0.8889
   }
  },
  "own": {
   "1.0": {
    "baseline": 0.0,
    "detector": 0.1,
    "items": 30
   },
   "1.5": {
    "baseline": 0.0667,
    "detector": 0.9,
    "items": 30
   },
   "2.0": {
    "baseline": 0.5333,
    "detector": 1.0,
    "items": 30
   },
   "2.5": {
    "baseline": 1.0,
    "detector": 1.0,
    "items": 30
   },
   "3.0": {
    "baseline": 1.0,
    "detector": 1.0,
    "items": 30
   },
   "4.0": {
    "baseline": 1.0,
    "detector": 0.9667,
    "items": 30
   }
  }
 },
 "request_sha": "7dfd9b16b8042e73"
}
```

Measured: - x0022_explain [recovery, explain, statistics of faint signals] diffuse coma clouds: round extent below the DoG scale: breaks 'That the comet's light is concentrated at the predicted place at the scale of the DoG (1.2 and 4.0 px), so that reading one map pixel per picture along a path gathers it. A round cloud of 9-12 px radius is at most 0.5 sigma in each map pixel and mostly sits at the DoG's long scale. The project's stack reads about one beam (about 2.4 px) of it and gains nothing from the other 100+ px. The stack also needs a velocity-lane trial near the cloud's centre, which is not helped by its width.'. no gap in ccor1-winter; gap [2.0, 2.5, 3.0, 4.0]; ccor1-winter_gap []; false_rate {'ccor1-autumn': 'insufficient', 'ccor1-winter': 'insufficient'}. By strength: 1.0: baseline 0.0, detector 0.0, 1.5: baseline 0.0, detector 0.1, 2.0: baseline 0.0333, detector 0.6667, 2.5: baseline 0.0, detector 0.9333, 3.0: baseline 0.1, detector 0.9667, 4.0: baseline 0.2, detector 1.0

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
    ub = int(view.get("unit_block", 64))
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    tau = tau - tau[0]
    try:
        sky = _sky(view)
        lane = _lane(sky)
    except Exception:
        sky, lane = None, math.pi / 2
    out, placed = [], []

    def paint(X, Y, R):
        half = int(R) + 2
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
            r2 = (gx ** 2 + gy ** 2) / (R * R)
            shape = np.where(r2 < 1.0, (1.0 - r2) ** 2, 0.0)
            shape[shape < 1e-3] = 0.0
            add = 0.4 * float(strength) * g * shape * valid[j][r0:r1, c0:c1]
            frames[j][r0:r1, c0:c1] += add.astype(frames[j].dtype)

    def emit(X, Y, fx, fy, R):
        ph = float(rng.uniform(0, math.pi / 4))
        rr = R - 4.5
        offs = [(0.0, 0.0)] + [(rr * math.cos(ph + k * math.pi / 4),
                                rr * math.sin(ph + k * math.pi / 4)) for k in range(8)]
        for ox, oy in offs:
            out.append({"x0": float(X[0] + ox), "y0": float(Y[0] + oy),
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
            px, py = np.polyval(fx, tau), np.polyval(fy, tau)
            rr_ = np.hypot(px, py)
            if rr_.min() < 430 or rr_.max() > 1230:
                continue
            if np.abs(_wrap(np.arctan2(py, px) - lane)).max() > math.radians(8):
                continue
            tm = tau.mean()
            v = math.hypot(2 * fx[0] * tm + fx[1], 2 * fy[0] * tm + fy[1])
            if not 1.0 <= v <= 14.0:
                continue
            R = float(rng.uniform(9.0, 12.0))
            X, Y = sx + px, sy + py
            good = 0
            for j in range(nf):
                ok = True
                for qx, qy in ((0, 0), (R, 0), (-R, 0), (0, R), (0, -R)):
                    col = int(round(X[j] + qx))
                    row = int(round(H - 1 - (Y[j] + qy)))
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
            paint(X, Y, R)
            emit(X, Y, fx, fy, R)

    if not out:
        c, s = math.cos(lane), math.sin(lane)
        fx = np.array([0.0, -4.0 * c, 800.0 * c])
        fy = np.array([0.0, -4.0 * s, 800.0 * s])
        X = sx + np.polyval(fx, tau)
        Y = sy + np.polyval(fy, tau)
        R = 10.0
        paint(X, Y, R)
        emit(X, Y, fx, fy, R)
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


OFFS = np.radians(np.arange(-36.0, 36.1, 6.0))
SPEEDS = (2.0, 2.5, 3.1, 3.9, 4.8, 6.0, 7.5, 9.3, 11.6)
WINDOWS = ((0, 7), (4, 11), (8, 15))


def detect(view):
    maps = view["maps"]
    nf = len(maps)
    H, W = np.asarray(maps[0]).shape
    sx, sy = [float(v) for v in np.ravel(view["sun"])[:2]]
    tau = np.asarray(view["times"], float) / 900.0
    try:
        lane = _lane(_sky(view))
    except Exception:
        return []
    nr, nc = (H + 1) // 2, (W + 1) // 2

    Z = np.zeros((nf, nr, nc), np.float32)
    OK = np.zeros((nf, nr, nc), bool)
    for j in range(nf):
        m = np.asarray(maps[j], np.float32)
        fin = np.isfinite(m)
        val = np.where(fin, np.clip(m, -3.0, 3.0), 0.0).astype(np.float32)
        s = ndimage.gaussian_filter(val, 3.5, mode="constant")[::2, ::2]
        sw = ndimage.gaussian_filter(fin.astype(np.float32), 3.5,
                                     mode="constant")[::2, ::2]
        ok = sw > 0.7
        Z[j] = np.where(ok, s / np.maximum(sw, 0.7), 0.0)
        OK[j] = ok

    rr = 2.0 * np.arange(nr)
    cc = 2.0 * np.arange(nc)
    dx = cc[None, :] - sx
    dy = (H - 1 - rr)[:, None] - sy
    rho = np.hypot(dx, dy)
    da = _wrap(np.arctan2(dy, dx) - lane)
    mask = (np.abs(da) < math.radians(29.0)) & (rho >= 410) & (rho <= 1250)
    mask[:4, :] = mask[-4:, :] = False
    mask[:, :4] = mask[:, -4:] = False
    if mask.sum() < 1000:
        return []
    midx = np.flatnonzero(mask.ravel())[::7]

    OKf = OK.astype(np.float32)
    cnt = OKf.sum(0)
    mean = (Z * OKf).sum(0) / np.maximum(cnt, 1.0)
    Z = (Z - mean[None]) * OKf
    for j in range(nf):
        z = Z[j]
        okf = OKf[j]
        loc = np.sqrt(ndimage.uniform_filter(z * z, 33, mode="nearest")
                      / np.maximum(ndimage.uniform_filter(okf, 33, mode="nearest"), 0.3))
        sel = mask & OK[j]
        ref = float(np.median(loc[sel])) if sel.any() else 1.0
        loc = np.maximum(loc, 0.7 * max(ref, 1e-3))
        Z[j] = np.clip(z / loc, -6.0, 6.0) * okf

    trials = []
    for o in OFFS:
        a = lane + math.pi + o
        for sp in SPEEDS:
            trials.append((sp * math.cos(a), sp * math.sin(a)))

    out = []
    for f0, f1 in WINDOWS:
        if f1 >= nf:
            continue
        idx = list(range(f0, f1 + 1))
        n = len(idx)
        half = n // 2
        dts = tau[idx] - tau[f1]
        best = np.full((nr, nc), -np.inf, np.float32)
        which = np.zeros((nr, nc), np.int16)
        for ti, (vx, vy) in enumerate(trials):
            S1 = np.zeros((nr, nc), np.float32)
            S2 = np.zeros((nr, nc), np.float32)
            N1 = np.zeros((nr, nc), np.float32)
            N2 = np.zeros((nr, nc), np.float32)
            for k, j in enumerate(idx):
                dc = int(round(vx * dts[k] / 2.0))
                dr = int(round(-vy * dts[k] / 2.0))
                zs = np.roll(Z[j], (-dr, -dc), (0, 1))
                os_ = np.roll(OKf[j], (-dr, -dc), (0, 1))
                if k < half:
                    S1 += zs
                    N1 += os_
                else:
                    S2 += zs
                    N2 += os_
            N = N1 + N2
            good = mask & (N >= 0.75 * n) & (N1 >= 2) & (N2 >= 2)
            t = (S1 + S2) / np.sqrt(np.maximum(N, 1.0))
            d = (S1 / np.sqrt(np.maximum(N1, 1.0))
                 - S2 / np.sqrt(np.maximum(N2, 1.0))) / math.sqrt(2.0)
            tf = t.ravel()[midx]
            med = float(np.median(tf))
            sd = max(1.4826 * float(np.median(np.abs(tf - med))), 0.3)
            sc = (t - med) / sd - np.maximum(np.abs(d) / sd - 1.5, 0.0)
            sc = np.where(good, sc, -np.inf).astype(np.float32)
            up = sc > best
            best[up] = sc[up]
            which[up] = ti
        top = ndimage.maximum_filter(best, size=15, mode="constant", cval=-np.inf)
        peak = (best == top) & (best > 3.0)
        ii, kk = np.nonzero(peak)
        order = np.argsort(-best[ii, kk])[:60]
        for q in order:
            i, k = int(ii[q]), int(kk[q])
            vx, vy = trials[int(which[i, k])]
            det = {"x": float(2 * k), "y": float(H - 1 - 2 * i),
                   "frame": int(f1), "score": float(best[i, k]),
                   "vx": float(vx), "vy": float(vy), "n": int(min(max(n, 2), 16))}
            if all(math.isfinite(v) for v in det.values()):
                out.append(det)
    out.sort(key=lambda d: -d["score"])
    return out[:1000]
```


## This request (revisit)

Hypothesis 1 failed or showed no gap. Say why, from its numbers, and propose what it should have been, or the idea it points to instead.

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
