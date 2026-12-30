"""The research engine (README.md beside this file): models propose ideas, and every proposal is tested the same
way on a project's own data, with controls, against the project's own method, and kept whether it worked or not.

Nothing here knows what the data are. A project gives two files:

- its domain (a Python module, loaded by path): where its data and results live, its classes of block, its gates,
  the words of its brief, and how its sandbox is reached (see `example/domain.py`);
- its adapter, run inside the sandbox (see worker.py's docstring for what it defines).

A hypothesis is a record of one of these kinds:

- "recovery": an idea and two pieces of code. signal.py `plant(view, rng, strength)` puts something into the data
  and says where; detector.py `detect(view)` is given the data and nothing about what was planted, and returns
  [{"score": s, ...}]. Does the detector recover what the project's own method (its baseline) misses?
- "observation": measure.py `measure(view)`, one number from the plain data, nothing planted; the result is that
  number in the true arrangement less its mean over the control arrangements, with an interval.
- "reasoning": no code. Its critic can make it "argued" or "argued against", never "supported": a critic agreeing
  is not evidence. It is supported only once it is made a computation the engine runs, a new record.
- a project's own kinds (its EXPERIMENTS): the roles its code defines and a function of the project's that
  evaluates them through the same sandbox (Engine.call_blocks runs a role on blocks, true and control).

A recovery goes through stages, each recorded, a failure with its stage:

1. each class of block the project names (CLASSES), TEST_BLOCKS blocks of it, each in a sandboxed worker. The
   control runs are split (CONTROL_SPLIT): by arrangement (the even ones of every block set the detector's
   threshold and the baseline's cut, the score over which at most RATE of those runs go; the odd ones test it:
   cheap, for screening, since runs of one block are not independent) or by block (the even blocks set it, one
   run of each odd block tests it), or crossed (each half of the blocks sets a threshold the other tests, one run
   of every block, the arrangement turning). Under block and crossed the threshold in use is the stricter of the
   two halves', so every block enters it; the held-out runs are still judged at the other half's. The runs that test it measure the false rate: runs with anything over, false
   candidates in all, each with its 95% bounds, and a verdict on the runs (shown, insufficient, failed). At each strength the thing is planted; an item either already had on the plain
   data is not counted for it. A gap: a strength at which the detector finds at least GAP_DETECTOR and the
   baseline at most GAP_BASELINE, both at the false rate set the same way. A REQUIRED class passes when it shows
   a gap, its false-rate verdict passes FALSE_RATE_GATE and the project's own accept(cls, stage) does not refuse
   it (false candidates a day, say); all must pass before anything goes further.
2. independent: another model writes its own signal.py from the idea's words alone; in each REPLICATE class
   (the required ones unless the project says otherwise) the gap counts only at strengths where the detector
   also finds that version and the baseline does not.
3. search: with the gap counted in every REPLICATE class, the detector on every block of each class that passed
   (SEARCH "where_gap", the default) or of every class whose false rate passes the gate (SEARCH "all"), at that
   class's threshold. What passes is a lead, exploratory: a threshold set on these data, by one of many hypotheses;
   each says its class and whether the gap was replicated there. With REPLICATE empty nothing is replicated, and
   the outcome says "unreplicated". Replication is of the planting (another model's version of the signal), not
   an independent observation of anything real.

A stage's runs are kept a block at a time, keyed by everything that could change them (the hypothesis's code, the
block's file contents, the adapter, the worker, this engine's trial code, the project files the domain names in
DEPENDS, the strengths and limits, the interpreter and numpy, the sandbox), with when and with what code they ran: an interrupted stage resumes at the next block, and a change reruns what
it touches. Ledger rows say both what ran the results and what analysed them.

Requests follow a balanced design: in each cell of 2 x len(PROPOSERS) requests every proposer is asked once with
the register and once without, for the same task, fixed when the cell starts (with the memory and parents shown
as they were then), in an order shuffled by cell. A request without the register that still shows parent
hypotheses is recorded as "parents", not "none"; each request's text is kept beside its answer.

Everything that writes a project's research state (run, seed, test, collect) holds its lock, renewed while held.

    python engine.py --domain DOMAIN.py seed                   the project's hand-made hypotheses, tested
    python engine.py --domain DOMAIN.py test DIR [--blocks N]  one hypothesis folder tested
    python engine.py --domain DOMAIN.py run [--live] [--generator claude|api|manual] [--hypotheses N]
    python engine.py --domain DOMAIN.py collect                answers saved in the inbox, taken in
    python engine.py --domain DOMAIN.py register               the register in short
"""
import argparse
import contextlib
import errno
import hashlib
import importlib.util
import inspect
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# A console program started with no window of its own: from a process without a
# console (cj's launcher on Windows) each one otherwise flashes a window on the desktop.
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import guard as guard_mod  # noqa: E402
import models  # noqa: E402
import stats  # noqa: E402

FORMAT = 3              # what a stored block holds, and how seeds are made; another format is run again
RECORDS = {"recovery": {"signal": "plant", "detector": "detect"}, "observation": {"measure": "measure"},
           "reasoning": {}}
ENGINE_ROLES = ("signal", "detector", "measure")     # roles the worker treats its own way, never a project's
KINDS = ("new", "mutate", "explain-observation", "new", "combine", "explain", "new", "revisit")
SURPRISE_DETECTOR, SURPRISE_BASELINE = 0.5, 0.2
CROSS_BLOCKS, CROSS_MAX = 3, 3
LOAD_RETRY_S = (60, 300, 900)      # waits before each new start of a worker whose load failed
CONTENDED_CPU, CONTENDED_WAIT_S = 0.5, 60   # over its wall time on under half its CPU time: the block once more
CRITIC_EVERY = 4
MAX_LEADS = 200
MAX_SCORES = 1000       # a control run's scores kept, highest first
STARTUP_S = 600
FINDINGS = models.STATE / "findings.jsonl"     # what projects publish to each other, in words: no data
GATES = ("record", "stop_failed", "must_show")
DEFAULTS = {"PROJECT": None, "PYTHON": sys.executable, "SANDBOX": "unshare", "REQUIRED": None, "REPLICATE": None,
            "SEARCH": "where_gap", "FALSE_RATE_GATE": "stop_failed",
            "STRENGTHS": (0.3, 1.2, 4.8, 19.0, 75.0, 300.0), "RATE": 0.1, "GAP_DETECTOR": 0.5, "GAP_BASELINE": 0.2,
            "TEST_BLOCKS": 10, "CALL_S": 120, "OP_S": 3600, "MEM_GB": 6, "IMPORTS": guard_mod.BASE_IMPORTS,
            "PROPOSERS": ("claude-opus-5-5", "claude-sonnet-5-5"), "SEEDS": None, "PUBLISH": False, "RECEIVE": True,
            "DEPENDS": (), "EXPERIMENTS": {}, "CONTROL_SPLIT": "arrangement", "SCREEN": None, "WORKERS": 2, "OFFERED": None,
            "KINDS": None, "MEMORY": "balanced", "CAL_RATE": None, "REFERENCE": None, "REFERENCE_GATE": "record"}
REFERENCE_GATES = ("record", "must_gap")
MISSED_REFERENCE = "gap, but no gap on the project's reference signal"
SPLITS = ("arrangement", "block", "crossed")


class Failed(Exception):
    pass


class LoadFailed(Failed):
    """The adapter's load(block) failed: no model code has run on the block yet."""


class Contended(Failed):
    """Model code ran out of wall-clock time while using well under its CPU time: the computer was busy."""


def _sha(text):
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()[:16]


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _jsonl(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def common_commit():
    """common's commit and whether its research folder has changes not committed: in every ledger row."""
    try:
        head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, timeout=10, creationflags=NO_WINDOW).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True,
                                    text=True, timeout=10, creationflags=NO_WINDOW).stdout.strip())
        return f"{head}{'+changes' if dirty else ''}" or None
    except (OSError, subprocess.SubprocessError):
        return None


_HASHED = {}


def _content_sha(f):
    """A file's SHA-256, computed once a process for the same file as it stands (size, times and inode; on Linux
    the change time moves with every write and cannot be set back, so a rewrite with its time restored is seen)."""
    st = f.stat()
    memo = (str(f), st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
    if memo not in _HASHED:
        # Read again after a wait on a passing failure: WSL's C: mount fails reads under memory pressure
        # (SignalSearchYoke, 21 Dec 2026: ENOMEM hashing a block with 8 GB available and 7 GB in swap).
        for wait in (*LOAD_RETRY_S, None):
            try:
                h = hashlib.sha256()
                with open(f, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
                break
            except OSError as e:
                if wait is None or e.errno not in (errno.ENOMEM, errno.EIO, errno.EAGAIN):
                    raise
                time.sleep(wait)
        _HASHED[memo] = h.hexdigest()[:16]
    return _HASHED[memo]


def _rot(runs, j):
    """Block j's held-out control run under the crossed split: the arrangement turns with every second block, so
    each half of the blocks has every arrangement held out."""
    return runs[(j // 2) % len(runs)]


def file_fingerprint(block):
    """A block's files by their contents (names and SHA-256), so a stored result is rerun when what they hold
    changes, whatever their times say; a block that is not a path is taken as its own name."""
    p = Path(block)
    if not p.exists():
        return _sha(str(block))
    files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
    return _sha(json.dumps([[str(f.relative_to(p)) if f != p else f.name, _content_sha(f)] for f in files]))


class Domain:
    """A project's domain module, with the engine's defaults for what it leaves out."""

    def __init__(self, path):
        path = Path(path).resolve()
        spec = importlib.util.spec_from_file_location("research_domain", path)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.path = path
        for k in ("NAME", "OUT", "ADAPTER", "CLASSES", "blocks", "BASELINE", "BRIEF_INTRO", "BRIEF_DATA",
                  "BRIEF_CODE", "BRIEF_GOOD", "VIEWPOINTS", "ASSUMPTIONS"):
            if not hasattr(self.mod, k):
                raise Failed(f"the domain {path} defines no {k}")
        if self.SEARCH not in ("where_gap", "all"):
            raise Failed(f"SEARCH is {self.SEARCH!r}: 'where_gap' or 'all'")
        if self.FALSE_RATE_GATE not in GATES:
            raise Failed(f"FALSE_RATE_GATE is {self.FALSE_RATE_GATE!r}: one of {GATES}")
        bad = [c for c in (*self.required, *self.replicate) if c not in self.CLASSES]
        if bad:
            raise Failed(f"REQUIRED or REPLICATE names classes the domain does not have: {bad}")
        if not self.required:
            raise Failed("REQUIRED is empty: a gap must show somewhere before anything goes further")
        loose = [c for c in self.replicate if c not in self.required]
        if loose:
            raise Failed(f"REPLICATE names classes not in REQUIRED: {loose}; replication confirms a required gap")
        if self.CONTROL_SPLIT not in SPLITS:
            raise Failed(f"CONTROL_SPLIT is {self.CONTROL_SPLIT!r}: one of {SPLITS}")
        self.screen = self._screen()
        clash = [k for k in self.EXPERIMENTS if k in RECORDS]
        if clash:
            raise Failed(f"EXPERIMENTS names the engine's own kinds: {clash}")
        taken = sorted({r for v in self.EXPERIMENTS.values() for r in v.get("roles", {}) if r in ENGINE_ROLES})
        if taken:
            raise Failed(f"EXPERIMENTS uses the engine's own role names {taken}: the worker plants a 'signal', and "
                         "answers a 'detector' or 'measure' its own way; give the role another name")
        every = {**RECORDS, **self.EXPERIMENTS}
        if self.OFFERED is not None:
            odd = [k for k in self.OFFERED if k not in every]
            if odd or not self.OFFERED:
                raise Failed(f"OFFERED names kinds the project does not have: {odd}" if odd else
                             "OFFERED is empty: models would have no kind of record to write")
        if self.CAL_RATE is not None and not (isinstance(self.CAL_RATE, (int, float)) and 0 < self.CAL_RATE <= self.RATE):
            raise Failed(f"CAL_RATE is {self.CAL_RATE!r}: a share of calibration runs above 0 and at most RATE "
                         f"({self.RATE}), or None for RATE")
        self.reference = None
        if self.REFERENCE is not None:
            ref = Path(self.REFERENCE)
            ref = ref if ref.is_absolute() else path.parent / ref
            if not ref.is_file():
                raise Failed(f"REFERENCE is {self.REFERENCE!r}: no such signal.py (a path from the domain's folder)")
            self.reference = ref.read_text(encoding="utf-8")
        if self.REFERENCE_GATE not in REFERENCE_GATES:
            raise Failed(f"REFERENCE_GATE is {self.REFERENCE_GATE!r}: one of {REFERENCE_GATES}")
        if self.MEMORY not in ("balanced", "register"):
            raise Failed(f"MEMORY is {self.MEMORY!r}: 'balanced' (half of each cell without the register, so its "
                         "worth is measured) or 'register' (every request sees it)")
        if self.KINDS is not None and (not self.KINDS or set(self.KINDS) - set(KINDS) - {"replicate"}):
            raise Failed(f"KINDS is {self.KINDS!r}: a cycle of the engine's kinds of request, "
                         f"{sorted(set(KINDS) | {'replicate'})}")
        if not isinstance(self.WORKERS, int) or isinstance(self.WORKERS, bool) or self.WORKERS < 1:
            raise Failed(f"WORKERS is {self.WORKERS!r}: a whole number of workers run at once, 1 or more")
        if os.geteuid() == 0:
            raise Failed("refusing to run as root: model-written code would run with root's reach wherever the "
                         "sandbox falls short; run research as an ordinary user (SECURITY.md)")
        if self.SANDBOX == "none" and os.environ.get("RESEARCH_UNSANDBOXED") != "1":
            raise Failed("SANDBOX 'none' runs model code unsandboxed: only for trusted code in tests, with "
                         "RESEARCH_UNSANDBOXED=1")

    def __getattr__(self, k):
        if k in ("mod", "path"):
            raise AttributeError(k)
        if hasattr(self.mod, k):
            return getattr(self.mod, k)
        if k in DEFAULTS:
            return DEFAULTS[k]
        raise AttributeError(k)

    @property
    def required(self):
        return tuple(self.REQUIRED) if self.REQUIRED is not None else (self.CLASSES[0],)

    @property
    def replicate(self):
        return tuple(self.REPLICATE) if self.REPLICATE is not None else self.required

    def records(self):
        """The kinds of record models may write here, the engine's and the project's: {kind: {role: function}}.
        OFFERED, when set, keeps only those it names: a project whose adapter has no planting (no `planted`,
        `truth`, `hit` or `baseline`) offers only its own kinds, and one of another kind is refused at its test."""
        every = {**RECORDS, **{k: dict(v["roles"]) for k, v in self.EXPERIMENTS.items()}}
        return every if self.OFFERED is None else {k: v for k, v in every.items() if k in self.OFFERED}

    def held_out(self, block):
        f = getattr(self.mod, "held_out", None)
        return bool(f(block)) if f else False

    def blocks_of(self, cls):
        """The class's blocks; refused if the domain lists one it holds out."""
        got = [str(b) for b in self.mod.blocks(cls)]
        kept = [b for b in got if self.held_out(b)]
        if kept:
            raise Failed(f"the domain lists held-out blocks for {cls}: {kept[:3]}; held-out data are never used here")
        return got

    def block_key(self, block):
        """A block's name for seeds: the domain's block_key(block) if it has one, else the block as given."""
        f = getattr(self.mod, "block_key", None)
        return str(f(block)) if f else str(block)

    def fingerprint(self, block):
        f = getattr(self.mod, "fingerprint", None)
        return str(f(block)) if f else file_fingerprint(block)

    def _screen(self):
        """SCREEN, checked: None (off, the default), or {"strengths": some of STRENGTHS, "blocks": N, "audit_every":
        K}. Strengths from STRENGTHS keep each trial's seed (made from its index there), so the full test reuses
        the screen's trials."""
        sc = self.SCREEN
        if not sc:
            return None
        if not isinstance(sc, dict) or set(sc) - {"strengths", "blocks", "audit_every"}:
            raise Failed(f"SCREEN is {sc!r}: {{'strengths': (...), 'blocks': N, 'audit_every': K}}")
        strengths = tuple(sc.get("strengths", ()))
        loose = [x for x in strengths if x not in self.STRENGTHS]
        if not strengths or loose:
            raise Failed(f"SCREEN's strengths must be some of STRENGTHS {tuple(self.STRENGTHS)}: {loose or 'none'}")
        blocks, every = sc.get("blocks"), sc.get("audit_every", 0)
        least = 2 if self.CONTROL_SPLIT in ("block", "crossed") else 1
        if not isinstance(blocks, int) or not least <= blocks <= self.TEST_BLOCKS:
            raise Failed(f"SCREEN's blocks must be a whole number from {least} to TEST_BLOCKS ({self.TEST_BLOCKS})")
        if not isinstance(every, int) or every < 0:
            raise Failed("SCREEN's audit_every must be a whole number, 0 for never")
        return {"idxs": [list(self.STRENGTHS).index(x) for x in strengths], "blocks": blocks, "audit_every": every}

    def project_measures(self, stage, done):
        f = getattr(self.mod, "measures", None)
        return f(stage, done) if f else None

    def accept(self, cls, stage):
        """The project's own acceptance of a class's stage (false candidates a day, say): None, or why not."""
        f = getattr(self.mod, "accept", None)
        got = f(cls, stage) if f else None
        return str(got) if got else None

    def questions(self):
        f = getattr(self.mod, "questions", None)
        return list(f()) if f else []

    def replications(self):
        """Published findings the project wants written as hypotheses: [{"rid", "text", "source"}, ...]."""
        f = getattr(self.mod, "replications", None)
        return list(f()) if f else []

    def feasible(self, engine, record, idea, sources):
        """The project's own check that a proposal can be judged at all, before it is tested (too few trades a
        block to tell, say): None, or why not. It may run the code on synthetic blocks through engine.call_blocks,
        read the proposal's own figures, or count (never score) on a real stretch set aside
        for it and kept out of every block, seal and final test; never the test blocks."""
        f = getattr(self.mod, "feasible", None)
        got = f(engine, {"record": record, "idea": idea, "sources": sources}) if f else None
        return str(got) if got else None

    def ready(self):
        f = getattr(self.mod, "ready", None)
        if f:
            f()

    @property
    def out(self):
        return Path(self.OUT)

    def code_shas(self):
        """The code a result depends on, besides the hypothesis's own: the adapter, the worker, this engine, and the
        project files the domain names in DEPENDS (its own method's modules, say)."""
        depends = {str(p): _sha(Path(p).read_bytes()) for p in self.DEPENDS}
        return {"adapter": _sha(Path(self.ADAPTER).read_bytes()), "worker": _sha((HERE / "worker.py").read_bytes()),
                "domain": _sha(self.path.read_bytes()), "depends": _sha(json.dumps(depends, sort_keys=True))}


class Engine:
    def __init__(self, domain, say=print):
        self.d = domain if isinstance(domain, Domain) else Domain(domain)
        self.say = say
        out = self.d.out
        self.REGISTER, self.LEDGER = out / "register.jsonl", out / "ledger.jsonl"
        self.CROSS, self.QUESTIONS = out / "cross.json", out / "questions.jsonl"
        self.HYP, self.INBOX, self.NOTES = out / "hypotheses", out / "inbox", out / "notes"
        self.commit = common_commit()
        self._held = 0

    @contextlib.contextmanager
    def busy(self):
        """The project's lock, held for the whole of anything that writes its research state (run, seed, test,
        collect): one process a project at a time, however long it runs. Taken again inside, it is already held."""
        if self._held:
            self._held += 1
            try:
                yield
            finally:
                self._held -= 1
            return
        with models.locked(self.d.out / "run.lock.d", wait_s=1):
            self._held = 1
            try:
                yield
            finally:
                self._held = 0

    def provenance(self):
        return {"utc": _now(), "common": self.commit, "code": self.d.code_shas()}

    # --- the sandboxed worker -----------------------------------------------------------

    def _command(self):
        python, worker = self.d.PYTHON, str(HERE / "worker.py")
        # The worker dies with the engine, however the engine ends (cj's SIGTERM, a crash, kill -9): setpriv makes
        # the kernel kill unshare when the engine thread that started it goes, and --kill-child has unshare's
        # death kill the namespace's first process, which takes the rest of the namespace with it. A worker is
        # opened and closed within one engine thread, so the thread outlives it.
        tie = ["setpriv", "--pdeathsig", "KILL"] if shutil.which("setpriv") else []
        box = ["unshare", "--user", "--map-root-user", "--net", "--ipc", "--mount", "--pid", "--fork", "--kill-child=KILL",
               "--mount-proc"]
        sb = self.d.SANDBOX
        if sb == "none":
            return tie + [python, "-I", worker], False
        if sb == "unshare":
            return tie + box + [python, "-I", worker], True
        raise Failed(f"SANDBOX is {sb!r}: 'unshare' or 'none' (on Windows, run the engine inside WSL with 'unshare')")

    def worker(self, sources, block, record="recovery"):
        """A worker on the block; one whose loading of the block failed is started again after each of the waits in
        LOAD_RETRY_S, since a read can fail in passing (SignalSearchYoke, 17 and 20 Dec 2026: a whole file read short
        on WSL's C: mount under memory pressure, which lasted past a 5 s retry on 21 Dec). Loading runs only the
        project's adapter, never model code, and the retries are outside every stage key."""
        for wait in (*LOAD_RETRY_S, None):
            try:
                return Worker(self, sources, block, self.d.records().get(record, {}))
            except LoadFailed as e:
                if wait is None:
                    raise
                self.say(f"  {block}: loading failed ({str(e)[:200]}); trying again in {wait} s")
                time.sleep(wait)

    # --- one block's runs -----------------------------------------------------------------

    def _seed_of(self, hid, block, i):
        """The planting's seed: the same hypothesis, block and strength plant the same way wherever the data sit."""
        return int(hashlib.sha256(f"{hid}:{self.d.block_key(block)}:{i}".encode()).hexdigest()[:12], 16)

    def _trial_key(self, i):
        return f"{i}:{self.d.STRENGTHS[i]!r}"

    def baseline_key(self, block):
        """What a block's plain baseline depends on: its data and the project's trusted code, never a hypothesis."""
        d = self.d
        code = d.code_shas()
        return [FORMAT, code["adapter"], code["worker"], code["depends"], d.CALL_S, d.MEM_GB, sorted(d.IMPORTS),
                self.runtime(), d.SANDBOX, d.block_key(block), d.fingerprint(block)]

    def _baseline_path(self, block):
        return self.d.out / "baseline" / f"{_sha(self.d.block_key(block))}.json"

    def stored_baseline(self, block):
        """The block's plain baseline as kept for every hypothesis (OUT/baseline): its detections on the true
        arrangement and its scores on each control, if kept with the same key; else None."""
        path = self._baseline_path(block)
        try:
            got = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return got["result"] if got.get("key") == self.baseline_key(block) else None

    def _keep_baseline(self, block, result):
        path = self._baseline_path(block)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.stem}.{os.getpid()}.{threading.get_ident()}.part")
        tmp.write_text(json.dumps({"key": self.baseline_key(block), "ran": self.provenance(), "result": result}),
                       encoding="utf-8")
        os.replace(tmp, path)

    def block_tests(self, sources, hid, block, idxs=None, have=None):
        """One block: the detector on the true arrangement and each control, and a trial at each strength of
        `idxs` (all by default). The baseline's plain runs come from OUT/baseline when kept there (they do not
        depend on the hypothesis), else are made here and kept. `have`, a stored result for this block and code:
        only what it lacks is run."""
        t0 = time.monotonic()
        idxs = range(len(self.d.STRENGTHS)) if idxs is None else idxs
        res = dict(have or {}, block=block)
        trials = dict(res.get("trials_by", {}))
        want = [i for i in idxs if self._trial_key(i) not in trials]
        base = self.stored_baseline(block)
        w = self.worker(sources, block)
        try:
            if base is None:
                bp = w.ask({"op": "baseline", "full": True})
                bc = [w.ask({"op": "baseline", "control": i}) for i in range(w.controls)]
                base = {"plain": bp["detections"], "control_scores": [r["scores"] for r in bc]}
                self._keep_baseline(block, base)
                reused = False
            else:
                w.ask({"op": "base_plain", "detections": base["plain"]})
                reused = True
            if "plain" not in res:
                plain = w.ask({"op": "detect"})
                controls = [w.ask({"op": "detect", "control": i}) for i in range(w.controls)]
                res.update(plain=plain["detections"], controls=[r["max_score"] for r in controls],
                           control_scores=[[d["score"] for d in r["detections"]][:MAX_SCORES] for r in controls])
            for i in want:
                trials[self._trial_key(i)] = w.ask({"op": "trial", "strength": self.d.STRENGTHS[i],
                                                    "seed": self._seed_of(hid, block, i)})
        finally:
            w.close()
        self.say(f"  {hid} {block}: {time.monotonic() - t0:.0f} s", flush=True)
        scores = sorted((x["score"] for x in base["plain"]), reverse=True)
        res.update(baseline_plain=scores, baseline_controls=[c[0] if c else None for c in base["control_scores"]],
                   baseline_control_scores=[c[:MAX_SCORES] for c in base["control_scores"]], trials_by=trials,
                   baseline_reused=reused, seconds=round(res.get("seconds", 0) + time.monotonic() - t0, 1))
        return res

    def _complete(self, res, block, idxs):
        """A stored block holds all that is asked of it, and its baseline is still kept."""
        return ("plain" in res and all(self._trial_key(i) in res.get("trials_by", {}) for i in idxs)
                and self.stored_baseline(block) is not None)

    def block_measures(self, sources, block):
        w = self.worker(sources, block, "observation")
        try:
            real = w.ask({"op": "measure"})["value"]
            controls = [w.ask({"op": "measure", "control": i})["value"] for i in range(w.controls)]
        finally:
            w.close()
        self.say(f"  {block}: measured", flush=True)
        return {"block": block, "real": real, "controls": controls}

    def call_blocks(self, record, sources, blocks, role, workers=None, at=None, controls=True):
        """For a project's own kind: `role` on each block, in the true arrangement and every control:
        [{"block", "true", "controls": [...], "true_costs": [...]}], each value as the role returned it (numbers,
        lists, dicts), in block order. With `at`, a function block -> [JSON value, ...], the role is asked once a
        place, in order, in one worker, on the adapter's view(state, plain, key, at) (a stream's moments, each view
        holding nothing later than it): "true" is then the list of its answers. controls=False asks none. Each
        answer's cost (the judged child's wall and CPU seconds) is kept beside it."""
        def ask(w, req):
            got = w.ask(req)
            return got["value"], got.get("cost", {}).get(role)

        def series(w, b, key):
            base = {"op": "call", "role": role, **({} if key is None else {"control": key})}
            got = [ask(w, dict(base, at=x)) for x in at(b)] if at else [ask(w, base)]
            return ([v for v, _ in got] if at else got[0][0]), [c for _, c in got]

        def one(b):
            w = self.worker(sources, b, record)
            try:
                true, costs = series(w, b, None)
                return {"block": b, "true": true, "true_costs": costs,
                        "controls": [series(w, b, i)[0] for i in range(w.controls)] if controls else []}
            finally:
                w.close()
        with ThreadPoolExecutor(max_workers=workers or self.d.WORKERS) as pool:
            return list(pool.map(one, blocks))

    # --- the measures -------------------------------------------------------------------------

    def split(self, done, key):
        """(calibration, held out). CONTROL_SPLIT "arrangement": the even control runs of every block set a
        threshold, the odd ones test it (cheap, for screening: runs of one block share its data, so they are not
        independent). "block": every control run of the even blocks sets it, and one run of each odd block tests
        it, so the runs tested come from different blocks."""
        runs = [b[key] for b in done]
        if self.d.CONTROL_SPLIT == "crossed":
            return [x for r in runs[0::2] for x in r], [_rot(r, j) for j, r in enumerate(runs) if j % 2 and r]
        if self.d.CONTROL_SPLIT == "block":
            return [x for r in runs[0::2] for x in r], [r[0] for r in runs[1::2] if r]
        return [x for r in runs for x in r[0::2]], [x for r in runs for x in r[1::2]]

    def crossed(self, done, key, t, cal_rate, given):
        """CONTROL_SPLIT "crossed": each half of the blocks sets a threshold and the other half tests it, one run of
        each block, the arrangement turning from block to block, so every block is held out once and every
        arrangement is among the runs tested (SungrazerYoke, 22 Dec 2026: the arrangement split set thresholds on
        some arrangements and judged others; the block split held out 5 runs of 10 blocks). (held-out runs, each
        one's threshold.) With the threshold given, every block's run tests it."""
        runs = [b[key] for b in done]
        if given:
            return [_rot(r, j) for j, r in enumerate(runs) if r], [t] * sum(1 for r in runs if r)
        other = stats.threshold([x for r in runs[1::2] for x in r], cal_rate)
        held = [(_rot(r, j), t if j % 2 else other) for j, r in enumerate(runs) if r]
        return [x for x, _ in held], [th for _, th in held]

    def stricter_half(self, done, key, t, cal_rate):
        """The threshold in use under the block and crossed splits: the stricter of the even blocks' (t) and the odd
        blocks'. With the blocks in a fixed order, the even half alone left the same blocks out of every hypothesis's
        threshold (SungrazerYoke, 28 Dec 2026: three autumn blocks, always odd, held the controls' excursions; the
        odd half was the harder in 28 of 29 autumn stages). The false rates are still judged at each half's own."""
        if self.d.CONTROL_SPLIT not in ("block", "crossed"):
            return t
        return max(t, stats.threshold([x for b in done[1::2] for x in b[key]], cal_rate))

    def split_unit(self):
        if self.d.CONTROL_SPLIT == "crossed":
            return "crossed: one control run of each block, judged at the threshold the other half of the blocks set"
        return ("block: one control run of each held-out block" if self.d.CONTROL_SPLIT == "block" else
                "arrangement: the odd control runs of the same blocks (screening: runs of one block are not "
                "independent)")

    def shares(self, done, thr, cut, idxs=None):
        """{strength: (baseline share, detector share, items)} at `idxs` (every strength by default); an item
        either had on the plain data is not counted for it."""
        out = {}
        idxs = list(range(len(self.d.STRENGTHS))) if idxs is None else list(idxs)
        for i in idxs:
            s = self.d.STRENGTHS[i]
            base = det = n = 0
            for b in done:
                for it in b["trials_by"][self._trial_key(i)]["items"]:
                    n += 1
                    det += _found(it["detector"], it["detector_plain"], thr)
                    base += _found(it["baseline"], it["baseline_plain"], cut)
            out[s] = (round(base / max(1, n), 4), round(det / max(1, n), 4), n)
        return out

    def gap(self, sh):
        """The strengths where the detector finds at least GAP_DETECTOR and the baseline at most GAP_BASELINE, and
        the detector's share pooled over that strength and every higher one tested is at least GAP_DETECTOR too. A
        real detector finds no less as a planting grows stronger, so the pooling costs it nothing; one strength's
        trials (10, say) crossing the line by luck, at a detector that finds the same at every strength, no longer
        makes a gap (SignalSearchYoke's x0002, 11 Dec 2026: 0.6, 0.1 and 0.4 at 19, 75 and 300; 11 of 30 pooled)."""
        def pooled(s):
            up = [(d_, n) for t, (_, d_, n) in sh.items() if t >= s and n]
            return sum(d_ * n for d_, n in up) / sum(n for _, n in up)
        return [s for s, (b, d_, n) in sh.items()
                if n and d_ >= self.d.GAP_DETECTOR and b <= self.d.GAP_BASELINE and pooled(s) >= self.d.GAP_DETECTOR]

    def passes_gate(self, verdict):
        g = self.d.FALSE_RATE_GATE
        return g == "record" or (g == "stop_failed" and verdict != "failed") or (g == "must_show" and verdict == "shown")

    def runtime(self):
        """The worker's Python and numpy versions, asked of the domain's interpreter once."""
        if not hasattr(self, "_runtime"):
            got = subprocess.run([self.d.PYTHON, "-c", "import sys, numpy; print(sys.version.split()[0], "
                                  "numpy.__version__)"], capture_output=True, text=True, timeout=120,
                                 creationflags=NO_WINDOW)
            self._runtime = got.stdout.strip() or f"unknown ({got.stderr.strip()[-200:]})"
        return self._runtime

    def stage_key(self, sources, extra=()):
        """Everything a stored block's runs depend on but its own data and a trial's strength (each trial is kept
        by its own): the hypothesis's code, the settings that
        change runs, the adapter, the worker, the engine's code that makes trials and seeds, the DEPENDS files,
        the interpreter and numpy, and the sandbox. Not the domain file as a whole: its words (the brief) change
        no run, and its settings that do are here one by one."""
        d = self.d
        code = d.code_shas()
        return [{r: _sha(s) for r, s in sorted(sources.items())}, FORMAT, code["adapter"],
                code["worker"], TRIAL_CODE, code["depends"], d.CALL_S, d.MEM_GB, sorted(d.IMPORTS), self.runtime(),
                d.SANDBOX, *extra]

    def _blocks_cached(self, folder, stage, sources, blocks, fn, workers):
        """fn(block) for each block, each kept in folder/stages/stage/ with its key and the provenance of its run; a
        block stored with the same key (its code, its files, the settings) is reused, so an interrupted stage
        resumes at the blocks not yet done."""
        base = self.stage_key(sources)
        where = Path(folder) / "stages" / stage
        where.mkdir(parents=True, exist_ok=True)

        def one(b):
            key = base + [self.d.block_key(b), self.d.fingerprint(b)]
            path = where / f"{_sha(self.d.block_key(b))}.json"
            if path.exists():
                got = json.loads(path.read_text(encoding="utf-8"))
                if got.get("key") == key:
                    return got["result"], got["ran"]
            result, ran = fn(b), self.provenance()
            tmp = path.with_suffix(".part")
            tmp.write_text(json.dumps({"key": key, "ran": ran, "result": result}), encoding="utf-8")
            os.replace(tmp, path)
            return result, ran
        with ThreadPoolExecutor(max_workers=workers) as pool:
            got = list(pool.map(one, blocks))
        return [r for r, _ in got], _distinct([p for _, p in got])

    def _recovery_blocks(self, folder, stage, sources, hid, blocks, idxs, workers, plain_from=None):
        """block_tests for each block at `idxs`, kept in folder/stages/stage/ with its key and the provenance of
        each run that added to it: a block kept with the same key is reused, and only the strengths it lacks are
        run (so a screen's trials count in the full test, and an interrupted stage resumes). `plain_from`, another
        stage of the same detector: its runs on the plain data and controls are taken from there, not run again
        (they do not depend on the signal), and only the trials are run."""
        base = self.stage_key(sources)
        where = Path(folder) / "stages" / stage
        where.mkdir(parents=True, exist_ok=True)

        def one(b):
            key = base + [self.d.block_key(b), self.d.fingerprint(b)]
            path = where / f"{_sha(self.d.block_key(b))}.json"
            have, ran = None, []
            if path.exists():
                got = json.loads(path.read_text(encoding="utf-8"))
                if got.get("key") == key:
                    have, ran = got["result"], got["ran"]
            if have is None and plain_from:
                other = Path(folder) / "stages" / plain_from / path.name
                try:
                    got = json.loads(other.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    got = {}
                k = got.get("key") or []
                if k[1:] == key[1:] and (k[0] or {}).get("detector") == key[0].get("detector"):
                    have = {x: v for x, v in got["result"].items() if x in ("plain", "controls", "control_scores")}
            if have is not None and self._complete(have, b, idxs):
                return have, ran
            try:
                res = self.block_tests(sources, hid, b, idxs, have)
            except Contended as e:
                # The limit is wall-clock and the computer is shared (SungrazerYoke, 20 Dec 2026: a detect run went
                # over 300 s while another project's workers ran, its blocks taking 2816 s against about 1330 s).
                # Its CPU time says the code itself was within limit, so the block is run once more; a second
                # time stops the stage as before.
                self.say(f"  {hid} {b}: {e}; the computer was busy, running the block once more")
                time.sleep(CONTENDED_WAIT_S)
                res = self.block_tests(sources, hid, b, idxs, have)
            if res is not have:
                ran = ran + [self.provenance()]
                tmp = path.with_suffix(".part")
                tmp.write_text(json.dumps({"key": key, "ran": ran, "result": res}), encoding="utf-8")
                os.replace(tmp, path)
            return res, ran
        with ThreadPoolExecutor(max_workers=workers) as pool:
            got = list(pool.map(one, blocks))
        return [r for r, _ in got], _distinct([p for _, ps in got for p in ps])

    def _ledger(self, hid, stage, ran, **row):
        models.append(self.LEDGER, {"id": hid, "stage": stage, "utc": _now(), "project": self.d.NAME, "ran": ran,
                                    "analysed": self.provenance(), **row})

    def recovery_stage(self, name, folder, hid, sources, blocks, workers, thr=None, cut=None, idxs=None,
                       screen=False, plain_from=None):
        """Planting and detection on `blocks` at the strengths `idxs` (all by default): threshold and cut (from
        these blocks' calibration controls unless given), false rates on the held-out controls, shares and gap;
        recorded in the ledger. A screen is kept with its class's stage (its trials count there) and is no gate:
        the project's acceptance is not asked of it."""
        idxs = list(range(len(self.d.STRENGTHS))) if idxs is None else list(idxs)
        done, ran = self._recovery_blocks(folder, name, sources, hid, blocks, idxs, workers, plain_from)
        copies = once_each(done)[1]            # flagged and recorded; the statistics still count every run (13 Dec)
        if any(copies.values()):
            self.say(f"  {hid} {name}: control runs repeating an earlier run of their block: {copies}")
        cal, held = self.split(done, "controls")
        bcal, bheld = self.split(done, "baseline_controls")
        given = thr is not None
        cal_rate = self.d.CAL_RATE or self.d.RATE    # stricter than RATE, so a held-out rate can be shown under it
        # t_cal and c_cal, from the even blocks, judge the held-out runs; the threshold in use (t, c) is the stricter
        # of the two halves' (stricter_half), so that every block enters it.
        t_cal = thr if given else stats.threshold(cal, cal_rate)
        c_cal = cut if cut is not None else stats.threshold(bcal, cal_rate)
        t = t_cal if given else self.stricter_half(done, "controls", t_cal, cal_rate)
        c = c_cal if cut is not None else self.stricter_half(done, "baseline_controls", c_cal, cal_rate)
        counts = [stats.over(r, t_cal) for r in self.split(done, "control_scores")[1]]
        bcounts = [stats.over(r, c_cal) for r in self.split(done, "baseline_control_scores")[1]]
        held_t = bheld_t = None
        if self.d.CONTROL_SPLIT == "crossed":
            held, held_t = self.crossed(done, "controls", t_cal, cal_rate, given)
            bheld, bheld_t = self.crossed(done, "baseline_controls", c_cal, cal_rate, cut is not None)
            per_run = [_rot(b["control_scores"], j) for j, b in enumerate(done) if b["control_scores"]]
            counts = [stats.over(r, th) for r, th in zip(per_run, held_t)]
            per_run = [_rot(b["baseline_control_scores"], j) for j, b in enumerate(done) if b["baseline_control_scores"]]
            bcounts = [stats.over(r, th) for r, th in zip(per_run, bheld_t)]
        sh = self.shares(done, t, c, idxs)
        g = self.gap(sh)
        fr = dict(stats.false_rate(held, cal, t_cal, self.d.RATE, counts, held_t), unit=self.split_unit(),
                  calibrated_at=cal_rate)
        # Nothing reported on any run, planted or control: usually a detector that did not run as meant, not a weak idea
        silent = bool(done) and all(x is None for b in done for x in b["controls"]) \
            and not any(x.get("score") is not None for b in done for x in b["plain"]) \
            and all(d_ == 0 for _, d_, _ in sh.values())
        # A threshold on a value several control runs reach exactly, with nothing planted passing it: the score has a
        # ceiling that noise reaches, so nothing can pass (SungrazerYoke x0129, 29 Dec 2026: clipped at 4, every run
        # 8.0; x0077 every run 11.18). One run at a ceiling is not enough: x0141's single 10.0 set its threshold, but its
        # plantings (5.45-7.68) passed none of the other runs either, so it failed on signal
        ctl = [x for b in done for x in b["controls"] if x is not None]
        top = max(ctl, default=None)
        saturated = not silent and top is not None and ctl.count(top) > 1 and t is not None and t >= top \
            and all(d_ == 0 for _, d_, _ in sh.values())
        out = {"blocks": [b["block"] for b in done], "threshold": _finite(t), "threshold_given": given, "silent": silent,
               "saturated": saturated,
               "baseline_cut": _finite(c),
               "halves": {"threshold": [_finite(t_cal), _finite(t)], "baseline_cut": [_finite(c_cal), _finite(c)]},
               "by_strength": {str(s): {"baseline": b, "detector": d_, "items": n} for s, (b, d_, n) in sh.items()},
               "gap": g, "false_rate": fr, "baseline_false_rate": stats.false_rate(bheld, bcal, c_cal, self.d.RATE, bcounts, bheld_t),
               "gate": {"rule": self.d.FALSE_RATE_GATE, "passes": self.passes_gate(fr["verdict"])},
               "true_arrangement_over": sum(1 for b in done for x in b["plain"] if x["score"] > t),
               # Blocks whose control run of each arrangement is over the threshold: one arrangement unlike the real
               # data (SungrazerYoke, 20 Dec 2026: rot180 reversed the stars' drift, and as an odd run sat only in
               # the held-out half, so 9 of 20 held-out runs were over against 1 of 20 calibration runs).
               "over_by_arrangement": [sum(1 for b in done if i < len(b["controls"]) and b["controls"][i] is not None
                                           and b["controls"][i] > t)
                                       for i in range(max((len(b["controls"]) for b in done), default=0))],
               "copied_control_runs": copies,
               "cost": {"block_seconds": [b["seconds"] for b in done],
                        "baseline_reused": sum(1 for b in done if b.get("baseline_reused"))}}
        extra = self.d.project_measures(out, done)
        if extra is not None:
            out["project_measures"] = extra
        if screen:
            out["screen"] = True
        elif not given:
            out["tried"] = self.tried("recovery", hid)
            out["gate"]["project"] = self.d.accept(name, out)
            out["gate"]["passes"] = out["gate"]["passes"] and not out["gate"]["project"]
        self._ledger(hid, f"screen:{name}" if screen else name, ran, blocks=out["blocks"], threshold=out["threshold"],
                     baseline_cut=out["baseline_cut"], strengths=[self.d.STRENGTHS[i] for i in idxs],
                     gap=g, gap_against=self.d.BASELINE, false_rate=fr, baseline_false_rate=out["baseline_false_rate"],
                     gate=out["gate"], project_measures=out.get("project_measures"), copied_control_runs=copies,
                     **({"tried": out["tried"]} if "tried" in out else {}),
                     shas={k: _sha(v) for k, v in sources.items()})
        return out, done

    def observation_stage(self, name, folder, hid, sources, blocks, workers):
        done, ran = self._blocks_cached(folder, name, sources, blocks, lambda b: self.block_measures(sources, b),
                                        workers)
        diffs = [b["real"] - sum(b["controls"]) / len(b["controls"]) for b in done if b["controls"]]
        mean, ci = stats.interval(diffs)
        flat = sum(1 for b in done if b["controls"] and all(x == b["real"] for x in b["controls"]))
        out = {"blocks": [b["block"] for b in done], "real_minus_controls": mean, "interval95": ci,
               "differs": bool(ci and (ci[0] > 0 or ci[1] < 0)), "flat_blocks": flat,
               "nothing_to_measure": bool(done) and flat * 2 > len(done)}
        self._ledger(hid, name, ran, blocks=out["blocks"], real_minus_controls=mean, interval95=ci, flat_blocks=flat,
                     shas={k: _sha(v) for k, v in sources.items()})
        return out

    # --- a hypothesis through its stages --------------------------------------------------

    def read_sources(self, folder, record):
        return {role: (Path(folder) / f"{role}.py").read_text(encoding="utf-8")
                for role in self.d.records()[record]}

    def guarded(self, files, record):
        """Every piece of code refused before it runs, whoever wrote it: [problem, ...]."""
        roles = self.d.records()[record]
        return [f"{role}: {p}" for role, src in files.items()
                for p in guard_mod.guard(src, roles.get(role, "plant"), set(self.d.IMPORTS))]

    def test(self, folder, n_blocks=None, workers=None, search=True, tested_by=None, chosen=None):
        """A hypothesis folder (idea.json and its code) through its stages; its row added to the register. `chosen`,
        a reason, tests it in full even if the screen turns it away: recorded as chosen, apart from the random audits,
        since picking it after seeing its screen is a choice the audit count must not include."""
        self._chosen = chosen
        try:
            with self.busy():
                return self._test(Path(folder), n_blocks, workers or self.d.WORKERS, search, tested_by)
        finally:
            self._chosen = None

    def observation_outcome(self, stages):
        """An observation's outcome from its stages: it differs from controls only when every required class does,
        as a recovery needs a gap in every required class (SungrazerYoke x0075, 24 Dec 2026: a difference in autumn
        alone, not replicated, read "real differs from controls" when the outcome came from the first class)."""
        missing = [c for c in self.d.required if c not in stages]
        if missing:
            raise Failed(f"no {missing[0]} blocks")
        # A measure giving one value in every arrangement on most blocks has nothing to compare: not a tested
        # null (SignalSearchYoke x0013 and x0014, 13 Dec 2026: 0 throughout on 9 of 10 clean blocks)
        measured = [c for c in self.d.required if not stages[c]["nothing_to_measure"]]
        if not measured:
            return "nothing to measure"
        differ = [c for c in measured if stages[c]["differs"]]
        if len(differ) == len(self.d.required):
            return "real differs from controls"
        return f"differs in {', '.join(differ)} only" if differ else "no difference from controls"

    def _test(self, folder, n_blocks, workers, search, tested_by=None):
        n_blocks = n_blocks or self.d.TEST_BLOCKS
        idea = json.loads((folder / "idea.json").read_text(encoding="utf-8"))
        record = idea.get("record", "recovery")
        hid = folder.name
        row = {"id": hid, "utc": _now(), "project": self.d.NAME, "record": record, "idea": idea, "folder": str(folder),
               "stages": {}, "gap_against": self.d.BASELINE, "required": list(self.d.required),
               "replicate": list(self.d.replicate), "false_rate_gate": self.d.FALSE_RATE_GATE, "format": FORMAT,
               "analysed": self.provenance(), **({"tested_by": tested_by} if tested_by else {})}
        t0 = time.monotonic()
        stage = "start"
        try:
            if record not in self.d.records():
                raise Failed(f"unknown record kind {record!r}")
            sources = self.read_sources(folder, record)
            ind = folder / "signal_independent.py"
            stage = "guard"
            problems = self.guarded(sources, record) + (
                [f"independent {p}" for p in guard_mod.guard(ind.read_text(encoding="utf-8"), "plant",
                                                             set(self.d.IMPORTS))] if ind.exists() else [])
            if problems:
                raise Failed("refused: " + "; ".join(problems[:8]))
            row["shas"] = {r: _sha(s) for r, s in sources.items()}
            by_class = {c: self.d.blocks_of(c)[:n_blocks] for c in self.d.CLASSES}
            if record == "reasoning":
                row["outcome"] = "unjudged"
            elif record == "observation":
                for c, blocks in by_class.items():
                    stage = c
                    if blocks:
                        row["stages"][c] = self.observation_stage(c, folder, hid, sources, blocks, workers)
                row["outcome"] = self.observation_outcome(row["stages"])
            elif record in self.d.EXPERIMENTS:
                stage = record
                tried = row["tried"] = self.tried(record, hid)
                got = self.d.EXPERIMENTS[record]["evaluate"](
                    self, {"folder": folder, "hid": hid, "record": record, "sources": sources, "by_class": by_class,
                           "workers": workers, "tried": tried})
                row["stages"].update(got.get("stages", {}))
                row["outcome"] = str(got["outcome"])
                self._ledger(hid, record, None, outcome=row["outcome"], stages=got.get("stages", {}),
                             tried=tried, shas=row["shas"])
            else:
                self._recovery(row, folder, hid, sources, by_class, workers, search)
                stage = row.pop("_stage", stage)
        except Failed as e:
            row.update({"outcome": "failed", "failed_stage": row.pop("_stage", stage), "error": str(e)[-2000:]})
        row["measures"] = measures(row, self.d.CLASSES)
        row["seconds"] = round(time.monotonic() - t0)
        models.append(self.REGISTER, row)
        (folder / "result.json").write_text(json.dumps(row, indent=1), encoding="utf-8")
        self.publish(row)
        self.say(f"{hid}: {row['outcome']}" + (f" (gap at {row['measures']['gap']})" if row["measures"].get("gap")
                                               else "") + f", {row['seconds']} s")
        return row

    def _screened_out(self, row, folder, hid, sources, by_class, workers):
        """The project's SCREEN, if it has one: its strengths on the first blocks of the main class. True when the
        detector's share is under GAP_DETECTOR at every one and the hypothesis is not one of the screened-out kept
        for a full test anyway (one in audit_every, chosen by its id, so the screen's misses can be counted)."""
        sc, c0 = self.d.screen, self.d.CLASSES[0]
        if not sc or not by_class.get(c0):
            return False
        row["_stage"] = "screen"
        st, _ = self.recovery_stage(c0, folder, hid, sources, by_class[c0][:sc["blocks"]], workers,
                                    idxs=sc["idxs"], screen=True)
        out = all(v["detector"] < self.d.GAP_DETECTOR for v in st["by_strength"].values())
        # A hand-chosen full test is never also a random draw: a copy's id is arbitrary, and counting it as an
        # audit would bias the audit count (x0144_new-chosen's id landed in the 1-in-5 slot, 30 Dec 2026).
        chosen = getattr(self, "_chosen", None) if out else None
        audited = bool(out and not chosen and sc["audit_every"] and int(_sha(hid), 16) % sc["audit_every"] == 0)
        row["screen"] = dict(st, screened_out=out, audited=audited, **({"chosen": chosen} if chosen else {}))
        return out and not audited and not chosen

    def _recovery(self, row, folder, hid, sources, by_class, workers, search):
        d = self.d
        thrs, cuts, passed, verdicts = {}, {}, {}, {}
        if self._screened_out(row, folder, hid, sources, by_class, workers):
            row["outcome"] = ("screened out (not fully tested): the detector reported nothing on any run, planted "
                              "or control; check that it ran as meant" if row["screen"].get("silent") else
                              "screened out (not fully tested): detector saturated, control runs reached "
                              f"{row['screen']['threshold']:g} exactly and nothing planted passed it, so the threshold "
                              "sat on the score's ceiling and the screen measured that ceiling, not the idea"
                              if row["screen"].get("saturated") else
                              f"screened out (not fully tested): the detector found under {d.GAP_DETECTOR:.0%} at "
                              f"every screen strength")
            return
        for c, blocks in by_class.items():
            row["_stage"] = c
            if not blocks:
                if c in d.required:
                    raise Failed(f"no {c} blocks, and the project requires a gap there")
                continue
            st, _ = self.recovery_stage(c, folder, hid, sources, blocks, workers)
            row["stages"][c] = st
            thrs[c] = st["threshold"] if st["threshold"] is not None else -math.inf
            cuts[c] = _cut_of(st)
            verdicts[c] = st["false_rate"]["verdict"]
            passed[c] = bool(st["gap"]) and st["gate"]["passes"]
            if c in d.required and not passed[c]:
                break
        no_gap = [c for c in d.required if c in row["stages"] and not row["stages"][c]["gap"]]
        gated = [c for c in d.required if c in row["stages"] and c not in no_gap and not passed.get(c)]
        if no_gap:
            row["outcome"] = "no gap" if no_gap == [d.CLASSES[0]] else f"no gap in {', '.join(no_gap)}"
            return
        refused = [c for c in gated if row["stages"][c]["gate"].get("project")]
        if refused:
            row["outcome"] = "gap, but the project does not accept it in " + "; ".join(
                f"{c} ({row['stages'][c]['gate']['project']})" for c in refused)
            return
        if gated:
            row["outcome"] = "gap, but its false rate " + ("failed" if d.FALSE_RATE_GATE == "stop_failed" else
                                                           "is not yet shown") + f" in {', '.join(gated)}"
            return
        if d.reference is not None:
            row["_stage"] = "reference"
            ref = self.reference_tests(folder, hid, sources, by_class, thrs, cuts, workers)
            row["stages"]["reference"] = ref
            missed = [c for c, st in ref.items() if not st["gap"]]
            if missed and d.REFERENCE_GATE == "must_gap":
                row["outcome"] = f"{MISSED_REFERENCE} in {', '.join(missed)}"
                return
        row["_stage"] = "independent"
        ind = folder / "signal_independent.py"
        if not d.replicate:
            row["stages"]["independent"] = {"status": "not asked: the project replicates nowhere (REPLICATE empty)"}
            counted = {}
        elif not ind.exists():
            row["stages"]["independent"] = {"status": "pending: no independent signal.py yet"}
            counted = None
        else:
            alt = dict(sources, signal=ind.read_text(encoding="utf-8"))
            counted = {}
            for c in d.replicate:
                st2 = self.recovery_stage(f"independent_{c}", folder, hid + ":independent", alt, by_class[c], workers,
                                          thr=thrs[c], cut=cuts[c])[0]
                counted[c] = [s for s in row["stages"][c]["gap"] if s in st2["gap"]]
                row["stages"][f"independent_{c}"] = dict(st2, counted_gap=counted[c], signal_sha=_sha(alt["signal"]))
            row["stages"]["independent"] = {"counted_gap": counted}
        row["_stage"] = "cross"
        row["cross"] = self.cross_tests(hid, sources, thrs[d.CLASSES[0]], workers)
        if counted is None:
            row["outcome"] = "gap, awaiting an independent version"
        elif counted and not all(counted.values()):
            row["outcome"] = "gap not confirmed by the independent version in " + \
                ", ".join(c for c, v in counted.items() if not v)
        elif search:
            row["_stage"] = "search"
            ok = {c: t for c, t in thrs.items() if row["stages"][c]["gate"]["passes"]
                  and (d.SEARCH == "all" or row["stages"][c]["gap"])}
            row["stages"]["search"] = self.search(hid, sources, ok, workers, replicated=set(counted))
            plain = "" if counted else ", unreplicated"
            row["outcome"] = f"gap{plain}, leads (exploratory)" if row["stages"]["search"]["n_leads"] else \
                f"gap{plain}, nothing over the threshold"
        else:
            row["outcome"] = "gap, not searched"
        row.pop("_stage", None)

    def search(self, hid, sources, thrs, workers=None, replicated=()):
        """The detector on every block of each class in `thrs`, in the true arrangement, at that class's threshold.
        Each lead says its class and whether the gap was replicated there (a class searched but not in REPLICATE
        is not)."""
        skipped = {c: len(self.d.blocks_of(c)) for c in self.d.CLASSES if c not in thrs}
        todo = [(b, thrs[c], c) for c in self.d.CLASSES if c in thrs for b in self.d.blocks_of(c)]

        def one(job):
            b, thr, cls = job
            w = self.worker({"detector": sources["detector"]}, b)
            try:
                dets = w.ask({"op": "detect"})["detections"]
            finally:
                w.close()
            return [{"block": b, "class": cls, "replicated": cls in replicated, "exploratory": True, **x}
                    for x in dets if x["score"] > thr]
        with ThreadPoolExecutor(max_workers=workers or self.d.WORKERS) as pool:
            leads = sorted((x for got in pool.map(one, todo) for x in got), key=lambda x: -x["score"])
        self.say(f"  {hid}: searched {len(todo)} blocks, {len(leads)} over the threshold"
                 + (f"; not searched: {skipped}" if skipped else ""))
        self._ledger(hid, "search", [self.provenance()], blocks=len(todo), thresholds=thrs, not_searched=skipped,
                     leads=len(leads), exploratory=True)
        if leads:
            self.ask_question("explain-observation", f"leads:{hid}", [hid],
                              f"{hid}'s detector, at its threshold, passed {len(leads)} places in the plain data of "
                              f"{len(todo)} blocks (exploratory). The strongest: " + json.dumps(leads[:20])
                              + ". What could they be? Propose hypotheses that would tell.", {"leads": len(leads)})
        by_block = {}                     # every block's count and best, whatever MAX_LEADS keeps (x0011: 263 leads)
        for x in leads:
            k = str(x["block"])
            if k not in by_block:
                by_block[k] = {"class": x["class"], "count": 0, "best": x}
            by_block[k]["count"] += 1
        return {"blocks": len(todo), "thresholds": thrs, "not_searched": skipped, "n_leads": len(leads),
                "by_block": by_block,
                "replicated_in": sorted(replicated), "unreplicated_searched": sorted(set(thrs) - set(replicated)),
                "leads": leads[:MAX_LEADS], "exploratory": True}

    def reference_tests(self, folder, hid, sources, by_class, thrs, cuts, workers):
        """The detector, at its own threshold and cut, on the project's REFERENCE planting (a signal.py the project
        wrote, like what it truly wants found) in each required class: {class: stage}. Every hypothesis meets the
        same plantings (seeded as "reference", not by the hypothesis), and the detector's plain and control runs
        come from its own stage. A detector can pass on shapes it planted itself while finding nothing the project
        is after (SungrazerYoke, 18 Dec 2026: four ideas with gaps on their own faint shapes, none of which added a
        reported comet)."""
        alt = dict(sources, signal=self.d.reference)
        bad = self.guarded({"signal": alt["signal"]}, "recovery")
        if bad:
            raise Failed(f"the project's REFERENCE signal is refused by the guard: {bad}")
        out = {}
        for c in self.d.required:
            st = self.recovery_stage(f"reference_{c}", folder, "reference", alt, by_class[c], workers,
                                     thr=thrs[c], cut=cuts[c], plain_from=c)[0]
            out[c] = dict(st, signal_sha=_sha(alt["signal"]))
        return out

    def cross_tests(self, hid, sources, thr, workers=None):
        """This detector on the planted signals of up to CROSS_MAX earlier recoveries: {other: {strength: shares}}."""
        others = [r for r in self.register() if r.get("record") == "recovery" and r["id"] != hid
                  and r.get("outcome") != "failed" and Path(r.get("folder", "")).joinpath("signal.py").exists()]
        blocks = self.d.blocks_of(self.d.CLASSES[0])[:CROSS_BLOCKS]
        got = {}
        for r in others[-CROSS_MAX:]:
            alt = dict(sources, signal=(Path(r["folder"]) / "signal.py").read_text(encoding="utf-8"))
            if self.guarded({"signal": alt["signal"]}, "recovery"):
                continue
            with ThreadPoolExecutor(max_workers=workers or self.d.WORKERS) as pool:
                done = list(pool.map(lambda b: self.block_tests(alt, f"{hid}x{r['id']}", b), blocks))
            cut = _cut_of(r.get("stages", {}).get(self.d.CLASSES[0], {}))
            got[r["id"]] = {str(s): {"baseline": b, "detector": d_}
                            for s, (b, d_, _) in self.shares(done, thr, cut).items()}
            own = r.get("stages", {}).get(self.d.CLASSES[0], {}).get("by_strength", {})
            hits = [s for s, v in got[r["id"]].items() if v["detector"] >= SURPRISE_DETECTOR
                    and own.get(s, {}).get("baseline", 1.0) <= SURPRISE_BASELINE]
            if hits:
                self.ask_question("explain", f"explain:{hid}:{r['id']}", [hid, r["id"]],
                                  f"The detector of {hid} finds the signal of {r['id']} at strengths {hits}, where "
                                  f"the project's baseline finds {r['id']}'s signal in at most a fifth. Why do these "
                                  "share a property? Propose the hypothesis that explains it.",
                                  {"cross": got[r["id"]], "own": own})
        if got:
            matrix = json.loads(self.CROSS.read_text(encoding="utf-8")) if self.CROSS.exists() else {}
            matrix.setdefault(hid, {}).update(got)
            self.CROSS.parent.mkdir(parents=True, exist_ok=True)
            self.CROSS.write_text(json.dumps(matrix, indent=1), encoding="utf-8")
            self._ledger(hid, "cross", [self.provenance()], blocks=blocks, threshold=_finite(thr), signals=list(got))
        return got

    def tried(self, record, hid):
        """How many hypotheses of a kind have been tried, this one (`hid`) included, for a bar that rises with
        the number of draws: {"kind": n, "class": {cls: n}}. Every row of the kind counts that reached the data (a
        screened-out one too, since a screen is a draw from the same pool, and one that failed after it had run on
        any block, since what it showed before failing may have shaped what came next); only one refused before
        it ran (an unreadable answer, the guard, the project's feasible()) is left out. A hypothesis counts once, since its independent
        version is a stage of its row; it counts in a class when it looked at that class's data (a stage named by
        the class, the screen, which runs on the main class, or the class it failed in)."""
        hid = hid.split(":")[0]
        before = {"start", "answer", "guard", "feasible"}
        rows = [r for r in self.register() if r.get("record", "recovery") == record and r["id"] != hid
                and not (r.get("outcome") == "failed" and r.get("failed_stage") in before)]
        c0 = self.d.CLASSES[0]
        looked = lambda r, c: (c in r.get("stages", {}) or (c == c0 and ("screen" in r or r.get("failed_stage") ==
                                                                          "screen")) or r.get("failed_stage") == c)
        return {"kind": len(rows) + 1, "class": {c: sum(1 for r in rows if looked(r, c)) + 1 for c in self.d.CLASSES}}

    # --- the register, questions and what is published -------------------------------------

    def register(self):
        """One row a hypothesis: its last test, with the notes added since (critic, lessons) merged in."""
        rows, notes = {}, []
        for r in _jsonl(self.REGISTER):
            (notes.append(r) if "update_of" in r else rows.__setitem__(r["id"], r))
        for n in notes:
            if n["update_of"] in rows:
                rows[n["update_of"]].setdefault("notes", {}).update(
                    {k: v for k, v in n.items() if k not in ("update_of", "utc")})
        for r in rows.values():
            if r.get("record") == "reasoning" and r.get("outcome") != "failed" and "plausibility" in r.get("notes", {}):
                r["outcome"] = "argued" if r["notes"]["plausibility"] >= 3 else "argued against"
            owed = None if r.get("notes", {}).get("superseded_by") else owed_follow_up(r)
            if owed:
                r["follow_up_owed"] = owed
        return list(rows.values())

    def note(self, hid, **fields):
        models.append(self.REGISTER, {"update_of": hid, "utc": _now(), **fields})
        if "lessons" in fields:
            row = next((r for r in self.register() if r["id"] == hid), None)
            if row:
                self.publish(row)

    def _scrub(self, text):
        """Free text made safe to publish: this project's block names and paths taken out."""
        text = str(text or "")
        for c in self.d.CLASSES:
            for b in self.d.blocks_of(c):
                for name in {b, self.d.block_key(b)}:
                    if len(name) > 2:
                        text = text.replace(name, "[a block]")
        return re.sub(r"(?:[A-Za-z]:)?[\\/][\w.\-\\/]{6,}", "[a path]", text)

    def publish(self, row):
        """The hypothesis in words, for other projects' proposers, when the project publishes (PUBLISH): its idea,
        outcome (a negative one too; not a code failure), measures and its proposer's interpretation, marked as
        such, with where it came from. Never data, blocks, leads or paths."""
        if not self.d.PUBLISH or row.get("outcome") in (None, "failed"):
            return
        i, n = row.get("idea", {}), row.get("notes", {})
        models.append(FINDINGS, {
            "project": self.d.NAME, "id": row["id"], "utc": _now(), "record": row.get("record"),
            "name": self._scrub(i.get("name"))[:200], "idea": self._scrub(i.get("idea"))[:1200],
            "assumption_broken": self._scrub(i.get("assumption_broken"))[:300], "outcome": row.get("outcome"),
            "measures": {k: v for k, v in row.get("measures", {}).items() if k != "leads"},
            "evidence": f"outcome and measures: measured on {self.d.NAME}'s own data by its engine; not shown "
                        "anywhere else",
            "interpretation": self._scrub(n.get("lessons"))[:800] if n.get("numbers_match") else None,
            "source": {"register_id": row["id"], "common": (row.get("analysed") or {}).get("common"),
                       "shas": row.get("shas")}})

    def others_text(self, last=12):
        """Other projects' latest published findings, if this project receives them (RECEIVE)."""
        if not self.d.RECEIVE:
            return "(this project does not take other projects' findings)"
        latest = {}
        for f in _jsonl(FINDINGS):
            if f["project"] != self.d.NAME:
                latest[(f["project"], f["id"])] = f
        rows = list(latest.values())[-last:]
        return "\n".join(f"- {f['project']} {f['id']} [{f.get('record')}] {f.get('name')}: {f.get('idea', '')[:300]} "
                         f"Measured on {f['project']}'s data: {f.get('outcome')}."
                         + (f" Its proposer's interpretation (provisional): {f['interpretation'][:300]}"
                            if f.get("interpretation") else "") for f in rows) or "(none yet)"

    def ask_question(self, kind, qid, parents, text, trigger):
        if any(q["qid"] == qid for q in _jsonl(self.QUESTIONS)):
            return
        models.append(self.QUESTIONS, {"qid": qid, "kind": kind, "parents": parents, "text": text,
                                       "trigger": trigger, "utc": _now()})

    def open_question(self, kind, rows):
        answered = {r.get("idea", {}).get("question") for r in rows}
        return next((q for q in _jsonl(self.QUESTIONS) if q["kind"] == kind and q["qid"] not in answered), None)

    def replication_only(self):
        """A project whose cycle is replications alone gets no other kind: with no finding left, it stops."""
        return bool(self.d.KINDS) and set(self.d.KINDS) == {"replicate"}

    def open_replications(self, cell, rows, n):
        """Up to n of the project's findings to replicate that no request has taken: not answered in the register
        and not given to an earlier cell (whose requests may still be unanswered)."""
        taken = {r.get("idea", {}).get("question") for r in rows if isinstance(r.get("idea"), dict)}
        folder = self.d.out / "cells"
        for f in sorted(folder.glob("*.json")) if folder.exists() else ():
            if int(f.stem) != cell:
                taken |= {q["qid"] for q in json.loads(f.read_text(encoding="utf-8")).get("replications", [])}
        return [q for q in _jsonl(self.QUESTIONS) if q["kind"] == "replicate" and q["qid"] not in taken][:n]

    def queue_domain_questions(self):
        for q in self.d.questions():
            self.ask_question("explain-observation", q["qid"], [], q["text"], q.get("trigger", {}))
        for q in self.d.replications():
            self.ask_question("replicate", f"rep:{q['rid']}", [], q["text"], {"source": q.get("source", "")})

    # --- requests to a model ---------------------------------------------------------------

    def brief(self):
        d = self.d
        imports = ", ".join(sorted(d.IMPORTS))
        own = "".join(f"\n- \"{k}\": {v.get('describe', '')}" for k, v in d.EXPERIMENTS.items())
        return f"""{d.BRIEF_INTRO}

## The data

{d.BRIEF_DATA}

## Kinds of proposal

- "recovery": code that plants something and code that detects it. The engine plants it at strengths
  {d.STRENGTHS[0]} to {d.STRENGTHS[-1]} (in your units: make 10 roughly 'just detectable to a good detector')
  and runs {d.BASELINE} and your detector, which knows nothing of what was planted. Your detector's threshold is
  set on the plain data in control arrangements (at most {d.CAL_RATE or d.RATE} of those runs over it), and its false rate is
  then measured on other control runs it was not set on. A gap is a strength where your detector finds at least
  {d.GAP_DETECTOR:.0%} and the project's method at most {d.GAP_BASELINE:.0%}, each thresholded for the same target false rate. It must
  show in: {", ".join(d.required)}. Another model then writes its own version of your signal from your words
  alone (so write the idea precisely), and the gap counts only if your detector finds that version too; then
  your detector searches the real data, and what it finds is an exploratory lead.{d.reference is not None and (
  " Your detector is also run, at its own threshold, on the project's own reference planting (what it most wants"
  " found) in " + ", ".join(d.required) + (": it must show a gap there too." if d.REFERENCE_GATE == "must_gap"
  else "; how it does there is recorded beside your result.")) or ""}
- "observation": code that measures one number on the plain data, nothing planted, for a property you think
  worth knowing; the result is that number in the true arrangement less its mean over the control arrangements,
  with an interval.
- "reasoning": no code: an argument, judged by a critic. It can be argued, never supported: to be supported it
  must become a computation the engine runs.{own}

All outcomes are kept, and later proposers read them. A detector that fires everywhere gets a high threshold and
finds nothing; so does a score with a ceiling that noise reaches (clipped or saturating), since every control run
then ties at the ceiling: a score must be able to exceed what noise reaches. A signal the project's method finds
too shows no gap.

## The code

{d.BRIEF_CODE}

Each call has {d.CALL_S} s of CPU and {d.MEM_GB} GB; leave room, since later stages plant other versions and a call
over its time fails the whole hypothesis. Imports allowed: {imports}. No files, no network, no state
kept between calls.

## What makes a good proposal

{d.BRIEF_GOOD}
"""

    def answer_format(self):
        recs = self.d.records()
        code = "; ".join(f"for {'a' if k[0] not in 'aeiou' else 'an'} {k}, " +
                         " and ".join(f"a ```python {r} block" for r in roles) for k, roles in recs.items() if roles)
        shown = "recovery" if recs.get("recovery") else next((k for k, v in recs.items() if v), None)
        example = "\n\n".join(f"```python {r}\n...\n```" for r in recs.get(shown) or ())
        unit = ',\n "strength_unit": "for a recovery: what strength 1 means"' if "recovery" in recs else ""
        article = "an" if shown and shown[0] in "aeiou" else "a"
        fence = (f" The role's name goes on the fence line\nitself, after `python`, for {article} {shown}:\n\n"
                 f"{example}\n") if shown else "\n"
        return f"""
## Your answer

First a JSON block:

```json
{{"record": "{shown or next(iter(recs), '')}", "name": "a few words",
 "idea": "what it is, precisely enough for someone else to write the code from it",
 "assumption_broken": "which assumption of the project's method it breaks",
 "why_real": "why something might produce it", "prior_art": "what you know of that is close, or 'none known'"{unit}}}
```

The "record" is exactly one word, one of: {', '.join(recs)}.

then, each whole: {code}; for reasoning, the argument in plain text.{fence}{ONE_REPLY}"""

    def plan_request(self, n, rows=None):
        """The n-th request (numbered from 1, as x0001 is), from a balanced design: within each cell of
        2 x len(PROPOSERS) requests, every proposer is
        asked once with the register and once without, all for the same task, so neither the model nor the task is
        tied to the memory. The cell is fixed at its first request and kept (OUT/cells): its kind, viewpoint,
        assumption, parents, question, the memory shown and the parents' text, as they were then, so results that
        come in during the cell change nothing in it; and the order of its conditions is shuffled by its number and
        recorded. A strategy that learns would replace this function and nothing else: the tests, thresholds and
        gates are never the models'."""
        p = len(self.d.PROPOSERS)
        if n < 1:
            raise ValueError(f"requests are numbered from 1, not {n}")
        cell, position = divmod(n - 1, 2 * p)          # requests 1 to 2p are cell 0, in its order
        path = self.d.out / "cells" / f"{cell:05d}.json"
        if path.exists():
            frozen = json.loads(path.read_text(encoding="utf-8"))
        else:
            frozen = self._freeze_cell(cell, self.register() if rows is None else rows)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            tmp.write_text(json.dumps(frozen), encoding="utf-8")
            os.replace(tmp, path)
        who, sees = frozen["order"][position]
        if self.d.MEMORY == "register":                 # the project measures no memory: every request sees it
            sees = True
        if frozen["kind"] == "replicate":               # each request of a replication cell has its own finding
            reps = frozen.get("replications", [])
            if position >= len(reps) and self.replication_only():
                raise Failed("no finding left to replicate (KINDS asks only for replications)")
            frozen = dict(frozen, kind="replicate" if position < len(reps) else "new",
                          question=reps[position] if position < len(reps) else None)
        return dict(frozen, sees=sees, memory="full" if sees else ("parents" if frozen["parents"] else "none"),
                    proposer=self.d.PROPOSERS[who], position=position, cell=cell)

    def _freeze_cell(self, cell, rows):
        # A hypothesis re-judged as a copy (its notes' superseded_by naming the copy) shows once, as the copy: it is
        # neither in the memory, nor a parent, nor a question's subject (SungrazerYoke, 22 Dec 2026). The register
        # keeps it.
        rows = [r for r in rows if not r.get("notes", {}).get("superseded_by")]
        p = len(self.d.PROPOSERS)
        with_gap = [r for r in rows if r.get("measures", {}).get("gap")]
        # One stopped for missing the project's reference signal is built on only when nothing else has a gap:
        # mutating it moved away from what the reference measures (SungrazerYoke, four comae in a row, 20 Dec 2026).
        with_gap = [r for r in with_gap if not str(r.get("outcome")).startswith(MISSED_REFERENCE)] or with_gap
        failed = [r for r in rows if r.get("outcome") == "failed" or str(r.get("outcome")).startswith("no gap")]
        kinds = tuple(self.d.KINDS) if self.d.KINDS else KINDS
        kind = kinds[cell % len(kinds)]
        replications = self.open_replications(cell, rows, 2 * p) if kind == "replicate" else []
        if kind == "replicate" and not replications:
            if self.replication_only():
                raise Failed("no finding left to replicate (KINDS asks only for replications)")
            kind = "new"
        question = self.open_question(kind, rows) if kind in ("explain", "explain-observation") else None
        if kind in ("explain", "explain-observation") and question is None:
            kind = "new"
        if kind in ("mutate", "combine") and not with_gap or kind == "revisit" and not failed:
            kind = "new"
        if kind == "combine" and len(with_gap) < 2:
            kind = "mutate"
        parents = []
        if kind == "mutate":
            parents = [with_gap[cell % len(with_gap)]]
        elif kind == "combine":
            a = cell % len(with_gap)
            parents = [with_gap[a], with_gap[(a + 1) % len(with_gap)]]
        elif kind == "revisit":
            parents = [failed[cell % len(failed)]]
        elif question:
            by_id = {r["id"]: r for r in rows}
            parents = [by_id[h] for h in question["parents"] if h in by_id]
        order = [[i, s_] for i in range(p) for s_ in (True, False)]
        random.Random(f"cell {cell}").shuffle(order)
        memory = "".join(["\n## Every hypothesis tested so far (measured by the engine)\n\n", register_text(rows),
                          "\n\n## The proposers' interpretations of their results (provisional: the outcome and gap "
                          "they state match the measurements; their reasons are untested)\n\n", lessons_text(rows),
                          "\n\n## The critics' notes (arguments, not evidence)\n\n", self._critics(),
                          "\n\n## From other projects (measured on their own data: an idea may carry over, a result "
                          "does not)\n\n", self.others_text(), "\n"])
        parents_text = "".join(f"\n## Hypothesis {i + 1}: {q['id']}, {q.get('outcome')}\n\n```json\n"
                               f"{json.dumps(q.get('idea', {}), indent=1)}\n```\n\nMeasured: {register_text([q])}\n\n"
                               + self._code_block(q) for i, q in enumerate(parents))
        return {"kind": kind, "viewpoint": self.d.VIEWPOINTS[cell % len(self.d.VIEWPOINTS)],
                "assumption": self.d.ASSUMPTIONS[assumption_index(cell, len(self.d.VIEWPOINTS),
                                                                  len(self.d.ASSUMPTIONS))], "parents": [q["id"] for q in parents],
                "question": question, "replications": replications, "order": order, "memory_text": memory, "parents_text": parents_text,
                "register_ids": [r["id"] for r in rows], "frozen_utc": _now()}

    @staticmethod
    def earlier_in_cell(plan, rows):
        """The hypotheses proposed earlier in the same cell, by name and idea only, so no cell holds one idea twice
        (Tradingbots, 12 Dec 2026: two requests of one cell gave one idea). Every request of the cell is shown them,
        with or without the register, since they carry no result and so leave the memory's balance as it was."""
        return sorted((r for r in rows if isinstance(r.get("idea"), dict) and r["idea"].get("cell") == plan["cell"]
                       and r["idea"].get("request", "hypothesis") == "hypothesis"
                       and r["idea"].get("position", plan["position"]) < plan["position"]),
                      key=lambda r: r["idea"]["position"])

    def _code_block(self, r):
        f = Path(r["folder"])
        return "".join(f"```python {role}\n{(f / (role + '.py')).read_text(encoding='utf-8')}```\n\n"
                       for role in self.d.records().get(r.get("record", "recovery"), {}) if (f / (role + ".py")).exists())

    def request(self, n, rows=None):
        """The n-th request's text, from its cell as it was fixed, and what to record of it."""
        plan = self.plan_request(n, rows)
        kind, view, broken, sees, question = (plan[k] for k in ("kind", "viewpoint", "assumption", "sees", "question"))
        parts = [self.brief()]
        if sees:
            parts.append(plan["memory_text"])
        parts.append(plan["parents_text"])
        earlier = self.earlier_in_cell(plan, self.register() if rows is None else rows)
        if earlier:
            parts.append("\n## Already proposed in this cell (names and ideas only: their results are not shown)\n\n"
                         + "".join(f"- {r['id']}, {r['idea'].get('name', '')}: {r['idea'].get('idea', '')}\n"
                                   for r in earlier))
        task = {"new": f"Propose a new hypothesis, thinking from {view}. Break this assumption if you can: {broken}."
                       + (" Do not repeat any hypothesis above." if sees else
                          " You are not shown what others proposed: think from scratch."),
                "mutate": "Hypothesis 1 showed a gap. Propose a variant that would widen it or make its detector "
                          "find the signal at lower strength, or a nearby signal it would also cover.",
                "combine": "Hypotheses 1 and 2 each showed a gap. Propose one hypothesis joining what each covers.",
                "revisit": "Hypothesis 1 failed or showed no gap. Say why, from its numbers, and propose what it "
                           "should have been, or the idea it points to instead.",
                "explain": (question or {}).get("text", "") + " Your hypothesis is linked to both.",
                "explain-observation": (question or {}).get("text", ""),
                "replicate": ("Write this published finding as one hypothesis, as its source states it: its rule, "
                              "holding period and thresholds, on this project's data. Do not improve, vary or "
                              "combine it; where this project's setting differs from the source's, say so in "
                              f"\"idea\". The finding: {(question or {}).get('text', '')} Source: "
                              f"{(question or {}).get('trigger', {}).get('source', 'not given')}.")}[kind]
        if earlier:
            task += (" Make it different in substance from every hypothesis under \"Already proposed in this cell\":"
                     " not the same signal or detector reworded or retuned.")
        parts.append(f"\n## This request ({kind})\n\n{task}\n{self.answer_format()}")
        meta = {"kind": kind, "viewpoint": view, "assumption_key": broken, "parents": plan["parents"],
                "saw_register": sees, "memory": plan["memory"], "proposer": plan["proposer"], "cell": plan["cell"],
                "position": plan["position"], "cell_shown": [r["id"] for r in earlier], "memory_sha": _sha(plan["memory_text"]) if sees else None,
                **({"question": question["qid"], "trigger": question["trigger"]} if question else {})}
        text = "".join(parts)
        meta["request_sha"] = _sha(text)
        return text, meta

    def independent_request(self, row):
        i = row.get("idea", {})
        words = {k: i.get(k) for k in ("name", "idea", "why_real", "strength_unit") if i.get(k)}
        return (f"{self.brief()}\n## Your task\n\nAnother proposer described the signal below. Write your own "
                "signal.py for it, from this description alone: plant(view, rng, strength), as above, at a random "
                f"place, saying where. Do not write a detector.\n\n```json\n{json.dumps(words, indent=1)}\n```\n\n"
                "Answer with one ```python signal block.\n" + ONE_REPLY)

    @staticmethod
    def lessons_request(row):
        fields = {k: row.get(k) for k in ("outcome", "measures", "stages", "failed_stage", "error")}
        has_gap = "gap" in (row.get("measures") or {})
        ask = ('{"outcome": "the outcome above, exactly", "gap": [the gap strengths above], "lessons": "at most 120 '
               'words"}. The first two are checked' if has_gap else
               '{"outcome": "the outcome above, exactly", "lessons": "at most 120 words"}. The outcome is checked')
        return (f"Your hypothesis {row['id']} ({row.get('idea', {}).get('name', '')}) was tested. The measurements:"
                f"\n\n```json\n{fitted(fields, 12000)}\n```\n\nWrite what later proposers should learn "
                f"from it. Answer with one JSON block: {ask} against the measurements; the lessons are kept as your "
                "interpretation, not as a finding.\n" + ONE_REPLY)

    def _critics(self):
        notes = sorted(self.NOTES.glob("critic_*.md")) if self.NOTES.exists() else []
        out = []
        for i, p in enumerate(notes):
            body = "\n".join(x for x in p.read_text(encoding="utf-8").splitlines() if not x.startswith("<!--"))
            out.append(body[:3000] if i >= len(notes) - 3 else f"- {p.stem}: {body.strip()[:300]}")
        return "\n".join(out) or "(no critic yet)"

    def critic_request(self, row):
        return (f"{self.brief()}\n## The hypothesis to criticise: {row['id']}, {row.get('outcome')}\n\n```json\n"
                f"{json.dumps(row.get('idea', {}), indent=1)[:20000]}\n```\n\nMeasured: {register_text([row])}\n\n"
                f"{self._code_block(row)}## Your task\n\nArgue that it is wrong or not new: is the idea published "
                "(name what you find with a reference you are sure of)? Is it implausible? Does the project's method "
                "in fact cover it, and the gap come from how the planting or the detector was written? Is the "
                "detector finding its own planting's artefact rather than the thing itself? Then say what would make "
                "it convincing. No code. At most 400 words, then one JSON block: "
                '{"plausibility": 1 to 5, "prior_art": "published", "close" or "none found", "references": [...]}.\n'
                "\nYou cannot run code, and you reply once: that reply must hold the whole answer.\n")

    # --- taking answers in -------------------------------------------------------------------

    def take(self, answer, name, meta, test=True, request=None):
        """An answer kept whole, beside the request it answered, its hypothesis extracted and guarded, written to its
        folder and tested."""
        folder = self.HYP / name
        folder.mkdir(parents=True, exist_ok=True)
        if request is not None:
            (folder / "request.md").write_text(request, encoding="utf-8")
        (folder / "answer.md").write_text(answer, encoding="utf-8")
        got = extract(answer, self.d.records())
        if isinstance(got, str):
            row = {"id": name, "utc": _now(), "idea": meta, "outcome": "failed", "failed_stage": "answer",
                   "error": got, "folder": str(folder)}
            models.append(self.REGISTER, row)
            self.say(f"{name}: {got}")
            return row
        idea, files = got
        idea = dict(idea, **meta)
        (folder / "idea.json").write_text(json.dumps(idea, indent=1), encoding="utf-8")
        for role, src in files.items():
            (folder / f"{role}.py").write_text(src, encoding="utf-8")
        problems = self.guarded(files, idea["record"])
        if problems:
            row = {"id": name, "utc": _now(), "record": idea["record"], "idea": idea, "outcome": "failed",
                   "failed_stage": "guard", "error": "refused: " + "; ".join(problems[:8]), "folder": str(folder)}
            models.append(self.REGISTER, row)
            self.say(f"{name}: refused ({'; '.join(problems[:5])})")
            return row
        why = self.not_feasible(idea["record"], idea, files)
        if why:
            row = {"id": name, "utc": _now(), "record": idea["record"], "idea": idea, "outcome": "failed",
                   "failed_stage": "feasible", "error": f"not feasible: {why}", "folder": str(folder)}
            models.append(self.REGISTER, row)
            self.say(f"{name}: not feasible ({why[:200]})")
            return row
        return self.test(folder) if test else None

    def _answer_problems(self, answer, meta=None):
        """Why take() would not test an answer (unreadable, refused by the guard, or not feasible by the project's
        own check), [] when it would."""
        got = extract(answer, self.d.records())
        if isinstance(got, str):
            return [got]
        idea, files = got
        problems = self.guarded(files, idea["record"])
        if problems:
            return problems
        why = self.not_feasible(idea["record"], dict(idea, **(meta or {})), files)
        return [f"not feasible: {why}"] if why else []

    def not_feasible(self, record, idea, files):
        """The project's feasible() for this code, asked once per version of it (kept by the SHA-256 of its files):
        None, or why it cannot be judged."""
        key = _sha(json.dumps([record, sorted((r, _sha(s)) for r, s in files.items()), idea.get("question")]))
        cache = self.__dict__.setdefault("_feasible_seen", {})
        if key not in cache:
            cache[key] = self.d.feasible(self, record, idea, files)
        return cache[key]

    def _ask_proposal(self, text, proposer, ask, name, meta):
        """A proposal the engine cannot read or the guard refuses is asked once more, told why; the first answer is
        kept beside it (answer_first.md) and the reason recorded in its idea (first_refused). A third ask never
        happens: the second answer is taken as it comes (Tradingbots x0001 and x0011, 12 and 13 Dec 2026)."""
        answer = ask(text, proposer, "")
        problems = self._answer_problems(answer, meta)
        if not problems:
            return answer, meta
        folder = self.HYP / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "answer_first.md").write_text(answer, encoding="utf-8")
        why = "; ".join(problems[:8])
        self.say(f"{name}: the answer was not taken ({why[:200]}); asking once more", flush=True)
        again = ask(text + f"\n\n## Your first answer could not be taken\n\nWhy: {why}. Answer the request above "
                    "again, whole, in the format it gives.\n" + ONE_REPLY, proposer, "")
        return again, dict(meta, first_refused=why)

    def retake(self, name):
        """A saved answer (hypotheses/NAME/answer.md) taken in again and tested, without asking anyone: for an
        answer the engine failed to read or refused, after the engine is fixed. Its request and metadata are the
        ones it was given; the lessons and critic it was never asked for are not asked here."""
        with self.busy():
            row = next((r for r in self.register() if r["id"] == name), None)
            folder = self.HYP / name
            if row is None or not (folder / "answer.md").exists():
                raise Failed(f"{name}: no saved answer of that name")
            if row.get("outcome") != "failed" or row.get("failed_stage") not in ("answer", "guard", "feasible"):
                raise Failed(f"{name}: only an answer that was not read or was refused is taken again "
                             f"({row.get('outcome')}, {row.get('failed_stage')})")
            meta = dict(row.get("idea") or {})          # what it was asked with (and, if refused, what it said)
            req = folder / "request.md"
            return self.take((folder / "answer.md").read_text(encoding="utf-8"), name, dict(meta, retaken=_now()),
                             request=req.read_text(encoding="utf-8") if req.exists() else None)

    def _independent_code(self, answer):
        """(the code, its problems): what take_independent would keep of an answer, and why it would refuse it."""
        found = re.findall(r"```python[ \t]*(?:signal)?[^\n]*\n(.*?)```", answer, flags=re.S)
        return (found[-1] if found else None,
                ["no ```python signal block"] if not found else guard_mod.guard(found[-1], "plant", set(self.d.IMPORTS)))

    def ask_independent(self, row, ask, model):
        """Ask for the independent version; one refused before it runs is asked once more, told why and which
        imports are allowed (SungrazerYoke x0021, 13 Dec 2026: 'import re' lost the week's only chance). The second
        answer is taken as it comes: a model is never asked a third time."""
        req = self.independent_request(row)
        answer = ask(req, model, "")
        _, problems = self._independent_code(answer)
        if problems:
            self.note(row["id"], independent_refused_first="; ".join(problems[:5]), independent_model=model)
            self.say(f"{row['id']}: the independent version was refused ({'; '.join(problems[:3])}); asking once more",
                     flush=True)
            answer = ask(req + f"\n\n## Your first answer was refused before it ran\n\nWhy: {'; '.join(problems[:8])}."
                         f" The code may import only: {', '.join(sorted(self.d.IMPORTS))}. Answer the request above "
                         "again, whole.\n" + ONE_REPLY, model, "")
        return self.take_independent(row, answer, model)

    def take_independent(self, row, answer, model):
        folder = Path(row["folder"])
        (folder / "independent_answer.md").write_text(answer, encoding="utf-8")
        code, problems = self._independent_code(answer)
        found = [code] if code is not None else []
        if problems:
            self.note(row["id"], independent_refused="; ".join(problems[:5]), independent_model=model)
            self.say(f"{row['id']}: the independent version was refused ({'; '.join(problems[:3])})")
            return None
        (folder / "signal_independent.py").write_text(found[-1], encoding="utf-8")
        self.note(row["id"], independent_model=model)
        return self.test(folder)

    def _write_request(self, name, text, meta):
        self.INBOX.mkdir(parents=True, exist_ok=True)
        (self.INBOX / f"{name}.md").write_text(text, encoding="utf-8")
        (self.INBOX / f"{name}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
        self.say(f"{name}: request written to {self.INBOX / (name + '.md')} (about {len(text) // 4:,} tokens), not "
                 f"sent; an answer saved beside it as {name}.answer.md is taken in by `collect`")

    def run(self, n_hyp, live=False, generator="claude", model=None, critic_model=None, ask=None):
        """n_hyp requests, one run a project at a time. Dry (the default): the first request written to the inbox,
        nothing sent. `ask`, a function (text, model, tools) -> answer, stands in for the generator (any provider).
        A live run refuses an unsandboxed domain."""
        if live and self.d.SANDBOX == "none":
            raise Failed("a live run never executes model code unsandboxed (SANDBOX is 'none')")
        with self.busy():
            self._run(n_hyp, live, generator, model, critic_model, ask)

    def _run(self, n_hyp, live, generator, model, critic_model, ask):
        if live and generator != "manual" and ask is None:
            self.d.ready()
            ask = PROVIDERS[generator](self.d.NAME)
        self.queue_domain_questions()
        if live and generator != "manual":
            self._ask_owed(ask, model, generator)
        have = [int(p.name[1:5]) for p in self.HYP.glob("x[0-9][0-9][0-9][0-9]_*")] if self.HYP.exists() else []
        start = 1 + max(have, default=0)
        for n in range(start, start + n_hyp):
            text, meta = self.request(n)
            proposer = model or meta["proposer"]
            meta = dict(meta, proposer=proposer if live and generator != "manual" else "by hand")
            name = f"x{n:04d}_{meta['kind']}"
            if not live or generator == "manual":
                self._write_request(name, text, dict(meta, request="hypothesis"))
                if not live:
                    break
                continue
            self.say(f"{name}: asking {proposer} ({meta['kind']}, {meta['viewpoint']}, memory {meta['memory']})",
                     flush=True)
            try:
                answer, meta = self._ask_proposal(text, proposer, ask, name, meta)
                row = self.take(answer, name, meta, request=text)
                if row and row.get("stages", {}).get("independent", {}).get("status", "").startswith("pending"):
                    other = models.other_model(proposer)
                    row = self.ask_independent(row, ask, other) or row
                if row and row.get("outcome") != "failed" and row.get("record") != "reasoning":
                    lessons, ok, why = check_lessons(row, ask(self.lessons_request(row), proposer, ""))
                    self.note(row["id"], lessons=lessons, numbers_match=ok, numbers_mismatch=why)
                if row and (row.get("record") == "reasoning" or n % CRITIC_EVERY == 0):
                    self._critic(row, n, proposer, ask, critic_model, generator)
            except RuntimeError as e:
                self.say(f"  {name}: a call failed: {str(e)[-300:]}")

    def _ask_owed(self, ask, model, generator="claude"):
        """What earlier hypotheses are still owed, asked before any new one: independent versions (a seed's with a
        gap, or one whose call failed), each of a model other than its proposer, a seed's of the proposers in turn,
        its inbox request marked taken; then the lessons and critic a model's hypothesis never got (its answer
        taken in again by `retake`, or the run stopped), as the live run would have asked them."""
        owed = [r for r in self.register() if "independent" in r.get("follow_up_owed", ())]
        self._ask_independents(owed, ask, model)
        for row in self.register():
            todo = [x for x in row.get("follow_up_owed", ()) if x != "independent"]
            proposer = row.get("idea", {}).get("proposer")
            try:
                if "lessons" in todo:
                    self.say(f"{row['id']}: asking {model or proposer} for its lessons", flush=True)
                    lessons, ok, why = check_lessons(row, ask(self.lessons_request(row), model or proposer, ""))
                    self.note(row["id"], lessons=lessons, numbers_match=ok, numbers_mismatch=why)
                if "critic" in todo:
                    self._critic(row, int(row["id"][1:5]), proposer, ask, None, generator)
            except RuntimeError as e:
                self.say(f"  {row['id']}: a call failed: {str(e)[-300:]}")

    def _ask_independents(self, owed, ask, model):
        for i, row in enumerate(owed):
            proposer = row.get("idea", {}).get("proposer")
            who = model or (models.other_model(proposer) if proposer and proposer != "by hand"
                            else self.d.PROPOSERS[i % len(self.d.PROPOSERS)])
            self.say(f"{row['id']}: asking {who} for its independent version", flush=True)
            try:
                self.ask_independent(row, ask, who)
            except RuntimeError as e:
                self.say(f"  {row['id']}: a call failed: {str(e)[-300:]}")
                continue
            if (self.INBOX / f"{row['id']}.independent.md").exists():
                (self.INBOX / f"{row['id']}.independent.taken").write_text(_now(), encoding="utf-8")

    def _critic(self, row, n, proposer, ask, critic_model, generator):
        who = critic_model or models.other_model(proposer)
        tools = models.CRITIC_TOOLS if generator == "claude" else ""
        crit = ask(self.critic_request(row), who, tools)
        self.NOTES.mkdir(parents=True, exist_ok=True)
        (self.NOTES / f"critic_{n:04d}.md").write_text(
            f"<!-- critic: {who}; proposer: {proposer} ({generator}); web search: "
            f"{'yes' if tools else 'no'} -->\n" + crit, encoding="utf-8")
        self.note(row["id"], critic_model=who, **parse_critic(crit))

    def collect(self):
        """Answers saved by hand beside their requests in the inbox, taken in by what they answer."""
        with self.busy():
            self._collect()

    def _collect(self):
        for ans in sorted(self.INBOX.glob("*.answer.md")) if self.INBOX.exists() else []:
            name = ans.name[:-len(".answer.md")]
            done = self.INBOX / f"{name}.taken"
            if done.exists():
                continue
            meta_path = self.INBOX / f"{name}.meta.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {"request": "hypothesis"}
            text = ans.read_text(encoding="utf-8")
            what = meta.pop("request", "hypothesis")
            rows = {r["id"]: r for r in self.register()}
            if what == "hypothesis":
                req = self.INBOX / f"{name}.md"
                self.take(text, name, meta, request=req.read_text(encoding="utf-8") if req.exists() else None)
            elif what == "independent" and meta.get("of") in rows:
                self.take_independent(rows[meta["of"]], text, meta.get("model", "by hand"))
            elif what == "lessons" and meta.get("of") in rows:
                lessons, ok, why = check_lessons(rows[meta["of"]], text)
                self.note(meta["of"], lessons=lessons, numbers_match=ok, numbers_mismatch=why)
            elif what == "critic" and meta.get("of") in rows:
                self.note(meta["of"], critic_model=meta.get("model", "by hand"), **parse_critic(text))
            else:
                self.say(f"{name}: nothing to take it into")
                continue
            done.write_text(_now(), encoding="utf-8")

    def seed(self, n_blocks=None, search=True):
        """The project's hand-made hypotheses (its SEEDS folder), each copied to its folder and tested unless its last
        result has the same `tested_by` (the seed's files and _seed_basis) and did not fail; for
        each with a gap, the request for its independent version is written to the inbox (not sent)."""
        with self.busy():
            self._seed(n_blocks, search)

    def _seed_basis(self, n_blocks, search):
        """What a seed's result depends on besides the seed itself: the engine's code (engine, statistics, guard,
        worker), the domain file (its settings and functions), the adapter and DEPENDS, the interpreter and numpy,
        the sandbox, how it was asked (blocks, search) and every block's data by content. A seed whose result
        does not match this is tested again; its stored blocks are reused where their own keys still match."""
        engine_code = _sha(b"".join((HERE / f).read_bytes() for f in ("engine.py", "stats.py", "guard.py")))
        data = {c: [[self.d.block_key(b), self.d.fingerprint(b)] for b in self.d.blocks_of(c)] for c in self.d.CLASSES}
        return [FORMAT, engine_code, self.d.code_shas(), self.runtime(), self.d.SANDBOX, n_blocks, bool(search),
                _sha(json.dumps(data, sort_keys=True))]

    def _seed(self, n_blocks, search):
        self.queue_domain_questions()
        if not self.d.SEEDS:
            raise Failed("the domain names no SEEDS folder")
        kept = {r["id"]: r.get("tested_by") for r in self.register() if r.get("outcome") != "failed"}
        basis = self._seed_basis(n_blocks, search)
        for src in sorted(p for p in Path(self.d.SEEDS).iterdir() if p.is_dir()):
            hid = f"seed_{src.name}"
            key = _sha(json.dumps([basis, file_fingerprint(src)]))
            if kept.get(hid) == key:
                continue
            folder = self.HYP / hid
            shutil.copytree(src, folder, dirs_exist_ok=True)      # over the old copy: its stored blocks are kept
            row = self.test(folder, n_blocks=n_blocks, search=search, tested_by=key)
            if row.get("stages", {}).get("independent", {}).get("status", "").startswith("pending"):
                self._write_request(f"{hid}.independent", self.independent_request(row),
                                    {"request": "independent", "of": hid})


TRIAL_CODE = _sha(inspect.getsource(Engine._seed_of) + inspect.getsource(Engine.block_tests)
                  + inspect.getsource(Engine.block_measures))


WORKER_ENV = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ")


def worker_env(home):
    """The worker's whole environment: what starting it needs, never a key or token of the launching process
    (deleting them inside would not take them out of its memory). HOME is a folder of the project's output, not
    the user's, since libraries read their settings from it as they are imported (astropy fails without one)."""
    home.mkdir(parents=True, exist_ok=True)
    return {**{k: os.environ[k] for k in WORKER_ENV if k in os.environ}, "HOME": str(home)}


class Worker:
    """worker.py on one block, sandboxed as the domain says. The detector's source goes in the first orders; the
    other roles only once the worker says it is loaded, after its detector server has been forked without them."""

    def __init__(self, engine, sources, block, roles):
        d = engine.d
        if d.held_out(block):           # every path, a project's own kinds included, before anything is opened
            raise Failed(f"{block} is held out; held-out data are never used here")
        cmd, hide = engine._command()
        self.op_s, self.call_s = d.OP_S, d.CALL_S
        d.out.mkdir(parents=True, exist_ok=True)
        self.errpath = d.out / "worker.err"
        self.err = open(self.errpath, "a", encoding="utf-8")
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, text=True,
                                  encoding="utf-8", env=worker_env(d.out / "home"), cwd="/", close_fds=True,
                                  creationflags=NO_WINDOW)
        try:
            self._send({"adapter": str(d.ADAPTER), "project": str(d.PROJECT) if d.PROJECT else None,
                        "imports": sorted(d.IMPORTS), "hide": hide, "timeout_s": d.CALL_S,
                        "mem_gb": d.MEM_GB, "detector": sources.get("detector")})
            got = self._read(STARTUP_S)
            if not got.get("judge"):
                raise Failed(got.get("error") or "the worker did not start")
            self._send({"block": str(block)})      # only once the judge is apart: it never holds the block's name
            try:
                got = self._read(STARTUP_S)        # the adapter's load(block) and controls: no model code yet
            except Failed as e:
                raise LoadFailed(f"{e}: {self._err_tail()}") from None
            if not got.get("loaded"):
                raise LoadFailed(got.get("error") or "the worker did not load the block")
            self.controls = got["controls"]
            self._send({"roles": {r: [roles.get(r, "plant"), s] for r, s in sources.items() if r != "detector"}})
            got = self._read(STARTUP_S)
            if not got.get("ready"):
                raise Failed(got.get("error") or "the worker did not start")
        except Failed:
            self.close()
            raise
        if self.controls < 2:
            self.close()
            raise Failed(f"the adapter gives {self.controls} control arrangements: at least two are needed, one to "
                         "set a threshold and one to test it")

    def _err_tail(self):
        try:
            self.err.flush()
            return Path(self.errpath).read_text(encoding="utf-8", errors="replace")[-300:].strip()
        except OSError:
            return ""

    def _send(self, obj):
        try:
            self.p.stdin.write(json.dumps(obj) + "\n")
            self.p.stdin.flush()
        except OSError as e:
            raise Failed(f"the worker ended (see {self.errpath}): {e}")

    def _read(self, timeout_s):
        box = []
        reader = threading.Thread(target=lambda: box.append(self.p.stdout.readline()), daemon=True)
        reader.start()
        reader.join(timeout_s)
        if reader.is_alive():
            self.p.kill()
            raise Failed("the worker did not answer in time")
        if not box or not box[0]:
            raise Failed(f"the worker ended (see {self.errpath})")
        return json.loads(box[0])

    def ask(self, req):
        self._send(req)
        got = self._read(self.op_s)
        if "error" in got:
            cpu = [c.get("cpu_s") for c in (got.get("cost") or {}).values() if isinstance(c, dict)]
            if "over its time" in got["error"] and cpu and all(x is not None and x < CONTENDED_CPU * self.call_s
                                                                for x in cpu):
                raise Contended(f"{got['error']}, using {max(cpu)} s of CPU")
            raise Failed(got["error"])
        return got

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=30)
        except Exception:
            self.p.kill()
        self.err.close()


# --- helpers that need no engine ---------------------------------------------------------

def _finite(x):
    return x if x is not None and x > -math.inf else None


def _cut_of(stage):
    c = stage.get("baseline_cut")
    return -math.inf if c is None else c


def _distinct(items):
    out = []
    for x in items:
        if x not in out:
            out.append(x)
    return out


def _found(best, plain_best, thr):
    """An item counts as found: a score over the threshold on it, and none there on the plain data."""
    return int(best is not None and best > thr and not (plain_best is not None and plain_best > thr))


def assumption_index(cell, v, a):
    """The cell's assumption, rotated so that with the viewpoint (cell % v) every pair comes within v * a cells:
    cell % a alone reaches only lcm(v, a) of them (SignalSearchYoke's 16 and 12: 48 of 192). Below lcm(v, a) it is
    cell % a, so no cell already planned maps differently."""
    return (cell + cell // math.lcm(v, a)) % a


def once_each(done):
    """(blocks, copies): each block with any control run whose score list (non-empty) repeats an earlier run's
    removed, for the detector and the baseline apart, and how many were removed. A detector blind to the difference
    between two arrangements (|ON-OFF| squared under an ON/OFF swap, SignalSearchYoke x0007, 12 Dec 2026) gives the
    same run twice; counted twice, a copy tests the threshold it set. For now only the count is used, recorded with
    each stage: removing them would move thresholds in every project whose controls repeat (the engine's own example
    gives identical runs throughout), so that waits on each project seeing its count."""
    out, copies = [], {"detector": 0, "baseline": 0}
    for b in done:
        b = dict(b)
        for who, maxes, lists in (("detector", "controls", "control_scores"),
                                  ("baseline", "baseline_controls", "baseline_control_scores")):
            runs = b.get(lists)
            if not runs:
                continue
            keep = [i for i, r in enumerate(runs) if not (r and any(runs[j] == r for j in range(i)))]
            if len(keep) < len(runs):
                copies[who] += len(runs) - len(keep)
                b[lists] = [runs[i] for i in keep]
                if isinstance(b.get(maxes), list) and len(b[maxes]) == len(runs):
                    b[maxes] = [b[maxes][i] for i in keep]
        out.append(b)
    return out, copies


def measures(row, classes):
    """The hypothesis's measures, each apart: nothing combines them."""
    st = row.get("stages", {})
    m = {"gap": st.get(classes[0], {}).get("gap")}
    for c in classes[1:]:
        if st.get(c, {}).get("gap") is not None:
            m[f"{c}_gap"] = st[c]["gap"]
    verdicts = {c: st[c]["false_rate"]["verdict"] for c in classes if "false_rate" in st.get(c, {})}
    if verdicts:
        m["false_rate"] = verdicts
    if row.get("screen", {}).get("screened_out"):
        m["screened_out"] = "audited: tested in full anyway" if row["screen"].get("audited") else True
    if st.get("independent", {}).get("counted_gap") is not None:
        m["independent_gap"] = st["independent"]["counted_gap"]
    if "real_minus_controls" in st.get(classes[0], {}):
        m.update(real_minus_controls=st[classes[0]]["real_minus_controls"], interval95=st[classes[0]]["interval95"])
    return {k: v for k, v in m.items() if v is not None}


def register_text(rows):
    lines = []
    for r in rows:
        i, n = r.get("idea", {}), r.get("notes", {})
        st = r.get("stages", {})
        main = next((v for v in st.values() if isinstance(v, dict) and "by_strength" in v), r.get("screen", {}))
        curve = ", ".join(f"{s}: baseline {v['baseline']}, detector {v['detector']}"
                          for s, v in main.get("by_strength", {}).items())
        lines.append(f"- {r['id']} [{r.get('record', 'recovery')}, {i.get('kind', '?')}, {i.get('viewpoint', '?')}] "
                     f"{i.get('name', '')}: breaks '{i.get('assumption_broken', '?')}'. {r.get('outcome')}"
                     + (f" (at stage {r['failed_stage']}: {r.get('error', '')[-200:]})" if r.get("failed_stage") else "")
                     + "".join(f"; {k} {v}" for k, v in r.get("measures", {}).items())
                     + (f"; critic plausibility {n['plausibility']}/5, prior art: {n.get('prior_art')}"
                        if "plausibility" in n else "")
                     + (f". By strength: {curve}" if curve else "")
                     + (f". Follow-up not yet asked: {', '.join(r['follow_up_owed'])}" if r.get("follow_up_owed") else ""))
    return "\n".join(lines) or "(nothing tested yet)"


def lessons_text(rows, last=8):
    got = [(r["id"], r["notes"]["lessons"]) for r in rows if r.get("notes", {}).get("numbers_match")]
    return "\n".join(f"- {h} (interpretation): {t[:600]}" for h, t in got[-last:]) or "(none yet)"


# Said in every request: `claude -p` is run with tools off, and a model not told so has twice written its tool calls
# out as text, made up what they printed, and stopped without an answer (12 December 2026).
ONE_REPLY = ("\n\nYou have no tools here and cannot run code. Do not write tool calls or shell commands, and do not "
             "report test results: nothing you write is executed before your answer is read. You reply once, with no "
             "second turn, so this one reply must hold the complete answer.\n")


def fitted(value, limit):
    """value as JSON of at most `limit` characters, whole: what lies deepest is left out first, said as how many
    entries, so every stage keeps its verdict and figures. (Cut off at a length, a strategy's result showed 3 of its
    16 blocks and no class's verdict, and the lessons written from that went to later proposers: 12 December 2026.)"""
    def cut(x, depth):
        if isinstance(x, (dict, list)) and x:
            if depth <= 0:
                return f"({len(x)} entries, left out)"
            return {k: cut(v, depth - 1) for k, v in x.items()} if isinstance(x, dict) else \
                [cut(v, depth - 1) for v in x]
        return x if not isinstance(x, str) or len(x) <= 1500 else x[:1500] + " (cut)"

    def deep(x):
        return 1 + max(map(deep, x.values() if isinstance(x, dict) else x), default=0) \
            if isinstance(x, (dict, list)) else 0
    for depth in range(deep(value), -1, -1):
        for indent in (1, None):
            text = json.dumps(cut(value, depth), indent=indent)
            if len(text) <= limit:
                return text
    return json.dumps(f"(too long to show: {len(json.dumps(value))} characters)")


def extract(answer, records=None):
    """(idea dict, {role: source}) from an answer; a str saying what is missing if not."""
    records = records or RECORDS
    idea = re.findall(r"```json\s*\n(.*?)```", answer, flags=re.S)
    if not idea:
        return "the answer needs a ```json block"
    stated = []
    for block in idea:                              # the one that states a record, where there are several
        try:
            stated.append(json.loads(block))
        except ValueError:
            continue
    got = next((x for x in stated if isinstance(x, dict) and "record" in x), None)
    if got is None:
        try:
            got = json.loads(idea[0])
        except ValueError as e:
            return f"the JSON block does not parse: {e}"
        if not isinstance(got, dict):
            return "the JSON block is not an object"
        if "idea" not in got or "recovery" not in records:
            return f"no JSON block states a record ({', '.join(records)}): not an answer"
    record = str(got.get("record", "recovery")).strip().lower()
    if record not in records:
        return f"unknown record kind {record!r}: {', '.join(records)}"
    got["record"] = record
    roles = list(records[record])
    blocks = [(label.split()[0] if label.split() else "", code)
              for label, code in re.findall(r"```python([^\n]*)\n(.*?)```", answer, flags=re.S)]
    files = {r: next(code for label, code in reversed(blocks) if label == r) for r in roles
             if any(label == r for label, _ in blocks)}
    missing = [r for r in roles if r not in files]
    plain = [code for label, code in blocks if label not in roles]
    if missing and len(plain) == len(missing):        # blocks with no role named, taken in the record's order
        files.update(zip(missing, plain))
    elif missing:
        return (f"a {record} needs a ```python {missing[0]} block (found {len(blocks)} python blocks, "
                f"{len(plain)} without a role named, for {len(missing)} roles)")
    files = {r: files[r] for r in roles}
    if record == "reasoning":
        got["argument"] = re.sub(r"```json\s*\n.*?```", "", answer, count=1, flags=re.S).strip()[:20000]
    return got, files


def check_lessons(row, answer):
    """(lessons, numbers match, why not): the outcome and gap the proposer states must be the measured ones (the gap
    only when the record has one: Tradingbots' strategies and observations have none, and a gap they stated was
    refused against an empty list, 13 Dec 2026). The
    lessons themselves are its interpretation, never checked: they are kept and shown as that."""
    blocks = re.findall(r"```json\s*\n(.*?)```", answer, flags=re.S) or [answer]
    try:
        got = json.loads(blocks[-1])
    except ValueError:
        return None, False, "no JSON"
    lessons = str(got.get("lessons", ""))[:2000]
    if got.get("outcome") != row.get("outcome"):
        return lessons, False, f"outcome {got.get('outcome')!r} is not {row.get('outcome')!r}"
    if "gap" not in (row.get("measures") or {}):
        return lessons, True, None             # a record with no gap measure (a strategy, an observation)
    want = sorted(row.get("measures", {}).get("gap") or [])
    try:
        said = sorted(float(x) for x in got.get("gap") or [])
    except (TypeError, ValueError):
        return lessons, False, f"gap {got.get('gap')!r} is not a list of numbers"
    if said != want:
        return lessons, False, f"gap {got.get('gap')} is not {want}"
    return lessons, True, None


def owed_follow_up(row):
    """What a hypothesis is still owed of its workflow: "independent" (its stage pending), and for a model's
    request (x0001_...), "lessons" (tested, not reasoning, none noted) and "critic" (on a critic's turn, every
    CRITIC_EVERY-th request or any reasoning, none noted). Hand-written ones are owed only an independent version."""
    notes, owed = row.get("notes", {}), []
    if row.get("outcome") != "failed" and \
            str(row.get("stages", {}).get("independent", {}).get("status", "")).startswith("pending"):
        owed.append("independent")
    proposer = (row.get("idea") or {}).get("proposer")
    m = re.match(r"x(\d{4})_", row.get("id", ""))
    if m and proposer and proposer != "by hand":
        # Asked again when a person or session withdrew them (the note's numbers_mismatch says "withdrawn: ..."), not
        # when an answer could not be read: that would ask, and spend, at every run.
        withdrawn = str(notes.get("numbers_mismatch") or "").startswith("withdrawn")
        if row.get("outcome") != "failed" and row.get("record") != "reasoning" and \
                ("lessons" not in notes or withdrawn):
            owed.append("lessons")
        if (row.get("record") == "reasoning" or int(m.group(1)) % CRITIC_EVERY == 0) and "critic_model" not in notes:
            owed.append("critic")
    return owed


def parse_critic(answer):
    blocks = re.findall(r"```json\s*\n(.*?)```", answer, flags=re.S)
    try:
        got = json.loads(blocks[-1]) if blocks else {}
        p = int(got.get("plausibility"))
    except (ValueError, TypeError, AttributeError):
        return {}
    if not 1 <= p <= 5:
        return {}
    return {"plausibility": p, "prior_art": str(got.get("prior_art", ""))[:40],
            "references": [str(x)[:300] for x in got.get("references", [])][:10]}


def _claude(project):
    return lambda text, model, tools: models.call_claude(text, project, model, tools=tools)


def _api(project):
    return lambda text, model, tools: models.call_api("", text, project, model)


PROVIDERS = {"claude": _claude, "api": _api}     # a provider: project name -> ask(text, model, tools) -> answer


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--domain", required=True, help="the project's domain module (a .py file)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seed")
    s.add_argument("--blocks", type=int)
    s.add_argument("--no-search", action="store_true")
    t = sub.add_parser("test")
    t.add_argument("folder")
    t.add_argument("--blocks", type=int)
    t.add_argument("--no-search", action="store_true")
    t.add_argument("--chosen", metavar="REASON", help="test in full even if the screen turns it away, recorded as chosen")
    r = sub.add_parser("run")
    r.add_argument("--hypotheses", type=int, default=1)
    r.add_argument("--live", action="store_true")
    r.add_argument("--generator", choices=("manual", *PROVIDERS), default="claude")
    r.add_argument("--model")
    r.add_argument("--critic-model")
    sub.add_parser("collect")
    rt = sub.add_parser("retake", help="a saved answer the engine could not read, taken in again (no model asked)")
    rt.add_argument("name", nargs="+")
    sub.add_parser("register")
    a = ap.parse_args(argv)
    try:
        e = Engine(a.domain)
        if a.cmd == "seed":
            e.seed(a.blocks, not a.no_search)
        elif a.cmd == "test":
            e.test(a.folder, a.blocks, search=not a.no_search, chosen=a.chosen)
        elif a.cmd == "run":
            e.run(a.hypotheses, a.live, a.generator, a.model, a.critic_model)
        elif a.cmd == "collect":
            e.collect()
        elif a.cmd == "retake":
            for name in a.name:
                e.retake(name)
        else:
            print(register_text(e.register()))
    except (models.Refused, Failed) as err:
        print(f"stopped: {err}")
        sys.exit(2)


if __name__ == "__main__":
    main()
