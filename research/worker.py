"""One block and one hypothesis's code, run where the code can reach nothing else. engine.py starts it, in
namespaces of its own when sandboxed (`unshare`: user, mount, network, process), JSON requests a line on stdin
and answers a line out. It

1. starts in / with only the environment engine.worker_env() gives it (no key or token of the launching process
   ever enters its memory), and reads its first orders: the project's adapter (a file) and the detector's source
   if there is one; it is told the block only after its judge is forked (below), so the judge never holds even
   the block's name;
2. loads the adapter and the block's plain arrays, then, when sandboxed, hides every other file (empty file
   systems over every folder at the top of the file system but the system's own (SHOW) and over /dev/shm, the
   null device over every file there; no network), clears the
   environment and locks that in: a nested user and mount namespace (where those mounts cannot be undone), an
   unprivileged id, no capabilities and no way to gain any;
   Before it loads anything of the block it forks its judge: a process holding the adapter's module and nothing
   of the data, which hides and locks itself the same way. Every piece of code whose answer is scored (the
   detector, a measure, a project's own roles) runs in a child of the judge, given its source and one view (sent
   pickled, through a pipe made for that call alone) and nothing else: not the plain data (which would show it
   where a planting changed them), not the request (which would say whether it is a control), no seed and no
   truth. Then it says it is loaded and reads the sources. Neither process can be read through /proc (not
   dumpable);
4. answers each request, running hypothesis code only in children forked for it alone (the signal's from this
   process, the others from the judge): stdin and stdout are /dev/null there and every other descriptor closed
   but its own pipes (so it cannot forge an answer), under a memory, CPU, file-size (0: it writes nothing) and
   process (0: it cannot fork) limit, and killed past its time:

   - "detect": the detector on the plain data, in the true arrangement or one of the adapter's controls;
   - "call" with "at" (any JSON value): the view is ad.view(state, plain, key, at), the adapter's view of one
     place in the block (a moment of a stream, say: the adapter, trusted, decides what it holds, and nothing later
     than it); adapters that take no "at" are never given one;
   - "baseline": the project's own search (the adapter's, trusted, run here) the same way: its candidates' scores
     (and with "full", on the true arrangement, its detections, which the engine keeps for every hypothesis);
   - "base_plain": that kept copy given back, so a trial does not run the plain baseline again;
   - "trial": the signal's plant(view, rng, strength) on copies of the plain arrays in the true arrangement; the
     arrays it changed come back as raw bytes of the same shapes and types, and what it says it planted (its
     truth) as JSON, checked by the adapter's truth() and, if it has one, verify() (each item kept with the trial's
     result as its "truth"). Then the baseline on the
     planted arrays here, and the detector on them in the judge. For each planted item: the best detector and
     baseline scores on it, planted and plain (engine.py does not count an item either already had on the plain
     data);
   - "measure": an observation's measure(view): one finite number;
   - "call": a project's own role (an experiment kind of its own) on the view: numbers, lists and dicts of them.

What goes back is numbers only: never the arrays, never the code's own objects.

The adapter (a project's file) defines:
    load(block) -> state                    reads the block's files (before they are hidden)
    arrays(state) -> [numpy arrays]         the plain data, as arrays planting may change
    controls(state) -> [key, ...]           the control arrangements (JSON values); at least two
    view(state, arrays, key) -> obj         what the hypothesis's code is given; key None is the truth. It must
                                             pickle (it is sent to the judge), and say nothing the code should not
                                             know (whether it is a control, for one)
    planted(obj) -> [numpy arrays]          the arrays after plant (same count, shapes and types)
    truth(value) -> [item, ...] or str      plant's return checked: the items planted, or what is wrong with it
    hit(item, detection) -> bool            whether a detection lies on a planted item
    baseline(state, arrays, key, changed) -> [{"score": s, ...}, ...]   the project's own method
    verify(state, plain, planted, items) -> None or str   optional: that the change made is what was said
    IMPORTS                                  modules the hypotheses may use, loaded before the files are hidden
"""
import importlib
import importlib.util
try:
    import ctypes._layout  # noqa: F401  Python 3.14 imports it on the first ctypes.Structure, which _lock defines
except ImportError:        # after the hiding: with Python outside /usr (GitHub's runners, pyenv) it is hidden by then
    pass
import json
import math
import os
import pickle
import resource
import select
import signal
import socket
import struct
import subprocess
import sys
import time

SHOW = ("usr", "etc", "bin", "sbin", "lib", "lib32", "lib64", "libx32", "proc", "sys", "dev")   # all else is hidden
HIDE_TOO = ("/dev/shm", "/dev/mqueue", "/sys/fs/cgroup")   # shared memory, message queues, the host's cgroup tree
MAX_TRUTH = 50
MAX_DETECTIONS = 1000
MAX_CALL_CHARS = 1_000_000
CLONE_NEWNS, CLONE_NEWUSER = 0x00020000, 0x10000000
PR_SET_NO_NEW_PRIVS = 38
PR_SET_DUMPABLE = 4
INNER_UID = 1000


def _plain_json(x):
    """What was planted, as the adapter's truth() gave it, kept with the trial so a project can see where an idea
    planted without running its code again: JSON as is, anything else as text."""
    try:
        return json.loads(json.dumps(x))
    except (TypeError, ValueError):
        return str(x)[:2000]


def _reply(out, obj):
    out.write(json.dumps(obj) + "\n")
    out.flush()


def _hide():
    """Everything at the top of the file system but the system's own folders (SHOW) is covered: an empty file system
    over each folder, the null device over each file. What is shown is named, so a checkout or data kept anywhere
    else (/workspace, /data, /home, a mounted drive) is out of reach. A link is left as it is: what it points to is
    covered or shown under its own name. A mount that fails stops the worker, so nothing runs half hidden.
    The interpreter's own installation stays readable when it sits in a hidden folder (/opt on GitHub's runners,
    pyenv or conda under /home): it is bound back over the cover, read-only, since its own modules load lazily
    (Python 3.14's ctypes._layout and array, 23 Dec 2026). Only that folder; nothing else of where it lives."""
    own = os.path.realpath(sys.base_prefix)
    keep = None if own.strip("/").split("/")[0] in SHOW else os.open(own, os.O_RDONLY | os.O_DIRECTORY)
    for name in sorted(os.listdir("/")):
        path = "/" + name
        if name in SHOW or os.path.islink(path):
            continue
        if os.path.isdir(path):
            subprocess.run(["mount", "-n", "-t", "tmpfs", "-o", "size=1m,mode=0555", "none", path], check=True)
        else:
            subprocess.run(["mount", "-n", "--bind", "/dev/null", path], check=True)
    for d in HIDE_TOO:
        if os.path.isdir(d):
            subprocess.run(["mount", "-n", "-t", "tmpfs", "-o", "size=1m,mode=0555", "none", d], check=True)
    if keep is not None:
        os.makedirs(own, exist_ok=True)
        subprocess.run(["mount", "-n", "--bind", f"/proc/self/fd/{keep}", own], check=True, pass_fds=(keep,))
        subprocess.run(["mount", "-n", "-o", "remount,bind,ro", own], check=True)
        os.close(keep)
    for k in list(os.environ):
        if k not in ("PATH", "LANG"):
            del os.environ[k]


def _lock():
    """After _hide: a nested user and mount namespace, which locks every mount made so far (one made in a more
    privileged namespace cannot be unmounted from a less privileged one, so the hiding stays), then an
    unprivileged id there, no capabilities and no way to gain any. Code run after this cannot undo the hiding
    even if it reaches libc."""
    import ctypes
    _one_thread()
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
    _not_dumpable()


def _one_thread():
    """A new user namespace can be entered only by a process with one thread. Something the adapter imports may
    start one (pandas did, in Tradingbots, 11 Dec 2026), and unshare then fails with a bare EINVAL: say why."""
    n = len(os.listdir("/proc/self/task"))
    if n > 1:
        raise OSError(f"the worker has {n} threads before the sandbox, and a new user namespace needs one: something "
                      "the adapter or its IMPORTS loads started a thread (pandas does); keep the adapter's worker "
                      "side to numpy and the standard library")


def _not_dumpable():
    """Neither this process's memory nor its starting environment readable through /proc by its children."""
    import ctypes
    if ctypes.CDLL(None, use_errno=True).prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_DUMPABLE failed")


def _own_mounts():
    """The judge's own mount namespace, so its hiding does not hide the block's files from the worker."""
    import ctypes
    if ctypes.CDLL(None, use_errno=True).unshare(CLONE_NEWNS) != 0:
        raise OSError(ctypes.get_errno(), "unshare of the judge's mount namespace failed")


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


def _shut_in(*keep):
    """In a child about to run a hypothesis's code: stdin and stdout /dev/null (a print cannot forge an answer),
    every descriptor but `keep` closed, and no files written, no processes forked."""
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    top = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    top = top if 0 < top < 1 << 20 else 4096
    low = 3
    for k in sorted(keep):
        os.closerange(low, k)
        low = k + 1
    os.closerange(low, top)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))


def _run_child(body, timeout_s, mem_bytes, keep=()):
    """body(w) in a forked child, shut in and under the limits, writing its answer to w: (bytes, error, cost)."""
    r, w = os.pipe()
    t0 = time.monotonic()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(r)
            _shut_in(w, *keep)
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


def _judge(np, sock, ad, hide, timeout_s, mem):
    """The judge: forked before the block is loaded, it holds the adapter's module and nothing of the data. For
    each call the worker sends a pipe's read end; a child of the judge reads the source and one pickled view from
    it, runs the code, and its answer is passed back. The judge itself never reads the request."""
    if hide:
        _own_mounts()
        _hide()
        _lock()
    else:
        _not_dumpable()
    while True:
        try:
            _, fds, _, _ = socket.recv_fds(sock, 16, 1)
        except OSError:
            os._exit(0)
        if not fds:
            os._exit(0)
        req = fds[0]

        def body(w):
            head = _recv_head(req)
            view = pickle.loads(_read_exact(req, int(head["view_bytes"])))
            os.close(req)
            got = _call({head["role"]: _compile(head["role"], head["fn"], head["src"])}, head["role"], view)
            if head["role"] == "detector":
                _send(w, {"detections": detections_of(got)})
            elif head["role"] == "measure":
                v = number(got)
                if v is None:
                    raise TypeError("measure must return one finite number")
                _send(w, {"value": v})
            else:
                v = plain_value(got)
                if len(json.dumps(v)) > MAX_CALL_CHARS:
                    raise ValueError("the answer is too long")
                _send(w, {"value": v})
        data, err, cost = _run_child(body, timeout_s, mem, keep=(req,))
        os.close(req)
        head = {"error": err} if err else _framed(data)[0]
        _send(sock.fileno(), dict(head, cost=cost))


def main():
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"     # numpy's thread pool would make the nested namespace impossible (one thread only)
    out = sys.stdout
    os.chdir("/")                               # a directory kept open would reach under the hiding mounts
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
    hide = bool(orders.get("hide"))
    timeout_s, mem = float(orders.get("timeout_s", 120)), int(orders.get("mem_gb", 6) * 1024 ** 3)
    sources = {}
    if orders.get("detector"):
        sources["detector"] = ("detect", orders["detector"])
    mine, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    if os.fork() == 0:                          # the judge, before anything of the block is read
        mine.close()
        null = os.open(os.devnull, os.O_RDWR)
        os.dup2(null, 0)
        os.dup2(null, 1)
        sources.clear()
        _judge(np, theirs, ad, hide, timeout_s, mem)
        os._exit(0)
    theirs.close()
    _reply(out, {"judge": True})                # the block is named only now, so the judge never holds it
    block = json.loads(sys.stdin.readline())["block"]
    state = ad.load(block)
    plain = [np.asarray(a) for a in ad.arrays(state)]
    for a in plain:
        a.setflags(write=False)
    keys = list(ad.controls(state))
    if hide:
        _hide()
        _lock()
    else:
        _not_dumpable()
    del orders
    if "detector" in sources:
        try:
            compile(sources["detector"][1], "detector.py", "exec")
        except BaseException as e:
            _reply(out, {"error": f"the detector does not compile: {type(e).__name__}: {str(e)[:1000]}"})
            return
    _reply(out, {"loaded": True, "controls": len(keys), "shapes": [list(a.shape) for a in plain]})
    roles = json.loads(sys.stdin.readline()).get("roles", {})
    codes = {}
    for role, (fn, src) in roles.items():
        try:
            compiled = _compile(role, fn, src)
        except BaseException as e:
            _reply(out, {"error": f"the {role} does not compile: {type(e).__name__}: {str(e)[:1000]}"})
            return
        if role == "signal":
            codes[role] = compiled          # planted here; everything scored is run by the judge
        else:
            sources[role] = (fn, src)
    _reply(out, {"ready": True})

    def key_of(req):
        i = req.get("control")
        return None if i is None else keys[int(i)]

    def judged(role, view):
        """`role`'s code on one view, in a child of the judge: its answer's head (an error, or what it returned)."""
        if role not in sources:
            return {"error": f"no {role} was given", "cost": {}}
        fn, src = sources[role]
        blob = pickle.dumps(view, protocol=pickle.HIGHEST_PROTOCOL)
        r, w = os.pipe()
        socket.send_fds(mine, [b"r"], [r])
        os.close(r)
        try:
            _send(w, {"role": role, "fn": fn, "src": src, "view_bytes": len(blob)}, blob)
        except BrokenPipeError:     # the child ended before reading it all: its answer says why
            pass
        os.close(w)
        return _recv_head(mine.fileno())

    def detect(arrays, control):
        head = judged("detector", ad.view(state, arrays, None if control is None else keys[int(control)]))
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
            if a is None or (a.dtype.kind == "f" and not np.array_equal(np.isfinite(a), np.isfinite(plain[j]))):
                return None, None, (f"array {j} came back short, or not finite where the data were (or finite where "
                                    "they were not: a no-data value stays one)"), cost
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
                _reply(out, {"scores": scores, "max_score": scores[0] if scores else None,
                             **({"detections": dets} if req.get("full") else {})})
            elif op == "base_plain":                     # the engine's kept copy of the trusted plain baseline
                cache["base"] = detections_of(req["detections"])
                _reply(out, {"ok": True})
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
                dets, derr, dcost = detect(arrays, None)
                if derr:
                    _reply(out, {"error": f"detect: {derr}", "cost": {"plant": cost, "detect": dcost}})
                    continue
                pbase = plain_baseline()
                _reply(out, {"items": [{"detector": _best(dets, it, ad.hit), "detector_plain": _best(pdets, it, ad.hit),
                                        "baseline": _best(base, it, ad.hit), "baseline_plain": _best(pbase, it, ad.hit),
                                        "truth": _plain_json(it)}
                                       for it in items],
                             "changed": changed,
                             "cost": {"plant": cost, "detect": dcost, "baseline_s": base_s,
                                      "wall_s": round(time.monotonic() - t0, 2)}})
            elif op in ("measure", "call"):
                role = "measure" if op == "measure" else str(req.get("role"))
                v = ad.view(state, plain, key_of(req)) if "at" not in req else ad.view(state, plain, key_of(req),
                                                                                       req["at"])
                head = judged(role, v)
                err = head.get("error")
                _reply(out, {"error": f"{role}: {err}", "cost": {role: head.get("cost")}} if err else
                       {"value": head["value"], "cost": {role: head.get("cost")}})
            else:
                _reply(out, {"error": f"unknown op {op!r}"})
        except Exception as e:      # the adapter's own failure: the project's to fix, reported as such
            _reply(out, {"error": f"adapter: {type(e).__name__}: {str(e)[:1000]}"})


if __name__ == "__main__":
    main()
