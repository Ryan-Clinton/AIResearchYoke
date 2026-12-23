This plants eight random-walking lines per block, following the description directly. The walk is kept on real clock time through the OFF looks, and sigma is measured on each spectrum before anything is added to it. I have not run the code.

```python signal
import numpy as np

N_LINES = 8
MIN_SEPARATION = 15000      # channels between starting centres
WALK_MARGIN = 1500          # extra room so that wandering keeps the separation
EDGE = 20000                # channels kept clear at either end
STEP_SD = 12.0              # channels per 18.25 s step
HALF_WIDTH = 4              # intrinsic width 8 channels: -4 .. +3
SIGMA_HALF_WINDOW = 2048
BAND_PAD = 64


def _starts(n_channels, rng):
    """Random starting centres, separated and clear of the ends."""
    lo = EDGE + WALK_MARGIN
    hi = n_channels - 1 - EDGE - WALK_MARGIN
    room = hi - lo
    if room <= 0:
        raise ValueError("slice too narrow for this signal")
    gap = MIN_SEPARATION + WALK_MARGIN
    count = min(N_LINES, 1 + int(room // gap))
    free = room - (count - 1) * gap
    offsets = np.sort(rng.uniform(0.0, free, size=count))
    return lo + offsets + gap * np.arange(count)


def _sigma(spectrum, centre):
    """Per-channel noise of one spectrum near a channel, from differences."""
    a = max(0, centre - SIGMA_HALF_WINDOW)
    b = min(spectrum.shape[0], centre + SIGMA_HALF_WINDOW + 1)
    d = np.diff(spectrum[a:b].astype(np.float64))
    d = d[np.isfinite(d)]
    if d.size == 0:
        return 0.0
    mad = np.median(np.abs(d - np.median(d)))
    return float(1.4826 * mad / np.sqrt(2.0))


def plant(looks, rng, strength):
    n_channels = min(look["spectra"].shape[1] for look in looks)
    t0 = min(float(look["tstart"]) for look in looks)

    # Step number of each look's first spectrum, in real clock time.
    first_k = [
        int(round((float(look["tstart"]) - t0) * 86400.0 / float(look["tsamp"])))
        for look in looks
    ]
    k_end = max(k + look["spectra"].shape[0] for k, look in zip(first_k, looks))

    # One unbiased walk per line, running on through the OFF looks.
    walks = []
    for start in _starts(n_channels, rng):
        steps = rng.normal(0.0, STEP_SD, size=k_end)
        walks.append(start + np.concatenate(([0.0], np.cumsum(steps))))

    touched = [[n_channels, -1] for _ in walks]

    for k0, look in zip(first_k, looks):
        if not look["on"]:
            continue
        original = look["spectra"]
        changed = np.array(original, dtype=np.float32, copy=True)
        for t in range(original.shape[0]):
            k = k0 + t
            for i, p in enumerate(walks):
                a, b = float(p[k]), float(p[k + 1])
                lo = int(round(min(a, b))) - HALF_WIDTH
                hi = int(round(max(a, b))) + HALF_WIDTH - 1
                lo = max(lo, 1000)
                hi = min(hi, n_channels - 1001)
                if hi < lo:
                    continue
                width = hi - lo + 1
                sigma = _sigma(original[t], (lo + hi) // 2)
                changed[t, lo:hi + 1] += np.float32(strength * sigma / width)
                touched[i][0] = min(touched[i][0], lo)
                touched[i][1] = max(touched[i][1], hi)
        look["spectra"] = changed

    fch1 = float(looks[0]["fch1"])
    foff = float(looks[0]["foff"])
    planted = []
    for lo, hi in touched:
        if hi < lo:
            continue
        f1 = fch1 + (lo - BAND_PAD) * foff
        f2 = fch1 + (hi + BAND_PAD) * foff
        planted.append({"band": [float(min(f1, f2)), float(max(f1, f2))]})
    return planted
```