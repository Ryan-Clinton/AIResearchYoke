import math


def plant(view, rng, strength):
    readings = view["readings"]
    epochs, sensors = readings.shape
    each = strength / math.sqrt(epochs)
    said = []
    for part in range(5):
        step = int(rng.choice([-3, -2, -1, 0, 1, 2, 3]))
        start = int(rng.uniform(55 + 90 * part, 95 + 90 * part))
        for k in range(epochs):
            readings[k, start + step * k] = readings[k, start + step * k] + each
        said.append({"x": start, "v": step})
    return said
