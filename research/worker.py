"""One block and one hypothesis's code, run where the code can reach nothing else. engine.py starts it, in
namespaces of its own when sandboxed (`unshare`: user, mount, network, process), JSON requests a line on stdin
and answers a line out. It

1. reads its first orders: the project's adapter (a file), the block, and the detector's source if there is one;
2. loads the adapter and the block's plain arrays, then, when sandboxed, hides every other file (empty file
   systems over /mnt, /home, /root, /run, /tmp, /srv, /opt, /var/tmp, /dev/shm; no network), clears the
   environment and locks that in: a nested user and mount namespace (where those mounts cannot be undone), an
   unprivileged id, no capabilities and no way to gain any;
3. forks the detector's server, which holds the plain data and the detector and nothing else: it exists before
   the signal's code, any seed or any planted truth reaches this process, so a detector cannot find them in its
   own memory. Then it says it is loaded, and only then reads the rest of the sources (signal, measure, a
   project's own roles);
4. answers each request, running hypothesis code only in children forked for it alone: stdin and stdout are
   /dev/null there and every other descriptor closed but its own answer's pipe (so it cannot forge an answer),
   under a memory, CPU, file-size (0: it writes nothing) and process (0: it cannot fork) limit, and killed past
   its time:

   - "detect": the detector on the plain data, in the true arrangement or one of the adapter's controls;
   - "baseline": the project's own search (the adapter's, trusted, run here) the same way: its candidates' scores;
   - "trial": the signal's plant(view, rng, strength) on copies of the plain arrays in the true arrangement; the
     arrays it changed come back as raw bytes of the same shapes and types, and what it says it planted (its
     truth) as JSON, checked by the adapter's truth() and, if it has one, verify(). Then the baseline on the
     planted arrays here, and the detector on them in its server. For each planted item: the best detector and
     baseline scores on it, planted and plain (engine.py does not count an item either already had on the plain
     data);
   - "measure": an observation's measure(view): one finite number;
   - "call": a project's own role (an experiment kind of its own) on the view: numbers, lists and dicts of them.

What goes back is numbers only: never the arrays, never the code's own objects.

The adapter (a project's file) defines:
    load(block) -> state                    reads the block's files (before they are hidden)
    arrays(state) -> [numpy arrays]         the plain data, as arrays planting may change
    controls(state) -> [key, ...]           the control arrangements (JSON values); at least two
    view(state, arrays, key) -> obj         what the hypothesis's code is given; key None is the truth
    planted(obj) -> [numpy arrays]          the arrays after plant (same count, shapes and types)
    truth(value) -> [item, ...] or str      plant's return checked: the items planted, or what is wrong with it
    hit(item, detection) -> bool            whether a detection lies on a planted item
    baseline(state, arrays, key, changed) -> [{"score": s, ...}, ...]   the project's own method
    verify(state, plain, planted, items) -> None or str   optional: that the change made is what was said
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

HIDE = ("/mnt", "/home", "/root", "/run", "/tmp", "/srv", "/opt", "/var/tmp", "/dev/shm")
MAX_TRUTH = 50
MAX_DETECTIONS = 1000
MAX_CALL_CHARS = 1_000_000
CLONE_NEWNS, CLONE_NEWUSER = 0x00020000, 0x10000000
PR_SET_NO_NEW_PRIVS = 38
INNER_UID = 1000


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


def _read_exact(fd, n):
    chunks, got = [], 0
    while got < n:
        b = os.read(fd, min(n - got, 1 << 22))
        if not b:
            raise EOFError("the pipe closed")
        chunks.append(b)
        got += len(b)
    return b"".join(chunks)


def _send(w, head, *raw):
    msg = json.dumps(head, default=float).encode()
    _write_all(w, struct.pack("<Q", len(msg)) + msg)
    for b in raw:
        _write_all(w, b)


def _recv_head(r):
    n = struct.unpack("<Q", _read_exact(r, 8))[0]
    return json.loads(_read_exact(r, n).decode())


def _shut_in(keep):
    """In a child about to run a hypothesis's code: stdin and stdout /dev/null (a print cannot forge an answer),
    every descriptor but `keep` closed, and no files written, no processes forked."""
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    top = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    top = top if 0 < top < 1 << 20 else 4096
    os.closerange(3, keep)
    os.closerange(keep + 1, top)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))


def _run_child(body, timeout_s, mem_bytes):
    """body(w) in a forked child, shut in and under the limits, writing its answer to w: (bytes, error, cost)."""
    r, w = os.pipe()
    t0 = time.monotonic()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(r)
            _shut_in(w)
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


def plain_value(x, depth=0):
    """A project role's answer kept to JSON of finite numbers, strings, lists and dicts."""
    if depth > 6:
        raise ValueError("the answer is nested too deep")
    if isinstance(x, str):
        return x[:10000]
    if isinstance(x, dict):
        return {str(k)[:200]: plain_value(v, depth + 1) for k, v in list(x.items())[:10000]}
    if isinstance(x, (list, tuple)):
        return [plain_value(v, depth + 1) for v in list(x)[:100000]]
    v = number(x)
    if v is None and x is not None:
        raise ValueError(f"not a finite number: {str(x)[:100]}")
    return v


def _best(dets, item, hit):
    return max((d["score"] for d in dets if hit(item, d)), default=None)


def _compile(role, fn, src):
    return compile(src, f"{role}.py", "exec"), fn


def _call(codes, role, *args):
    if role not in codes:
        raise NameError(f"no {role} was given")
    code, fn = codes[role]
    namespace = {"__name__": role}
    exec(code, namespace)
    f = namespace.get(fn)
    if not callable(f):
        raise NameError(f"the {role} defines no {fn}")
    return f(*args)


def _detector_server(np, req_r, ans_w, ad, state, plain, keys, code, timeout_s, mem):
    """The detector, apart: plain arrays and the detector's code are all it has. Each request: the arrangement and
    the arrays changed by a planting (raw bytes); each answer: the detections, or an error."""
    codes = {"detector": code}
    while True:
        try:
            head = _recv_head(req_r)
        except EOFError:
            os._exit(0)
        arrays = list(plain)
        for j in head.get("changed", []):
            a = plain[j]
            arrays[j] = np.frombuffer(_read_exact(req_r, a.nbytes), dtype=a.dtype).reshape(a.shape)
        key = None if head.get("control") is None else keys[int(head["control"])]

        def body(w):
            _send(w, {"detections": detections_of(_call(codes, "detector", ad.view(state, arrays, key)))})
        data, err, cost = _run_child(body, timeout_s, mem)
        if err:
            _send(ans_w, {"error": err, "cost": cost})
        else:
            h, _ = _framed(data)
            _send(ans_w, dict(h, cost=cost))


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
    spec = importlib.util.spec_from_file_location("research_adapter", orders["adapter"])
    ad = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ad)
    for m in getattr(ad, "IMPORTS", ()):
        importlib.import_module(m)
    state = ad.load(orders["block"])
    plain = [np.asarray(a) for a in ad.arrays(state)]
    for a in plain:
        a.setflags(write=False)
    keys = list(ad.controls(state))
    if orders.get("hide"):
        _hide()
        _lock()
    timeout_s, mem = float(orders.get("timeout_s", 120)), int(orders.get("mem_gb", 6) * 1024 ** 3)
    server = None
    if orders.get("detector"):
        try:
            dcode = _compile("detector", "detect", orders["detector"])
        except BaseException as e:
            _reply(out, {"error": f"the detector does not compile: {type(e).__name__}: {str(e)[:1000]}"})
            return
        to_r, to_w = os.pipe()
        back_r, back_w = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(to_w)
            os.close(back_r)
            null = os.open(os.devnull, os.O_RDWR)
            os.dup2(null, 0)
            os.dup2(null, 1)
            _detector_server(np, to_r, back_w, ad, state, plain, keys, dcode, timeout_s, mem)
            os._exit(0)
        os.close(to_r)
        os.close(back_w)
        server = (to_w, back_r)
    del orders
    _reply(out, {"loaded": True, "controls": len(keys), "shapes": [list(a.shape) for a in plain]})
    roles = json.loads(sys.stdin.readline()).get("roles", {})        # read only now: the server never had them
    codes = {}
    for role, (fn, src) in roles.items():
        try:
            codes[role] = _compile(role, fn, src)
        except BaseException as e:
            _reply(out, {"error": f"the {role} does not compile: {type(e).__name__}: {str(e)[:1000]}"})
            return
    _reply(out, {"ready": True})

    def key_of(req):
        i = req.get("control")
        return None if i is None else keys[int(i)]

    def detect(arrays, control, changed=()):
        if server is None:
            return None, "no detector was given", {}
        to_w, back_r = server
        _send(to_w, {"control": control, "changed": list(changed)},
              *[np.ascontiguousarray(arrays[j]).tobytes() for j in changed])
        head = _recv_head(back_r)
        return head.get("detections"), head.get("error"), head.get("cost", {})

    def plant(strength, seed):
        def body(w):
            arrays = [a.copy() for a in plain]
            obj = ad.view(state, arrays, None)
            got = _call(codes, "signal", obj, np.random.default_rng(seed), strength)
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
        if any(not 0 <= j < len(plain) for j in changed) or len(set(changed)) != len(changed):
            return None, None, "the planted arrays did not come back whole", cost
        arrays, at = list(plain), 0
        for j in changed:
            size = plain[j].nbytes
            a = np.frombuffer(rest[at:at + size], dtype=plain[j].dtype).reshape(plain[j].shape) \
                if len(rest) >= at + size else None
            at += size
            if a is None or (a.dtype.kind == "f" and not np.all(np.isfinite(a))):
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
                dets, err, cost = plain_detect() if req.get("control") is None else detect(plain, req["control"])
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
                pdets, perr, _ = plain_detect()          # before any planting: the detector's plain answer
                if perr:
                    _reply(out, {"error": f"detect (plain): {perr}"})
                    continue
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
                verify = getattr(ad, "verify", None)
                wrong = verify(state, plain, arrays, items) if verify else None
                if wrong:
                    _reply(out, {"error": f"plant: what it changed is not what it said: {wrong}",
                                 "cost": {"plant": cost}})
                    continue
                t1 = time.monotonic()
                base = detections_of(ad.baseline(state, arrays, None, changed))
                base_s = round(time.monotonic() - t1, 2)
                dets, derr, dcost = detect(arrays, None, changed)
                if derr:
                    _reply(out, {"error": f"detect: {derr}", "cost": {"plant": cost, "detect": dcost}})
                    continue
                pbase = plain_baseline()
                _reply(out, {"items": [{"detector": _best(dets, it, ad.hit), "detector_plain": _best(pdets, it, ad.hit),
                                        "baseline": _best(base, it, ad.hit), "baseline_plain": _best(pbase, it, ad.hit)}
                                       for it in items],
                             "changed": changed,
                             "cost": {"plant": cost, "detect": dcost, "baseline_s": base_s,
                                      "wall_s": round(time.monotonic() - t0, 2)}})
            elif op in ("measure", "call"):
                key = key_of(req)
                role = "measure" if op == "measure" else str(req.get("role"))

                def body(w):
                    got = _call(codes, role, ad.view(state, plain, key))
                    if op == "measure":
                        v = number(got)
                        if v is None:
                            raise TypeError("measure must return one finite number")
                        _send(w, {"value": v})
                    else:
                        v = plain_value(got)
                        if len(json.dumps(v)) > MAX_CALL_CHARS:
                            raise ValueError("the answer is too long")
                        _send(w, {"value": v})
                data, err, ccost = _run_child(body, timeout_s, mem)
                head = _framed(data)[0] if not err else {}
                err = err or head.get("error")
                _reply(out, {"error": f"{role}: {err}", "cost": {role: ccost}} if err else
                       {"value": head["value"], "cost": {role: ccost}})
            else:
                _reply(out, {"error": f"unknown op {op!r}"})
        except Exception as e:      # the adapter's own failure: the project's to fix, reported as such
            _reply(out, {"error": f"adapter: {type(e).__name__}: {str(e)[:1000]}"})


if __name__ == "__main__":
    main()
