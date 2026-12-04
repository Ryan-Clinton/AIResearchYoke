"""The research engine (README.md beside this file): models propose ideas, and every proposal is tested the same
way on a project's own data, with controls, against the project's own method, and kept whether it worked or not.

Nothing here knows what the data are. A project gives two files:

- its domain (a Python module, loaded by path): where its data and results live, its classes of block, its gates,
  the words of its brief, and how its sandbox is reached (see `example/domain.py`);
- its adapter, run inside the sandbox (see worker.py's docstring for what it defines).

A hypothesis is a record of one of three kinds:

- "recovery": an idea and two pieces of code. signal.py `plant(view, rng, strength)` puts something into the data
  and says where; detector.py `detect(view)` is given the data and nothing about what was planted, and returns
  [{"score": s, ...}]. Does the detector recover what the project's own method (its baseline) misses?
- "observation": measure.py `measure(view)`, one number from the plain data, nothing planted; the result is that
  number in the true arrangement less its mean over the control arrangements, with an interval.
- "reasoning": no code. Its critic can make it "argued" or "argued against", never "supported": a critic agreeing
  is not evidence. It is supported only once it is made a computation the engine runs, a new record.

A recovery goes through stages, each recorded, a failure with its stage:

1. each class of block the project names (CLASSES), TEST_BLOCKS blocks of it, each in a sandboxed worker. The
   adapter's control arrangements are split: the even ones set the detector's threshold and the baseline's cut
   (the score over which at most RATE of those runs go), the odd ones, never used to set them, measure the false
   rate, with its Poisson upper bound and whether that shows RATE. At each strength the thing is planted; an
   item either already had on the plain data is not counted for it. A gap: a strength at which the detector
   finds at least GAP_DETECTOR and the baseline at most GAP_BASELINE, both at the false rate set the same way.
   The project's REQUIRED classes must each show a gap before anything goes further.
2. independent: another model writes its own signal.py from the idea's words alone; the gap counts only at
   strengths where the detector also finds that version and the baseline does not.
3. search: with a counted gap, the detector on every block of each class in the true arrangement, at that
   class's own threshold; with SEARCH "where_gap" (the default) a class that showed no gap is not searched.
   What passes is a lead, exploratory: a threshold set on these data, by one of many hypotheses.

Every stage goes in the ledger with its thresholds, false rates, code hashes and common's commit. Detectors with a
gap are run on the planted signals of up to CROSS_MAX earlier hypotheses; one that finds another's signal where
the baseline does not queues a question: why do they share a property? Measures are kept apart: nothing ranks the
register by a combined score.

Requests rotate strictly through their kinds, viewpoints and assumptions to break, and alternate between carrying
the register (with lessons and other projects' findings) and carrying nothing, so whether the memory helps can be
measured. A dry run is the default.

    python engine.py --domain DOMAIN.py seed                   the project's hand-made hypotheses, tested
    python engine.py --domain DOMAIN.py test DIR [--blocks N]  one hypothesis folder tested
    python engine.py --domain DOMAIN.py run [--live] [--generator claude|api|manual] [--hypotheses N]
    python engine.py --domain DOMAIN.py collect                answers saved in the inbox, taken in
    python engine.py --domain DOMAIN.py register               the register in short
"""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import guard as guard_mod  # noqa: E402
import models  # noqa: E402
import stats  # noqa: E402

FORMAT = 1              # what a stored stage holds; a stage stored in another format is run again
RECORDS = {"recovery": (("signal", "plant"), ("detector", "detect")), "observation": (("measure", "measure"),),
           "reasoning": ()}
KINDS = ("new", "mutate", "explain-observation", "new", "combine", "explain", "new", "revisit")
SURPRISE_DETECTOR, SURPRISE_BASELINE = 0.5, 0.2
CROSS_BLOCKS, CROSS_MAX = 3, 3
CRITIC_EVERY = 4
MAX_LEADS = 200
STARTUP_S = 600
FINDINGS = models.CALLS.parent / "findings.jsonl"     # what every project's engine found, in words: no data
DEFAULTS = {"PROJECT": None, "PYTHON": sys.executable, "SANDBOX": "unshare", "REQUIRED": None, "SEARCH": "where_gap",
            "STRENGTHS": (0.3, 1.2, 4.8, 19.0, 75.0, 300.0), "RATE": 0.1, "GAP_DETECTOR": 0.5, "GAP_BASELINE": 0.2,
            "TEST_BLOCKS": 10, "CALL_S": 120, "OP_S": 3600, "MEM_GB": 6, "IMPORTS": guard_mod.BASE_IMPORTS,
            "PROPOSERS": ("claude-opus-5-5", "claude-sonnet-5-5"), "SEEDS": None, "SHARE": True}


class Failed(Exception):
    pass


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def _jsonl(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def common_commit():
    """common's commit and whether its research folder has changes not committed: in every ledger row."""
    try:
        head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, timeout=10).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True,
                                    text=True, timeout=10).stdout.strip())
        return f"{head}{'+changes' if dirty else ''}" or None
    except (OSError, subprocess.SubprocessError):
        return None


def wsl_path(p):
    """A Windows path as WSL sees it (C:\\x is /mnt/c/x, \\\\wsl.localhost\\Distro\\x is /x); others unchanged."""
    p = str(p).replace("\\", "/")
    m = re.match(r"^//wsl(?:\.localhost|\$)/[^/]+(/.*)$", p)
    if m:
        return m.group(1)
    return f"/mnt/{p[0].lower()}{p[2:]}" if len(p) > 1 and p[1] == ":" else p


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
        bad = [c for c in self.required if c not in self.CLASSES]
        if bad:
            raise Failed(f"REQUIRED names classes the domain does not have: {bad}")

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

    def questions(self):
        f = getattr(self.mod, "questions", None)
        return list(f()) if f else []

    def ready(self):
        f = getattr(self.mod, "ready", None)
        if f:
            f()

    @property
    def out(self):
        return Path(self.OUT)

    def code_shas(self):
        return {"adapter": _sha(Path(self.ADAPTER).read_text(encoding="utf-8")),
                "domain": _sha(self.path.read_text(encoding="utf-8")),
                "worker": _sha((HERE / "worker.py").read_text(encoding="utf-8"))}


class Engine:
    def __init__(self, domain, say=print):
        self.d = domain if isinstance(domain, Domain) else Domain(domain)
        self.say = say
        out = self.d.out
        self.REGISTER, self.LEDGER = out / "register.jsonl", out / "ledger.jsonl"
        self.CROSS, self.QUESTIONS = out / "cross.json", out / "questions.jsonl"
        self.HYP, self.INBOX, self.NOTES = out / "hypotheses", out / "inbox", out / "notes"
        self.commit = common_commit()

    # --- the sandboxed worker -----------------------------------------------------------

    def _command(self):
        python, worker = self.d.PYTHON, str(HERE / "worker.py")
        box = ["unshare", "--user", "--map-root-user", "--net", "--mount", "--pid", "--fork", "--mount-proc"]
        sb = self.d.SANDBOX
        if sb == "none":
            return [python, "-I", worker], False, str
        if sb == "unshare":
            return box + [python, "-I", worker], True, str
        if sb.startswith("wsl:"):
            return (["wsl.exe", "-d", sb[4:], "--exec", "bash", "-c", f'exec {" ".join(box)} {python} -I "$0"',
                     wsl_path(worker)], True, wsl_path)
        raise Failed(f"SANDBOX is {sb!r}: 'unshare', 'wsl:DISTRO' or 'none'")

    def worker(self, sources, block):
        return Worker(self, sources, block)

    # --- one block's runs -----------------------------------------------------------------

    def _seed_of(self, hid, block, i):
        """The planting's seed: the same hypothesis, block and strength plant the same way wherever the data sit."""
        return int(hashlib.sha256(f"{hid}:{self.d.block_key(block)}:{i}".encode()).hexdigest()[:12], 16)

    def block_tests(self, sources, hid, block):
        """One block: the detector and the baseline on the true arrangement and each control, a trial a strength."""
        t0 = time.monotonic()
        w = self.worker(sources, block)
        try:
            plain = w.ask({"op": "detect"})
            controls = [w.ask({"op": "detect", "control": i}) for i in range(w.controls)]
            base_plain = w.ask({"op": "baseline"})
            base_controls = [w.ask({"op": "baseline", "control": i}) for i in range(w.controls)]
            trials = [w.ask({"op": "trial", "strength": s, "seed": self._seed_of(hid, block, i)})
                      for i, s in enumerate(self.d.STRENGTHS)]
        finally:
            w.close()
        self.say(f"  {hid} {block}: {time.monotonic() - t0:.0f} s", flush=True)
        return {"block": block, "plain": plain["detections"], "controls": [r["max_score"] for r in controls],
                "baseline_plain": base_plain["scores"], "baseline_controls": [r["max_score"] for r in base_controls],
                "trials": trials, "seconds": round(time.monotonic() - t0, 1)}

    def block_measures(self, sources, block):
        w = self.worker(sources, block)
        try:
            real = w.ask({"op": "measure"})["value"]
            controls = [w.ask({"op": "measure", "control": i})["value"] for i in range(w.controls)]
        finally:
            w.close()
        self.say(f"  {block}: measured", flush=True)
        return {"block": block, "real": real, "controls": controls}

    # --- the measures -------------------------------------------------------------------------

    @staticmethod
    def split(done, key):
        """(calibration, held out): the even control runs of every block set a threshold, the odd ones test it."""
        runs = [b[key] for b in done]
        return [x for r in runs for x in r[0::2]], [x for r in runs for x in r[1::2]]

    def shares(self, done, thr, cut):
        """{strength: (baseline share, detector share, items)}; an item either had on the plain data is not
        counted for it."""
        out = {}
        for i, s in enumerate(self.d.STRENGTHS):
            base = det = n = 0
            for b in done:
                for it in b["trials"][i]["items"]:
                    n += 1
                    det += _found(it["detector"], it["detector_plain"], thr)
                    base += _found(it["baseline"], it["baseline_plain"], cut)
            out[s] = (round(base / max(1, n), 4), round(det / max(1, n), 4), n)
        return out

    def gap(self, sh):
        return [s for s, (b, d_, n) in sh.items() if n and d_ >= self.d.GAP_DETECTOR and b <= self.d.GAP_BASELINE]

    def _cached(self, folder, stage, key, fn):
        """A stage's runs, reused when its code, blocks and settings are the same as last time."""
        path = Path(folder) / "stages" / f"{stage}.json"
        if path.exists():
            got = json.loads(path.read_text(encoding="utf-8"))
            if got.get("key") == key:
                return got["result"]
        result = fn()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"key": key, "result": result}), encoding="utf-8")
        return result

    def _ledger(self, hid, stage, **row):
        _append(self.LEDGER, {"id": hid, "stage": stage, "utc": _now(), "project": self.d.NAME,
                              "common": self.commit, "code": self.d.code_shas(), **row})

    def recovery_stage(self, name, folder, hid, sources, blocks, workers, thr=None, cut=None):
        """Planting and detection on `blocks`: threshold and cut (from these blocks' calibration controls unless
        given), false rates on the held-out controls, shares and gap; recorded in the ledger."""
        key = [_sha(sources["signal"]), _sha(sources["detector"]), blocks, list(self.d.STRENGTHS), FORMAT,
               self.d.code_shas()["adapter"]]

        def run_():
            with ThreadPoolExecutor(max_workers=workers) as pool:
                return list(pool.map(lambda b: self.block_tests(sources, hid, b), blocks))
        done = self._cached(folder, name, key, run_)
        cal, held = self.split(done, "controls")
        bcal, bheld = self.split(done, "baseline_controls")
        given = thr is not None
        t = thr if given else stats.threshold(cal, self.d.RATE)
        c = cut if cut is not None else stats.threshold(bcal, self.d.RATE)
        sh = self.shares(done, t, c)
        g = self.gap(sh)
        out = {"blocks": [b["block"] for b in done], "threshold": _finite(t), "threshold_given": given,
               "baseline_cut": _finite(c),
               "by_strength": {str(s): {"baseline": b, "detector": d_, "items": n} for s, (b, d_, n) in sh.items()},
               "gap": g, "false_rate": stats.false_rate(held, cal, t, self.d.RATE),
               "baseline_false_rate": stats.false_rate(bheld, bcal, c, self.d.RATE),
               "true_arrangement_over": sum(1 for b in done for x in b["plain"] if x["score"] > t),
               "cost": {"block_seconds": [b["seconds"] for b in done]}}
        self._ledger(hid, name, blocks=out["blocks"], threshold=out["threshold"], baseline_cut=out["baseline_cut"],
                     gap=g, gap_against=self.d.BASELINE, false_rate=out["false_rate"],
                     baseline_false_rate=out["baseline_false_rate"], shas={k: _sha(v) for k, v in sources.items()})
        return out, done

    def observation_stage(self, name, folder, hid, sources, blocks, workers):
        key = [_sha(sources["measure"]), blocks, FORMAT, self.d.code_shas()["adapter"]]

        def run_():
            with ThreadPoolExecutor(max_workers=workers) as pool:
                return list(pool.map(lambda b: self.block_measures(sources, b), blocks))
        done = self._cached(folder, name, key, run_)
        diffs = [b["real"] - sum(b["controls"]) / len(b["controls"]) for b in done if b["controls"]]
        mean, ci = stats.interval(diffs)
        out = {"blocks": [b["block"] for b in done], "real_minus_controls": mean, "interval95": ci,
               "differs": bool(ci and (ci[0] > 0 or ci[1] < 0))}
        self._ledger(hid, name, blocks=out["blocks"], real_minus_controls=mean, interval95=ci,
                     shas={k: _sha(v) for k, v in sources.items()})
        return out

    # --- a hypothesis through its stages --------------------------------------------------

    def read_sources(self, folder, record):
        return {role: (Path(folder) / f"{role}.py").read_text(encoding="utf-8") for role, _ in RECORDS[record]}

    def test(self, folder, n_blocks=None, workers=2, search=True):
        """A hypothesis folder (idea.json and its code) through its stages; its row added to the register."""
        folder = Path(folder)
        n_blocks = n_blocks or self.d.TEST_BLOCKS
        idea = json.loads((folder / "idea.json").read_text(encoding="utf-8"))
        record = idea.get("record", "recovery")
        hid = folder.name
        row = {"id": hid, "utc": _now(), "project": self.d.NAME, "record": record, "idea": idea, "folder": str(folder),
               "stages": {}, "gap_against": self.d.BASELINE, "required": list(self.d.required), "format": FORMAT,
               "common": self.commit, "code": self.d.code_shas()}
        t0 = time.monotonic()
        stage = "start"
        try:
            if record not in RECORDS:
                raise Failed(f"unknown record kind {record!r}")
            sources = self.read_sources(folder, record)
            row["shas"] = {r: _sha(s) for r, s in sources.items()}
            by_class = {c: self.d.blocks_of(c)[:n_blocks] for c in self.d.CLASSES}
            if record == "reasoning":
                row["outcome"] = "unjudged"
            elif record == "observation":
                for c, blocks in by_class.items():
                    stage = c
                    if blocks:
                        row["stages"][c] = self.observation_stage(c, folder, hid, sources, blocks, workers)
                main = row["stages"].get(self.d.CLASSES[0])
                if main is None:
                    raise Failed(f"no {self.d.CLASSES[0]} blocks")
                row["outcome"] = "real differs from controls" if main["differs"] else "no difference from controls"
            else:
                thrs, gaps = {}, {}
                for c, blocks in by_class.items():
                    stage = c
                    if not blocks:
                        if c in self.d.required:
                            raise Failed(f"no {c} blocks, and the project requires a gap there")
                        continue
                    st, done = self.recovery_stage(c, folder, hid, sources, blocks, workers)
                    row["stages"][c] = st
                    thrs[c] = st["threshold"] if st["threshold"] is not None else -math.inf
                    gaps[c] = st["gap"]
                    if c in self.d.required and not st["gap"]:
                        break
                missing = [c for c in self.d.required if not gaps.get(c)]
                main = self.d.CLASSES[0]
                if missing:
                    row["outcome"] = "no gap" if missing == [main] or main in missing else f"no gap in {missing}"
                else:
                    stage = "independent"
                    ind = folder / "signal_independent.py"
                    if ind.exists():
                        alt = dict(sources, signal=ind.read_text(encoding="utf-8"))
                        st2 = self.recovery_stage("independent", folder, hid + ":independent", alt, by_class[main],
                                                  workers, thr=thrs[main], cut=_cut_of(row["stages"][main]))[0]
                        counted = [s for s in gaps[main] if s in st2["gap"]]
                        row["stages"]["independent"] = dict(st2, counted_gap=counted, signal_sha=_sha(alt["signal"]))
                    else:
                        counted = None
                        row["stages"]["independent"] = {"status": "pending: no independent signal.py yet"}
                    stage = "cross"
                    row["cross"] = self.cross_tests(hid, sources, thrs[main], workers)
                    if counted is None:
                        row["outcome"] = "gap, awaiting an independent version"
                    elif not counted:
                        row["outcome"] = "gap not confirmed by the independent version"
                    elif search:
                        stage = "search"
                        searched = {c: t for c, t in thrs.items() if self.d.SEARCH == "all" or gaps.get(c)}
                        row["stages"]["search"] = self.search(hid, sources, searched, workers)
                        row["outcome"] = "gap, leads (exploratory)" if row["stages"]["search"]["n_leads"] else \
                            "gap, nothing over the threshold"
                    else:
                        row["outcome"] = "gap, not searched"
        except Failed as e:
            row.update({"outcome": "failed", "failed_stage": stage, "error": str(e)[-2000:]})
        row["measures"] = measures(row, self.d.CLASSES)
        row["seconds"] = round(time.monotonic() - t0)
        _append(self.REGISTER, row)
        (folder / "result.json").write_text(json.dumps(row, indent=1), encoding="utf-8")
        self.share(row)
        self.say(f"{hid}: {row['outcome']}" + (f" (gap at {row['measures']['gap']})" if row["measures"].get("gap")
                                               else "") + f", {row['seconds']} s")
        return row

    def search(self, hid, sources, thrs, workers=2):
        """The detector on every block of each class in `thrs`, in the true arrangement, at that class's threshold."""
        skipped = {c: len(self.d.blocks_of(c)) for c in self.d.CLASSES if c not in thrs}
        todo = [(b, thrs[c]) for c in self.d.CLASSES if c in thrs for b in self.d.blocks_of(c)]

        def one(job):
            b, thr = job
            w = self.worker({"detector": sources["detector"]}, b)
            try:
                dets = w.ask({"op": "detect"})["detections"]
            finally:
                w.close()
            return [{"block": b, "exploratory": True, **x} for x in dets if x["score"] > thr]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            leads = sorted((x for got in pool.map(one, todo) for x in got), key=lambda x: -x["score"])
        self.say(f"  {hid}: searched {len(todo)} blocks, {len(leads)} over the threshold"
                 + (f"; not searched (no gap shown there): {skipped}" if skipped else ""))
        self._ledger(hid, "search", blocks=len(todo), thresholds=thrs, not_searched=skipped, leads=len(leads),
                     exploratory=True)
        if leads:
            self.ask_question("explain-observation", f"leads:{hid}", [hid],
                              f"{hid}'s detector, at its threshold, passed {len(leads)} places in the plain data of "
                              f"{len(todo)} blocks (exploratory). The strongest: " + json.dumps(leads[:20])
                              + ". What could they be? Propose hypotheses that would tell.", {"leads": len(leads)})
        return {"blocks": len(todo), "thresholds": thrs, "not_searched": skipped, "n_leads": len(leads),
                "leads": leads[:MAX_LEADS], "exploratory": True}

    def cross_tests(self, hid, sources, thr, workers=2):
        """This detector on the planted signals of up to CROSS_MAX earlier recoveries: {other: {strength: shares}}."""
        others = [r for r in self.register() if r.get("record") == "recovery" and r["id"] != hid
                  and r.get("outcome") != "failed" and Path(r.get("folder", "")).joinpath("signal.py").exists()]
        blocks = self.d.blocks_of(self.d.CLASSES[0])[:CROSS_BLOCKS]
        got = {}
        for r in others[-CROSS_MAX:]:
            alt = dict(sources, signal=(Path(r["folder"]) / "signal.py").read_text(encoding="utf-8"))
            with ThreadPoolExecutor(max_workers=workers) as pool:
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
            self._ledger(hid, "cross", blocks=blocks, threshold=_finite(thr), signals=list(got))
        return got

    # --- the register, questions and what is shared -------------------------------------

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
        return list(rows.values())

    def note(self, hid, **fields):
        _append(self.REGISTER, {"update_of": hid, "utc": _now(), **fields})
        if fields.get("lessons_checked"):
            row = next((r for r in self.register() if r["id"] == hid), None)
            if row:
                self.share(row)

    def share(self, row):
        """The hypothesis in words for other projects' proposers: its idea, outcome, measures and checked lessons;
        never data, blocks or leads, so nothing of this project's data reaches another's."""
        if not self.d.SHARE or row.get("outcome") == "failed":
            return
        i, n = row.get("idea", {}), row.get("notes", {})
        _append(FINDINGS, {"project": self.d.NAME, "id": row["id"], "utc": _now(), "record": row.get("record"),
                           "name": i.get("name"), "idea": (i.get("idea") or "")[:1200],
                           "assumption_broken": i.get("assumption_broken"), "outcome": row.get("outcome"),
                           "measures": {k: v for k, v in row.get("measures", {}).items() if k != "leads"},
                           "lessons": n.get("lessons") if n.get("lessons_checked") else None})

    def others_text(self, last=12):
        """Other projects' latest findings, one line each: ideas that may carry over, never results that do."""
        latest = {}
        for f in _jsonl(FINDINGS):
            if f["project"] != self.d.NAME:
                latest[(f["project"], f["id"])] = f
        rows = list(latest.values())[-last:]
        return "\n".join(f"- {f['project']} {f['id']} [{f.get('record')}] {f.get('name')}: {f.get('idea', '')[:300]} "
                         f"Outcome: {f.get('outcome')}." + (f" Lessons: {f['lessons'][:300]}" if f.get("lessons")
                                                            else "") for f in rows) or "(none yet)"

    def ask_question(self, kind, qid, parents, text, trigger):
        if any(q["qid"] == qid for q in _jsonl(self.QUESTIONS)):
            return
        _append(self.QUESTIONS, {"qid": qid, "kind": kind, "parents": parents, "text": text, "trigger": trigger,
                                 "utc": _now()})

    def open_question(self, kind, rows):
        answered = {r.get("idea", {}).get("question") for r in rows}
        return next((q for q in _jsonl(self.QUESTIONS) if q["kind"] == kind and q["qid"] not in answered), None)

    def queue_domain_questions(self):
        """The project's own unexplained observations, queued once each."""
        for q in self.d.questions():
            self.ask_question("explain-observation", q["qid"], [], q["text"], q.get("trigger", {}))

    # --- requests to a model ---------------------------------------------------------------

    def brief(self):
        d = self.d
        imports = ", ".join(sorted(d.IMPORTS))
        return f"""{d.BRIEF_INTRO}

## The data

{d.BRIEF_DATA}

## Three kinds of proposal

- "recovery": code that plants something and code that detects it. The engine plants it at strengths
  {d.STRENGTHS[0]} to {d.STRENGTHS[-1]} (in your units: make 10 roughly 'just detectable to a good detector')
  and runs {d.BASELINE} and your detector, which knows nothing of what was planted. Your detector's threshold is
  set on the plain data in control arrangements (at most {d.RATE} of those runs over it), and its false rate is
  then measured on other control runs it was not set on. A gap is a strength where your detector finds at least
  {d.GAP_DETECTOR:.0%} and the project's method at most {d.GAP_BASELINE:.0%}, at the same false rate. It must
  show in: {", ".join(d.required)}. Another model then writes its own version of your signal from your words
  alone (so write the idea precisely), and the gap counts only if your detector finds that version too; then
  your detector searches the real data, and what it finds is an exploratory lead.
- "observation": code that measures one number on the plain data, nothing planted, for a property you think
  worth knowing; the result is that number in the true arrangement less its mean over the control arrangements,
  with an interval.
- "reasoning": no code: an argument, judged by a critic. It can be argued, never supported: to be supported it
  must become a recovery or an observation the engine runs.

All outcomes are kept, and later proposers read them. A detector that fires everywhere gets a high threshold and
finds nothing; a signal the project's method finds too shows no gap.

## The code

{d.BRIEF_CODE}

Each call has {d.CALL_S} s of CPU and {d.MEM_GB} GB. Imports allowed: {imports}. No files, no network, no state
kept between calls.

## What makes a good proposal

{d.BRIEF_GOOD}
"""

    ANSWER = """
## Your answer

First a JSON block:

```json
{"record": "recovery, observation or reasoning", "name": "a few words",
 "idea": "what it is, precisely enough for someone else to write the code from it",
 "assumption_broken": "which assumption of the project's method it breaks",
 "why_real": "why something might produce it", "prior_art": "what you know of that is close, or 'none known'",
 "strength_unit": "for a recovery: what strength 1 means"}
```

then, each whole: for a recovery, a ```python signal block and a ```python detector block; for an observation, a
```python measure block; for reasoning, the argument in plain text.
"""

    def plan_request(self, n, rows=None):
        """(kind, viewpoint, assumption, parents, sees the register, question) for the n-th request, in strict
        rotation; an explain kind with no open question is a new one. A strategy that learns would replace this
        function and nothing else: the tests, thresholds and gates are never the models' to change."""
        rows = self.register() if rows is None else rows
        with_gap = [r for r in rows if r.get("measures", {}).get("gap")]
        failed = [r for r in rows if r.get("outcome") in ("failed", "no gap") or str(r.get("outcome")).startswith("no gap")]
        kind = KINDS[n % len(KINDS)]
        question = self.open_question(kind, rows) if kind in ("explain", "explain-observation") else None
        if kind in ("explain", "explain-observation") and question is None:
            kind = "new"
        if kind in ("mutate", "combine") and not with_gap or kind == "revisit" and not failed:
            kind = "new"
        if kind == "combine" and len(with_gap) < 2:
            kind = "mutate"
        view = self.d.VIEWPOINTS[n % len(self.d.VIEWPOINTS)]
        broken = self.d.ASSUMPTIONS[n % len(self.d.ASSUMPTIONS)]
        parents = []
        if kind == "mutate":
            parents = [with_gap[n % len(with_gap)]]
        elif kind == "combine":
            a = n % len(with_gap)
            parents = [with_gap[a], with_gap[(a + 1) % len(with_gap)]]
        elif kind == "revisit":
            parents = [failed[n % len(failed)]]
        elif question:
            by_id = {r["id"]: r for r in rows}
            parents = [by_id[h] for h in question["parents"] if h in by_id]
        return kind, view, broken, parents, n % 2 == 0, question

    def _code_block(self, r):
        f = Path(r["folder"])
        return "".join(f"```python {role}\n{(f / (role + '.py')).read_text(encoding='utf-8')}```\n\n"
                       for role, _ in RECORDS.get(r.get("record", "recovery"), ()) if (f / (role + ".py")).exists())

    def request(self, n, rows=None):
        rows = self.register() if rows is None else rows
        kind, view, broken, parents, sees, question = self.plan_request(n, rows)
        parts = [self.brief()]
        if sees:
            parts += ["\n## Every hypothesis tested so far\n\n", register_text(rows),
                      "\n\n## Lessons the proposers drew from their results (checked against the numbers)\n\n",
                      lessons_text(rows), "\n\n## The critics' notes\n\n", self._critics(),
                      "\n\n## From other projects (their ideas and outcomes on their own data: an idea may carry over, "
                      "a result does not)\n\n", self.others_text(), "\n"]
        for i, p in enumerate(parents):
            parts.append(f"\n## Hypothesis {i + 1}: {p['id']}, {p.get('outcome')}\n\n```json\n"
                         f"{json.dumps(p.get('idea', {}), indent=1)}\n```\n\nMeasured: {register_text([p])}\n\n"
                         + self._code_block(p))
        task = {"new": f"Propose a new hypothesis, thinking from {view}. Break this assumption if you can: {broken}."
                       + (" Do not repeat any hypothesis above." if sees else
                          " You are not shown what others proposed: think from scratch."),
                "mutate": "Hypothesis 1 showed a gap. Propose a variant that would widen it or make its detector "
                          "find the signal at lower strength, or a nearby signal it would also cover.",
                "combine": "Hypotheses 1 and 2 each showed a gap. Propose one hypothesis joining what each covers.",
                "revisit": "Hypothesis 1 failed or showed no gap. Say why, from its numbers, and propose what it "
                           "should have been, or the idea it points to instead.",
                "explain": (question or {}).get("text", "") + " Your hypothesis is linked to both.",
                "explain-observation": (question or {}).get("text", "")}[kind]
        parts.append(f"\n## This request ({kind})\n\n{task}\n{self.ANSWER}")
        return "".join(parts), {"kind": kind, "viewpoint": view, "assumption_key": broken,
                                "parents": [p["id"] for p in parents], "saw_register": sees,
                                **({"question": question["qid"], "trigger": question["trigger"]} if question else {})}

    def independent_request(self, row):
        i = row.get("idea", {})
        words = {k: i.get(k) for k in ("name", "idea", "why_real", "strength_unit") if i.get(k)}
        return (f"{self.brief()}\n## Your task\n\nAnother proposer described the signal below. Write your own "
                "signal.py for it, from this description alone: plant(view, rng, strength), as above, at a random "
                f"place, saying where. Do not write a detector.\n\n```json\n{json.dumps(words, indent=1)}\n```\n\n"
                "Answer with one ```python signal block.\n")

    @staticmethod
    def lessons_request(row):
        fields = {k: row.get(k) for k in ("outcome", "measures", "stages", "failed_stage", "error")}
        return (f"Your hypothesis {row['id']} ({row.get('idea', {}).get('name', '')}) was tested. The measurements:"
                f"\n\n```json\n{json.dumps(fields, indent=1)[:12000]}\n```\n\nWrite what later proposers should learn "
                'from it. Answer with one JSON block: {"outcome": "the outcome above, exactly", "gap": [the gap '
                'strengths above], "lessons": "at most 120 words"}. The first two are checked against the '
                "measurements.\n")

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
                '{"plausibility": 1 to 5, "prior_art": "published", "close" or "none found", "references": [...]}.\n')

    # --- taking answers in -------------------------------------------------------------------

    def guarded(self, files):
        needs = {role: fn for r in RECORDS.values() for role, fn in r}
        return [f"{role}: {p}" for role, src in files.items()
                for p in guard_mod.guard(src, needs[role], set(self.d.IMPORTS))]

    def take(self, answer, name, meta, test=True):
        """An answer kept whole, its hypothesis extracted and guarded, written to its folder and tested."""
        folder = self.HYP / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "answer.md").write_text(answer, encoding="utf-8")
        got = extract(answer)
        if isinstance(got, str):
            row = {"id": name, "utc": _now(), "idea": meta, "outcome": "failed", "failed_stage": "answer",
                   "error": got, "folder": str(folder)}
            _append(self.REGISTER, row)
            self.say(f"{name}: {got}")
            return row
        idea, files = got
        idea = dict(idea, **meta)
        (folder / "idea.json").write_text(json.dumps(idea, indent=1), encoding="utf-8")
        for role, src in files.items():
            (folder / f"{role}.py").write_text(src, encoding="utf-8")
        problems = self.guarded(files)
        if problems:
            row = {"id": name, "utc": _now(), "record": idea["record"], "idea": idea, "outcome": "failed",
                   "failed_stage": "guard", "error": "refused: " + "; ".join(problems[:8]), "folder": str(folder)}
            _append(self.REGISTER, row)
            self.say(f"{name}: refused ({'; '.join(problems[:5])})")
            return row
        return self.test(folder) if test else None

    def take_independent(self, row, answer, model):
        folder = Path(row["folder"])
        (folder / "independent_answer.md").write_text(answer, encoding="utf-8")
        found = re.findall(r"```python[ \t]*(?:signal)?[^\n]*\n(.*?)```", answer, flags=re.S)
        problems = ["no ```python signal block"] if not found else \
            guard_mod.guard(found[-1], "plant", set(self.d.IMPORTS))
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
        """n_hyp requests. Dry (the default): the first request written to the inbox, nothing sent. `ask`, a
        function (text, model, tools) -> answer, stands in for the generator (any provider)."""
        if live and generator != "manual" and ask is None:
            self.d.ready()
            ask = PROVIDERS[generator](self.d.NAME)
        self.queue_domain_questions()
        have = [int(p.name[1:5]) for p in self.HYP.glob("x[0-9][0-9][0-9][0-9]_*")] if self.HYP.exists() else []
        start = 1 + max(have, default=0)
        for n in range(start, start + n_hyp):
            text, meta = self.request(n)
            proposer = model or self.d.PROPOSERS[n % len(self.d.PROPOSERS)]
            meta = dict(meta, proposer=proposer if live and generator != "manual" else "by hand")
            name = f"x{n:04d}_{meta['kind']}"
            if not live or generator == "manual":
                self._write_request(name, text, dict(meta, request="hypothesis"))
                if not live:
                    break
                continue
            self.say(f"{name}: asking ({meta['kind']}, {meta['viewpoint']}, register "
                     f"{'shown' if meta['saw_register'] else 'not shown'})", flush=True)
            try:
                row = self.take(ask(text, proposer, ""), name, meta)
                if row and row.get("stages", {}).get("independent", {}).get("status", "").startswith("pending"):
                    other = models.other_model(proposer)
                    row = self.take_independent(row, ask(self.independent_request(row), other, ""), other) or row
                if row and row.get("outcome") != "failed" and row.get("record") != "reasoning":
                    lessons, ok, why = check_lessons(row, ask(self.lessons_request(row), proposer, ""))
                    self.note(row["id"], lessons=lessons, lessons_checked=ok, lessons_mismatch=why)
                if row and (row.get("record") == "reasoning" or n % CRITIC_EVERY == 0):
                    who = critic_model or models.other_model(proposer)
                    tools = models.CRITIC_TOOLS if generator == "claude" else ""
                    crit = ask(self.critic_request(row), who, tools)
                    self.NOTES.mkdir(parents=True, exist_ok=True)
                    (self.NOTES / f"critic_{n:04d}.md").write_text(
                        f"<!-- critic: {who}; proposer: {proposer} ({generator}); web search: "
                        f"{'yes' if tools else 'no'} -->\n" + crit, encoding="utf-8")
                    self.note(row["id"], critic_model=who, **parse_critic(crit))
            except RuntimeError as e:
                self.say(f"  {name}: a call failed: {str(e)[-300:]}")

    def collect(self):
        """Answers saved by hand beside their requests in the inbox, taken in by what they answer."""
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
                self.take(text, name, meta)
            elif what == "independent" and meta.get("of") in rows:
                self.take_independent(rows[meta["of"]], text, meta.get("model", "by hand"))
            elif what == "lessons" and meta.get("of") in rows:
                lessons, ok, why = check_lessons(rows[meta["of"]], text)
                self.note(meta["of"], lessons=lessons, lessons_checked=ok, lessons_mismatch=why)
            elif what == "critic" and meta.get("of") in rows:
                self.note(meta["of"], critic_model=meta.get("model", "by hand"), **parse_critic(text))
            else:
                self.say(f"{name}: nothing to take it into")
                continue
            done.write_text(_now(), encoding="utf-8")

    def seed(self, n_blocks=None, search=True):
        """The project's hand-made hypotheses (its SEEDS folder), each copied to its folder and tested once; for
        each with a gap, the request for its independent version is written to the inbox (not sent)."""
        self.queue_domain_questions()
        if not self.d.SEEDS:
            raise Failed("the domain names no SEEDS folder")
        done = {r["id"] for r in self.register() if r.get("format") == FORMAT}
        for src in sorted(p for p in Path(self.d.SEEDS).iterdir() if p.is_dir()):
            hid = f"seed_{src.name}"
            if hid in done:
                continue
            folder = self.HYP / hid
            shutil.copytree(src, folder, dirs_exist_ok=True)
            row = self.test(folder, n_blocks=n_blocks, search=search)
            if row.get("stages", {}).get("independent", {}).get("status", "").startswith("pending"):
                self._write_request(f"{hid}.independent", self.independent_request(row),
                                    {"request": "independent", "of": hid})


class Worker:
    """worker.py on one block, sandboxed as the domain says."""

    def __init__(self, engine, sources, block):
        d = engine.d
        cmd, hide, path = engine._command()
        self.op_s = d.OP_S
        d.out.mkdir(parents=True, exist_ok=True)
        self.err = open(d.out / "worker.err", "a", encoding="utf-8")
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, text=True,
                                  encoding="utf-8")
        self.errpath = d.out / "worker.err"
        try:
            self._send(dict(sources, adapter=path(d.ADAPTER), project=path(d.PROJECT) if d.PROJECT else None,
                            block=path(block), imports=sorted(d.IMPORTS), hide=hide, timeout_s=d.CALL_S,
                            mem_gb=d.MEM_GB))
            got = self._read(STARTUP_S)
        except Failed:
            self.close()
            raise
        if not got.get("ready"):
            self.close()
            raise Failed(got.get("error") or "the worker did not start")
        self.controls = got["controls"]
        if self.controls < 2:
            self.close()
            raise Failed(f"the adapter gives {self.controls} control arrangements: at least two are needed, one to "
                         "set a threshold and one to test it")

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


def _found(best, plain_best, thr):
    """An item counts as found: a score over the threshold on it, and none there on the plain data."""
    return int(best is not None and best > thr and not (plain_best is not None and plain_best > thr))


def measures(row, classes):
    """The hypothesis's measures, each apart: nothing combines them."""
    st = row.get("stages", {})
    m = {"gap": st.get(classes[0], {}).get("gap")}
    for c in classes[1:]:
        if st.get(c, {}).get("gap") is not None:
            m[f"{c}_gap"] = st[c]["gap"]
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
        main = next((v for v in st.values() if isinstance(v, dict) and "by_strength" in v), {})
        curve = ", ".join(f"{s}: baseline {v['baseline']}, detector {v['detector']}"
                          for s, v in main.get("by_strength", {}).items())
        lines.append(f"- {r['id']} [{r.get('record', 'recovery')}, {i.get('kind', '?')}, {i.get('viewpoint', '?')}] "
                     f"{i.get('name', '')}: breaks '{i.get('assumption_broken', '?')}'. {r.get('outcome')}"
                     + (f" (at stage {r['failed_stage']}: {r.get('error', '')[-200:]})" if r.get("failed_stage") else "")
                     + "".join(f"; {k} {v}" for k, v in r.get("measures", {}).items())
                     + (f"; critic plausibility {n['plausibility']}/5, prior art: {n.get('prior_art')}"
                        if "plausibility" in n else "")
                     + (f". By strength: {curve}" if curve else ""))
    return "\n".join(lines) or "(nothing tested yet)"


def lessons_text(rows, last=8):
    got = [(r["id"], r["notes"]["lessons"]) for r in rows if r.get("notes", {}).get("lessons_checked")]
    return "\n".join(f"- {h}: {t[:600]}" for h, t in got[-last:]) or "(none yet)"


def extract(answer):
    """(idea dict, {role: source}) from an answer; a str saying what is missing if not."""
    idea = re.findall(r"```json\s*\n(.*?)```", answer, flags=re.S)
    if not idea:
        return "the answer needs a ```json block"
    try:
        got = json.loads(idea[0])
    except ValueError as e:
        return f"the JSON block does not parse: {e}"
    if not isinstance(got, dict):
        return "the JSON block is not an object"
    record = str(got.get("record", "recovery")).strip().lower()
    if record not in RECORDS:
        return f"unknown record kind {record!r}: recovery, observation or reasoning"
    got["record"] = record
    files = {}
    for role, _ in RECORDS[record]:
        found = re.findall(rf"```python[ \t]+{role}[^\n]*\n(.*?)```", answer, flags=re.S)
        if not found:
            return f"a {record} needs a ```python {role} block"
        files[role] = found[-1]
    if record == "reasoning":
        got["argument"] = re.sub(r"```json\s*\n.*?```", "", answer, count=1, flags=re.S).strip()[:20000]
    return got, files


def check_lessons(row, answer):
    """(lessons, checked, why not): the outcome and gap the proposer states must be the measured ones."""
    blocks = re.findall(r"```json\s*\n(.*?)```", answer, flags=re.S) or [answer]
    try:
        got = json.loads(blocks[-1])
    except ValueError:
        return None, False, "no JSON"
    lessons = str(got.get("lessons", ""))[:2000]
    if got.get("outcome") != row.get("outcome"):
        return lessons, False, f"outcome {got.get('outcome')!r} is not {row.get('outcome')!r}"
    want = sorted(row.get("measures", {}).get("gap") or [])
    try:
        said = sorted(float(x) for x in got.get("gap") or [])
    except (TypeError, ValueError):
        return lessons, False, f"gap {got.get('gap')!r} is not a list of numbers"
    if said != want:
        return lessons, False, f"gap {got.get('gap')} is not {want}"
    return lessons, True, None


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
    r = sub.add_parser("run")
    r.add_argument("--hypotheses", type=int, default=1)
    r.add_argument("--live", action="store_true")
    r.add_argument("--generator", choices=("manual", *PROVIDERS), default="claude")
    r.add_argument("--model")
    r.add_argument("--critic-model")
    sub.add_parser("collect")
    sub.add_parser("register")
    a = ap.parse_args(argv)
    try:
        e = Engine(a.domain)
        if a.cmd == "seed":
            e.seed(a.blocks, not a.no_search)
        elif a.cmd == "test":
            e.test(a.folder, a.blocks, search=not a.no_search)
        elif a.cmd == "run":
            e.run(a.hypotheses, a.live, a.generator, a.model, a.critic_model)
        elif a.cmd == "collect":
            e.collect()
        else:
            print(register_text(e.register()))
    except (models.Refused, Failed) as err:
        print(f"stopped: {err}")
        sys.exit(2)


if __name__ == "__main__":
    main()
