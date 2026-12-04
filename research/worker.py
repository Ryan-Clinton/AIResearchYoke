"""One block and one hypothesis's code, run where the code can reach nothing else. engine.py starts it, in
namespaces of its own when sandboxed (`unshare`: user, mount, network, process), one JSON request a line on
stdin and one answer a line out. It

1. reads its orders: the project's adapter (a file), the block, the hypothesis's sources;
2. loads the adapter and the block's plain arrays, then, when sandboxed, hides every other file (empty file
   systems over /mnt, /home, /root, /run, /tmp, /srv, /opt; no network) and clears the environment, then locks
   that in: a nested user and mount namespace (where those mounts cannot be undone), an unprivileged id, no
   capabilities, no way to gain any; compiles the sources, running none of them;
3. answers each request, running the hypothesis's code only in children forked for it alone, each under a
   memory and CPU limit and killed past its time:

   - "detect": the detector on the plain data, in the true arrangement or one of the adapter's controls;
   - "baseline": the project's own search (the adapter's, trusted, run here) the same way: its candidates' scores;
   - "trial": the signal's plant(view, rng, strength) on copies of the plain arrays in the true arrangement, in
     one child; the arrays it changed come back as raw bytes of the same shapes and types, and what it says it
     planted (its truth) as JSON, checked by the adapter. Then the baseline on the planted arrays here, and the
     detector on them in another child that is given them and nothing else. For each planted item: the best
     detector and baseline scores on it, planted and plain (engine.py does not count an item either already
     had on the plain data);
   - "measure": an observation's measure(view): one finite number.

What goes back is numbers only: never the arrays, never the code's own objects.

The adapter (a project's file) defines:
    load(block) -> state                    reads the block's files (before they are hidden)
    arrays(state) -> [numpy arrays]         the plain data, as arrays planting may change
    controls(state) -> [key, ...]           the control arrangements (JSON values); at least two
    view(state, arrays, key) -> obj         what plant, detect and measure are given; key None is the truth
    planted(obj) -> [numpy arrays]          the arrays after plant (same count, shapes and types)
    truth(value) -> [item, ...] or str      plant's return checked: the items planted, or what is wrong with it
    hit(item, detection) -> bool            whether a detection lies on a planted item
    baseline(state, arrays, key, changed) -> [{"score": s, ...}, ...]   the project's own search
    IMPORTS                                  modules the hypotheses may use, loaded before the files are hidden
"""
import importlib
import importlib.util
import json
import math
import os
import resource
import select
import signal
import struct
import subprocess
import sys
import time

HIDE = ("/mnt", "/home", "/root", "/run", "/tmp", "/srv", "/opt")
MAX_TRUTH = 50
MAX_DETECTIONS = 1000
ROLES = (("signal", "plant"), ("detector", "detect"), ("measure", "measure"))


def _reply(out, obj):
    out.write(json.dumps(obj) + "\n")
    out.flush()


def _hide():
    for d in HIDE:
        if os.path.isdir(d):
            subprocess.run(["mount", "-t", "tmpfs", "-o", "size=1m,mode=0555", "none", d], check=True)
    for k in list(os.environ):
        if k not in ("PATH", "LANG"):
            del os.environ[k]


CLONE_NEWNS, CLONE_NEWUSER = 0x00020000, 0x10000000
PR_SET_NO_NEW_PRIVS = 38
INNER_UID = 1000


def _lock():
    """After _hide: a nested user and mount namespace, which locks every mount made so far (one made in a more
    privileged namespace cannot be unmounted from a less privileged one, so the hiding stays), then an
    unprivileged id there, no capabilities and no way to gain any. Code run after this cannot undo the hiding
    even if it reaches libc."""
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    uid, gid = os.getuid(), os.getgid()
    if libc.unshare(CLONE_NEWUSER | CLONE_NEWNS) != 0:
        raise OSError(ctypes.get_errno(), "unshare of the nested namespace failed")
    for name, text in (("setgroups", "deny"), ("uid_map", f"{INNER_UID} {uid} 1"), ("gid_map", f"{INNER_UID} {gid} 1")):
        with open(f"/proc/self/{name}", "w") as f:
            f.write(text)

    class Header(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

    class Data(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32), ("inheritable", ctypes.c_uint32)]
    if libc.capset(ctypes.byref(Header(0x20080522, 0)), (Data * 2)()) != 0:       # every capability set empty
        raise OSError(ctypes.get_errno(), "capset failed")
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS failed")


def number(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _write_all(fd, data):
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]


def _send(w, head, *raw):
    msg = json.dumps(head, default=float).encode()
    _write_all(w, struct.pack("<Q", len(msg)) + msg)
    for b in raw:
        _write_all(w, b)


def _run_child(body, timeout_s, mem_bytes):
    """body(w) in a forked child under the limits, writing its answer to w: (bytes, error or None, cost)."""
    r, w = os.pipe()
    t0 = time.monotonic()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        try:
            resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
            cpu = int(timeout_s) + 1
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
            body(w)
        except BaseException as e:      # the hypothesis's own failure, reported
            try:
                _send(w, {"error": f"{type(e).__name__}: {str(e)[:1000]}"})
            except BaseException:
                pass
        os._exit(0)
    os.close(w)
    chunks, killed = [], False
    while True:
        left = timeout_s - (time.monotonic() - t0)
        if left <= 0:
            os.kill(pid, signal.SIGKILL)
            killed = True
            break
        ready, _, _ = select.select([r], [], [], left)
        if ready:
            b = os.read(r, 1 << 22)
            if not b:
                break
            chunks.append(b)
    os.close(r)
    _, status, ru = os.wait4(pid, 0)
    cost = {"wall_s": round(time.monotonic() - t0, 3), "cpu_s": round(ru.ru_utime + ru.ru_stime, 3),
            "max_rss_mb": round(ru.ru_maxrss / 1024, 1)}
    if killed:
        return b"", f"over its time ({timeout_s} s)", cost
    data = b"".join(chunks)
    if len(data) < 8:
        return b"", f"no answer (exit status {status}: its memory limit, or it ended itself)", cost
    return data, None, cost


def _framed(data):
    n = struct.unpack("<Q", data[:8])[0]
    return json.loads(data[8:8 + n].decode()), data[8 + n:]


def detections_of(got):
    """A detector's or baseline's answer kept to what is checkable: dicts of finite numbers with a score."""
    if not isinstance(got, (list, tuple)):
        raise TypeError("must return a list of detections")
    out = []
    for d in list(got)[:MAX_DETECTIONS]:
        if isinstance(d, dict) and number(d.get("score")) is not None:
            out.append({str(k): number(v) for k, v in d.items() if number(v) is not None})
    return out


def _best(dets, item, hit):
    return max((d["score"] for d in dets if hit(item, d)), default=None)


def main():
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"     # numpy's thread pool would make the nested namespace impossible (one thread only)
    out = sys.stdout
    orders = json.loads(sys.stdin.readline())
    if orders.get("project"):
        sys.path.insert(0, orders["project"])
    import numpy as np
    for m in ("numpy.fft", "numpy.linalg", "numpy.polynomial", "numpy.random", "numpy.ma"):     # numpy loads
        importlib.import_module(m)              # these lazily, and once the files are hidden it cannot
    for m in orders.get("imports", ()):         # what the hypotheses may use
        importlib.import_module(m)
    spec =importlib.util.spec_from_file_location("research_adapter", orders["adapter"])
    ad = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ad)
    for m in getattr(ad, "IMPORTS", ()):        # what the hypotheses may use, loaded before the files are hidden
        importlib.import_module(m)
    state = ad.load(orders["block"])
    plain = [np.asarray(a) for a in ad.arrays(state)]
    for a in plain:
        a.setflags(write=False)
    keys = list(ad.controls(state))
    if orders.get("hide"):
        _hide()
        _lock()
    codes = {}
    for role, fn in ROLES:
        if orders.get(role):
            try:
                codes[role] = (compile(orders[role], f"{role}.py", "exec"), fn)
            except BaseException as e:
                _reply(out, {"error": f"the {role} does not compile: {type(e).__name__}: {str(e)[:1000]}"})
                return
    _reply(out, {"ready": True, "controls": len(keys), "shapes": [list(a.shape) for a in plain]})
    timeout_s, mem = float(orders.get("timeout_s", 120)), int(orders.get("mem_gb", 6) * 1024 ** 3)

    def key_of(req):
        i = req.get("control")
        return None if i is None else keys[int(i)]

    def call(role, obj, *more):
        if role not in codes:
            raise NameError(f"no {role} was given")
        code, fn = codes[role]
        namespace = {"__name__": role}
        exec(code, namespace)
        f = namespace.get(fn)
        if not callable(f):
            raise NameError(f"the {role} defines no {fn}")
        return f(obj, *more)

    def detect(arrays, key):
        def body(w):
            _send(w, {"detections": detections_of(call("detector", ad.view(state, arrays, key)))})
        data, err, cost = _run_child(body, timeout_s, mem)
        if err:
            return None, err, cost
        head, _ = _framed(data)
        return head.get("detections"), head.get("error"), cost

    def plant(strength, seed):
        def body(w):
            arrays = [a.copy() for a in plain]
            obj = ad.view(state, arrays, None)
            got = call("signal", obj, np.random.default_rng(seed), strength)
            after = list(ad.planted(obj))
            if len(after) != len(plain):
                raise ValueError(f"{len(after)} arrays came back, not {len(plain)}")
            changed, raw = [], []
            for j, (a, p) in enumerate(zip(after, plain)):
                a = np.asarray(a)
                if a.shape != p.shape:
                    raise ValueError(f"array {j} came back {a.shape}, not {p.shape}")
                a = a.astype(p.dtype, copy=False)
                if not np.array_equal(a, p):
                    changed.append(j)
                    raw.append(np.ascontiguousarray(a).tobytes())
            _send(w, {"truth": got, "changed": changed}, *raw)
        data, err, cost = _run_child(body, timeout_s, mem)
        if err:
            return None, None, err, cost
        head, rest = _framed(data)
        if "error" in head:
            return None, None, head["error"], cost
        changed = [int(j) for j in head.get("changed", [])]
        if any(not 0 <= j < len(plain) for j in changed):
            return None, None, "the planted arrays did not come back whole", cost
        arrays, at = list(plain), 0
        for j in changed:
            size = plain[j].nbytes
            a = np.frombuffer(rest[at:at + size], dtype=plain[j].dtype).reshape(plain[j].shape)
            at += size
            if a.nbytes != size or (a.dtype.kind == "f" and not np.all(np.isfinite(a))):
                return None, None, f"array {j} came back short or with values that are not finite", cost
            arrays[j] = a
        if at != len(rest):
            return None, None, "the planted arrays did not come back whole", cost
        return arrays, (changed, head.get("truth")), None, cost

    cache = {}

    def plain_detect():
        if "det" not in cache:
            cache["det"] = detect(plain, None)
        return cache["det"]

    def plain_baseline():
        if "base" not in cache:
            cache["base"] = detections_of(ad.baseline(state, plain, None, []))
        return cache["base"]

    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        op = req.get("op")
        try:
            if op == "detect":
                dets, err, cost = plain_detect() if req.get("control") is None else detect(plain, key_of(req))
                if err:
                    _reply(out, {"error": f"detect: {err}", "cost": {"detect": cost}})
                    continue
                dets = sorted(dets, key=lambda d: -d["score"])
                _reply(out, {"detections": dets, "max_score": dets[0]["score"] if dets else None,
                             "cost": {"detect": cost}})
            elif op == "baseline":
                key = key_of(req)
                dets = plain_baseline() if key is None else detections_of(ad.baseline(state, plain, key, []))
                scores = sorted((d["score"] for d in dets), reverse=True)
                _reply(out, {"scores": scores, "max_score": scores[0] if scores else None})
            elif op == "trial":
                t0 = time.monotonic()
                arrays, planted, err, cost = plant(float(req["strength"]), int(req["seed"]))
                if err:
                    _reply(out, {"error": f"plant: {err}", "cost": {"plant": cost}})
                    continue
                changed, said = planted
                items = ad.truth(said)
                if isinstance(items, str) or not items or len(items) > MAX_TRUTH:
                    _reply(out, {"error": "plant said nothing usable about what it planted: "
                                          + (items if isinstance(items, str) else f"1 to {MAX_TRUTH} items"),
                                 "cost": {"plant": cost}})
                    continue
                t1 = time.monotonic()
                base = detections_of(ad.baseline(state, arrays, None, changed))
                base_s = round(time.monotonic() - t1, 2)
                dets, derr, dcost = detect(arrays, None)
                if derr:
                    _reply(out, {"error": f"detect: {derr}", "cost": {"plant": cost, "detect": dcost}})
                    continue
                pdets, perr, _ = plain_detect()
                if perr:
                    _reply(out, {"error": f"detect (plain): {perr}"})
                    continue
                pbase = plain_baseline()
                _reply(out, {"items": [{"detector": _best(dets, it, ad.hit), "detector_plain": _best(pdets, it, ad.hit),
                                        "baseline": _best(base, it, ad.hit), "baseline_plain": _best(pbase, it, ad.hit)}
                                       for it in items],
                             "changed": changed,
                             "cost": {"plant": cost, "detect": dcost, "baseline_s": base_s,
                                      "wall_s": round(time.monotonic() - t0, 2)}})
            elif op == "measure":
                key = key_of(req)

                def body(w):
                    v = number(call("measure", ad.view(state, plain, key)))
                    if v is None:
                        raise TypeError("measure must return one finite number")
                    _send(w, {"value": v})
                data, err, mcost = _run_child(body, timeout_s, mem)
                head = _framed(data)[0] if not err else {}
                err = err or head.get("error")
                _reply(out, {"error": f"measure: {err}", "cost": {"measure": mcost}} if err else
                       {"value": head["value"], "cost": {"measure": mcost}})
            else:
                _reply(out, {"error": f"unknown op {op!r}"})
        except Exception as e:      # the adapter's own failure: the project's to fix, reported as such
            _reply(out, {"error": f"adapter: {type(e).__name__}: {str(e)[:1000]}"})


if __name__ == "__main__":
    main()
