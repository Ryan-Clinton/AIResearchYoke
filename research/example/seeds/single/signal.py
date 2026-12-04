def plant(view, rng, strength):
    r = view["readings"]
    e, x = int(rng.integers(0, r.shape[0])), int(rng.integers(25, r.shape[1] - 25))
    r[e, x] += strength
    return [{"x": x, "v": 0}]
