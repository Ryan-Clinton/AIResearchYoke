This is `signal.py`, written from the description alone; it has not been run. It numbers the ON spectra in time order and lights one 6,000-channel box in each. The box start moves by 24,000 channels in total, up or down at random. The OFF looks are untouched.

```python signal
import numpy as np

W = 6000            # channels lit in any one spectrum
S = 24000           # total slide of the box start over the ON cadence
EDGE = 1000         # channels kept clear at each end of the slice
UNIT = 5 * 3e-4     # fractional excess in the lit channels at strength 1


def plant(looks, rng, strength):
    on_looks = sorted((lk for lk in looks if lk["on"]),
                      key=lambda lk: lk["tstart"])
    if not on_looks:
        raise ValueError("no ON looks to plant in")

    n = min(lk["spectra"].shape[1] for lk in looks)
    highest = n - EDGE - S - W
    if highest < EDGE:
        raise ValueError("slice too narrow for the sliding box")

    lo0 = int(rng.integers(EDGE, highest + 1))
    upward = bool(rng.integers(0, 2))
    gain = np.float32(1.0 + UNIT * float(strength))

    total = sum(lk["spectra"].shape[0] for lk in on_looks)  # 48
    last = max(total - 1, 1)

    m = 0
    for lk in on_looks:
        spectra = np.array(lk["spectra"], dtype=np.float32, copy=True)
        for t in range(spectra.shape[0]):
            shift = int(round(S * m / last))
            start = lo0 + shift if upward else lo0 + S - shift
            spectra[t, start:start + W] *= gain
            m += 1
        lk["spectra"] = spectra

    ref = on_looks[0]
    f_a = float(ref["fch1"]) + float(ref["foff"]) * lo0
    f_b = float(ref["fch1"]) + float(ref["foff"]) * (lo0 + S + W)
    return [{"band": [min(f_a, f_b), max(f_a, f_b)]}]
```