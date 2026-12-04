# The research engine

Models propose ideas about a project's data, and every proposal is tested the same way: on the project's own
data, against controls, against the project's own method, and kept in a register whether it worked or not. Later
proposers read what came before. It began as SignalSearchYoke's exploration engine (`tools/explore.py`, 4 Dec
2026) and was made general here the same day, so that any project can use it, astronomy or not (Ryan, 4 Dec 2026).

The engine knows nothing of what the data are. It deals in arrays, arrangements of them, scores and "does this
detection lie on what was planted". A project says what those mean in two files of its own.

| File | What it does |
|---|---|
| `engine.py` | The stages, gates, register, ledger, questions, requests to models, and the command line |
| `worker.py` | One block and one hypothesis's code, sandboxed; also says what a project's adapter defines |
| `stats.py` | Thresholds set on calibration controls; false rates on held-out controls with Poisson bounds and a verdict |
| `guard.py` | Refuses a model's code before it runs: imports outside the project's list, file, frame and ctypes access |
| `models.py` | `claude -p` and the Anthropic API, under a weekly stop and a monthly cap shared by every project |
| `example/` | A project with nothing of astronomy in it (a row of sensors), used by the tests and as a template |

```bash
python ~/common/research/engine.py --domain DOMAIN.py seed      # the project's hand-made hypotheses, tested
python ~/common/research/engine.py --domain DOMAIN.py test DIR  # one hypothesis folder
python ~/common/research/engine.py --domain DOMAIN.py run       # dry: writes the next request to the inbox
python ~/common/research/engine.py --domain DOMAIN.py run --live --hypotheses 4   # asks models (costs usage)
python ~/common/research/engine.py --domain DOMAIN.py collect   # answers saved by hand in the inbox, taken in
python ~/common/research/engine.py --domain DOMAIN.py register  # the register, one line a hypothesis

cd ~/common/research && /home/facepipe/CTPaperTradingDashboard/venv/bin/python3 -m pytest   # its tests, about 70 s
```

The engine runs on the project's own Python (numpy needed; `anthropic` only for `--generator api`). A run of more
than a minute goes through `cj run`, as any long job. One run a project at a time (a second is refused).

## What a project gives

**Its domain** (a Python module, given by path): `NAME`; `OUT` (where its register, ledger and hypotheses go);
`ADAPTER` (the file below); `CLASSES` (its classes of block, the main one first) and `blocks(cls)`; `BASELINE`
(its own method, in words); the words of its brief (`BRIEF_INTRO`, `BRIEF_DATA`, `BRIEF_CODE`, `BRIEF_GOOD`) and
the `VIEWPOINTS` and `ASSUMPTIONS` requests rotate through. Optional, with the engine's defaults:

| Setting | Default | What it decides |
|---|---|---|
| `REQUIRED` | the main class | the classes where a gap must show before anything goes further |
| `FALSE_RATE_GATE` | `"stop_failed"` | what the held-out false-rate verdict blocks: `"record"` (nothing), `"stop_failed"` (a failed one), `"must_show"` (anything not shown) |
| `REPLICATE` | the required classes | the classes where the independent version must confirm the gap |
| `SEARCH` | `"where_gap"` | search only classes that showed a gap and pass the gate, or `"all"` that pass the gate |
| `held_out(block)` | none | blocks kept for a final test: the engine refuses to run on one |
| `DEPENDS` | none | the project's files its adapter's method uses: a change to one reruns stored results |
| `fingerprint(block)` | names, sizes and times of the block's files | what says a block's data changed |
| `measures(stage, done)` | none | the project's own measures of a stage (alerts a day, say), recorded beside the engine's |
| `EXPERIMENTS` | none | kinds of record of the project's own: `{kind: {"roles": {role: function}, "evaluate": f, "describe": words}}` |
| `PUBLISH`, `RECEIVE` | False, True | whether its findings go to other projects; whether it is shown theirs |
| `STRENGTHS`, `RATE`, `GAP_DETECTOR`, `GAP_BASELINE`, `TEST_BLOCKS` | (0.3 ... 300), 0.1, 0.5, 0.2, 10 | the test itself |
| `SANDBOX` | `"unshare"` | `"unshare"` (Linux), `"wsl:DISTRO"` (the host is Windows); `"none"` only with `RESEARCH_UNSANDBOXED=1`, never live |
| `PYTHON`, `PROJECT` | the engine's Python, none | the worker's interpreter; a folder put on its path for the adapter |
| `IMPORTS` | math, numpy and the like | what hypothesis code may import (the project's own modules may be added) |
| `CALL_S`, `MEM_GB`, `OP_S` | 120, 6, 3600 | the limits on each call of a hypothesis's code, and on one trial |
| `SEEDS` | none | a folder of hand-made hypotheses, each a folder like the ones models write |
| `questions()`, `ready()`, `block_key(block)` | none | its own unexplained observations; a check before a live run; a block's name for seeds |
| `PROPOSERS` | Opus and Sonnet | the models asked, balanced against the memory treatment |

**Its adapter**, run inside the sandbox: `load`, `arrays`, `controls`, `view`, `planted`, `truth`, `hit` and
`baseline`, and optionally `verify` (that what a planting changed is what it said it planted) and `IMPORTS`
(worker.py's docstring says what each takes and returns). The baseline is the project's own method, trusted, run
in the worker; it returns scored candidates, so it is compared with the detector at the same false rate by the
same rule.

How the three projects it was designed against would fit it (none uses it yet):

| | SignalSearchYoke | SungrazerYoke | telescopeyoke (archive light curves) |
|---|---|---|---|
| A block | six looks, ON/OFF, of one coarse channel | a window of coronagraph frames | one star's light curve, a quarter or sector |
| Arrays | the looks' spectra | the frames (N, H, W) | the flux |
| Controls | wrong choices of ON looks | the frames with their times shuffled | the flux turned upside down, or its days shuffled |
| Planted | a signal | a comet on a family orbit | a dip, an exocomet transit |
| Baseline | its search and cadence test | its stacked and velocity searches | its dip search (1% floor) |
| A hit | frequency in the planted band | position at that frame's time | time inside the planted dip |
| Classes | clean, crowded (HIP 17147) | per camera, per season | quiet stars, active stars |
| Its own measures | | unexplained alerts a day, from false candidates | |

## Design decisions

- **The models write hypotheses, never the test.** Thresholds, controls, gates, baselines and evaluators are the
  project's code and the engine's; a model's code runs only in the roles a kind names, guarded (on every path, a
  folder put in by hand too) and sandboxed. A strategy that learns which requests pay would replace
  `Engine.plan_request` and nothing else.
- **Three kinds of record here, more from a project.** Recovery, observation and reasoning are the engine's. A
  project adds its own in `EXPERIMENTS`: the roles its proposers write, and a function of the project's that
  evaluates them with `Engine.call_blocks` (a role on blocks, true and control, in the same sandbox). The example's
  tests add one. Common's code does not change for a new kind.
- **Gates are the project's.** `REQUIRED` says where a gap must show, `FALSE_RATE_GATE` what the false-rate
  verdict blocks, `REPLICATE` where the independent version must confirm it, `SEARCH` where the detector may look.
  A method that works in quiet data and fails in busy data is recorded as exactly that, with both measures.
- **Thresholds are never tested on the runs that set them.** The adapter's control arrangements are split: the
  even ones set the detector's threshold and the baseline's cut, the odd ones measure the false rate. The ledger
  gives runs with anything over the threshold and false candidates in all (what a search would have to look at),
  each with its 95% bounds, and a verdict on the runs: "shown" (the upper bound is within RATE), "failed" (the
  lower bound is over it) or "insufficient". Showing 0.1 a run takes about 30 held-out runs with nothing over;
  ten blocks of two held-out controls cannot, and the ledger says so. No outcome says "validated".
- **A result is what ran it.** Each block's runs are kept with a key of everything that could change them (the
  hypothesis's code, the block's files, the adapter, worker and `DEPENDS`, the strengths, limits and imports) and
  the provenance of the run (when, common's commit, the code hashes). A change reruns only what it touches; an
  interrupted stage resumes at the blocks not yet kept. Ledger rows give "ran" (from the stored blocks) and
  "analysed" (now) apart, so reused results are never stamped with code that did not make them. The domain file
  as a whole is not in the key (rewording its brief would rerun hours of trials); the settings that change runs
  are.
- **The memory's worth can be measured.** Requests come in cells of 2 x len(PROPOSERS): every proposer is asked once
  with the register and once without, for the same kind, viewpoint and assumption. Each request records its
  memory as "full", "parents" (no register, but parent hypotheses shown) or "none"; "full" against "none" on "new"
  requests is the clean comparison.
- **What is measured and what is said are kept apart.** The register is the engine's measurements. A proposer's
  lessons are kept only if the outcome and gap it states match the measurements, and are shown as its
  interpretation (provisional, untested), never as findings; critics' notes are shown as arguments.
- **What crosses between projects is words, and only by choice.** A project with `PUBLISH` set puts each
  hypothesis's idea, outcome (negative ones too; code failures not), measures and interpretation (marked as such)
  in one shared file, with its source (register id, commit, code hashes), its block names and any paths scrubbed
  from the text. Blocks, leads and data never go there. A project with `RECEIVE` set is shown other projects'
  latest, labelled as measured on their own data: an idea may carry over, a result does not.
- **One budget for every project, kept under a lock.** The calls log and its lock live in the job system's register
  folder for the computer (`.local/state/common-jobs/research` in the Windows user's home, which WSL reaches
  through `/mnt/c`), so engines on Windows and in WSL count against the same limits. An API call's most possible
  cost is reserved under the lock before it is sent and settled with its real cost after; a reservation never
  settled stays counted. The `claude -p` stop reads the account's own weekly usage from the newest call.
- **Experimental code reaches nothing.** In the sandbox it has no network, no home folders, drives, `/tmp`,
  `/var/tmp` or `/dev/shm`, no environment, and cannot import a module not loaded before the files were hidden.
  The hiding is locked (a nested user and mount namespace, an unprivileged id, no capabilities, no new
  privileges), so code reaching libc past the guard cannot undo it. Each call runs in its own child that cannot
  write a file, fork, or reach stdout (so it cannot forge an answer), and has no descriptor but its answer's pipe.
  The detector runs in a server forked before the signal's code, any seed or any planted truth reached the
  worker, so it cannot find them in its own memory. numpy runs single-threaded in the worker, since the kernel
  gives a threaded process no new namespace.

## What has been checked, and what has not

Checked (4 Dec 2026) by the tests, 37 of them, about 70 s:
- the statistics, the three verdicts and the false-candidate count; the guard on every path;
- held-out blocks refused; the gates (`must_show` stops a gap whose false rate is not shown; the noisy class
  required); replication in both classes; a planting that lies refused by the adapter's `verify`;
- stored blocks reused with their own provenance; a lost block, a changed data file and a changed `DEPENDS` file
  each rerun exactly what they touch;
- the balanced request design, and "parents" told from "none"; lessons shown as interpretation; publishing off
  by default, scrubbed, with negative outcomes and provenance, receiving optional;
- three reservations at once at $98 of $100: one goes, two are refused; settling replaces the reservation;
- one run a project at a time; a project's own kind of record, end to end;
- the sandbox against code written to get out, the guard bypassed: it sees no home folders or drives; cannot
  unmount the hiding, write to `/var/tmp`, `/dev/shm`, `/tmp`, `/`, `/etc` or `/usr`, fork, or reach the
  network; a detector searching its memory finds no planted truth; a print cannot forge an answer. Before this
  work the truth, the forking and the writes to `/var/tmp` and `/dev/shm` were all reachable;
- the example end to end, unsandboxed and sandboxed: its mover shows a gap confirmed by its independent version,
  its two controls show none; the manual workflow (a request written, an answer collected and tested); the live
  workflow with a stand-in model (hypothesis, independent version, lessons, critic).

Not yet:
- **No real project runs on it.** SignalSearchYoke still runs its own copy. Moving it over means its own session
  writes its domain and adapter, runs its seeds through both engines, explains every difference (the split
  controls, the false-rate gate, its pipeline cut as scores rather than a fixed list of cuts), and only then
  removes its copy.
- **No real model has been asked through it**, and the `wsl:` sandbox (a Windows host) has not run from here.
- **The weekly stop is a reading of the past**: projects calling at the same moment can each pass it, so it can be
  overshot by one call a project running at once.
- **The sandbox is a set of tested walls, not a proof.** It hides a list of folders rather than building a
  filesystem from an allowlist; the rest of the system (`/usr`, `/etc`) is readable. Python modules loaded before
  the hiding (ctypes among them) can be imported by code that bypasses the guard; the tests show what that code
  can and cannot do with them.
- Nothing has shown the register or the shared findings make proposals better; the balanced design exists so that
  can be measured once there are enough results.

Limits: the sandbox needs Linux user namespaces (WSL has them; macOS has none); planting happens in the true
arrangement only; cross-tests use the main class only; held-out data are protected only as well as a domain's
`held_out` names them; scrubbing removes block names and paths from published text, not every number a proposer
might quote.
