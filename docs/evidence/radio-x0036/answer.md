```json
{"record": "recovery", "name": "Sliding wideband box (position-tolerant fluence)",
 "idea": "A wideband ON-only emission of 6,000 channels (about 17 kHz) whose position slides steadily across frequency over the whole ON cadence, as a chirped or Doppler-swept wideband emitter would, so that no channel is lit in more than a fraction of the 48 ON spectra. Signal: n = number of channels; W = 6000, span S = 24000. Draw lo0 uniformly in [1000, n-1000-S-W]. Draw a direction sign at random. Number the 48 ON spectra m = 0..47 in time order (ON looks sorted by tstart, then spectrum index within the look). Spectrum m has its box start at lo0 + round(S*m/47), or lo0 + S - round(S*m/47) for the reverse direction. In that spectrum only, multiply the raw power of channels [start, start+W) by (1+e), with e = 5 * 3e-4 * strength. The factor 5 equals 30000/W, so the total ON fluence matches x0003's flat 30,000-channel band at the same strength. OFF looks are untouched. Return the single union band [lo0, lo0+S+W) in MHz, 30,000 channels or about 0.084 MHz. Detector (blind): per look, average the 16 spectra. Clip each channel at 3x the median of its 32,768-channel block. For widths Wd in {32768, 65536}, take window sums at stride Wd/2, skipping 512 channels at each end. For each window, d = (mean ON sum - mean OFF sum) / (mean of all sums). Subtract the median of d over windows, divide by 1.4826 x MAD over windows to get z, and subtract sqrt(2 ln N) for N windows at that width so the noise maxima of the two widths match. Pool both widths, sort by score and report up to 1000 window centres. The hypothesis: x0003's detector, and so x0001's ripple, succeed because the statistic is a position-tolerant energy sum. Any ON-only excess whose energy lands inside one window is found, wherever it sits in each look or spectrum. The signal need not occupy the same channels in every ON look or even within a look, so a sliding band should be found at the same strength as a fixed one. A cadence test that requires one frequency (or one drift line) in all ON looks should miss it.",
 "assumption_broken": "That an emitter occupies the same channels, or one straight drift line, throughout the cadence, so that evidence accumulates per channel along a track. Here the lit channels change in every spectrum, and a wideband sweep shares no channel across the three ON looks.",
 "why_real": "A wideband emitter on a rotating or accelerating platform, or a deliberately swept or chirped beacon, moves in frequency by far more than its own per-channel width. Radar-like sweeps and spread-spectrum links with slow carrier agility produce this. The signal's only stable property is where its energy lands over the whole cadence, which a total-power ON-OFF band sum measures directly.",
 "prior_art": "Chirped and swept-frequency signals are standard in radar, and dedoppler searches cover narrow drifts. Wideband total-power SETI ideas exist (Messerschmitt 2012). The earlier look-hopping slab (x0030) is a close relative, but this signal is a continuous slide, not a jump between looks. I know of no ON-OFF band-fluence search of Breakthrough Listen fine-channel data for sweeping wideband emitters.",
 "strength_unit": "Strength 1 is a fractional power excess of 1.5e-3 (5 x 3e-4) in the 6,000 channels lit in a given spectrum. That equals a mean excess of 3e-4 of the noise floor spread over the 30,000-channel union band across all 48 ON spectra, the same fluence as x0003's strength 1."}
```

```python signal
import numpy as np

W = 6000
SPAN = 24000

def plant(looks, rng, strength):
    n = int(looks[0]["spectra"].shape[1])
    margin = 1000
    hi_lo = n - margin - SPAN - W
    lo0 = int(rng.integers(margin, max(margin + 1, hi_lo)))
    rev = bool(rng.integers(0, 2))
    e = 5.0 * 3e-4 * float(strength)
    on_idx = [j for j in range(len(looks)) if looks[j]["on"]]
    on_idx.sort(key=lambda j: looks[j]["tstart"])
    total = sum(looks[j]["spectra"].shape[0] for j in on_idx)
    denom = max(1, total - 1)
    m = 0
    for j in on_idx:
        s = looks[j]["spectra"]
        for t in range(s.shape[0]):
            off = int(round(SPAN * m / denom))
            if rev:
                off = SPAN - off
            st = lo0 + off
            s[t, st:st + W] *= np.float32(1.0 + e)
            m += 1
        looks[j]["spectra"] = s
    f0 = float(looks[0]["fch1"])
    fo = float(looks[0]["foff"])
    fa = f0 + fo * lo0
    fb = f0 + fo * (lo0 + SPAN + W)
    return [{"band": [float(min(fa, fb)), float(max(fa, fb))]}]
```

```python detector
import numpy as np

B = 32768
EDGE = 512
WIDTHS = (32768, 65536)

def _clipped_cumsum(look):
    p = np.asarray(look["spectra"], dtype=np.float64).mean(axis=0)
    p = np.nan_to_num(p, nan=0.0, posinf=0.0, neginf=0.0)
    n = p.shape[0]
    nb = n // B
    body = p[:nb * B]
    med = np.median(body.reshape(nb, B), axis=1)
    c = np.minimum(body, np.repeat(med, B) * 3.0)
    return np.concatenate([[0.0], np.cumsum(c)]), nb * B

def detect(looks):
    cums_on, cums_off = [], []
    nuse = None
    for lk in looks:
        cs, nu = _clipped_cumsum(lk)
        nuse = nu if nuse is None else min(nuse, nu)
        (cums_on if lk["on"] else cums_off).append(cs)
    if not cums_on or not cums_off or nuse is None:
        return []
    f0 = float(looks[0]["fch1"])
    fo = float(looks[0]["foff"])
    cands = []
    for Wd in WIDTHS:
        stride = Wd // 2
        starts = np.arange(EDGE, nuse - EDGE - Wd + 1, stride)
        if len(starts) < 8:
            continue
        on = np.mean([c[starts + Wd] - c[starts] for c in cums_on], axis=0)
        off = np.mean([c[starts + Wd] - c[starts] for c in cums_off], axis=0)
        d = (on - off) / (0.5 * (on + off) + 1e-30)
        d = d - np.median(d)
        mad = 1.4826 * np.median(np.abs(d)) + 1e-12
        z = d / mad - np.sqrt(2.0 * np.log(len(starts)))
        for i in range(len(starts)):
            cands.append((float(z[i]), f0 + fo * (starts[i] + Wd / 2.0)))
    cands.sort(key=lambda x: -x[0])
    return [{"frequency_mhz": float(f), "score": float(s)} for s, f in cands[:1000]]
```