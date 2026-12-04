# The research engine

Models propose ideas about a project's data, and every proposal is tested the same way: on the project's own
data, against controls, against the project's own method, and kept in a register whether it worked or not. Later
proposers read what came before. It began as SignalSearchYoke's exploration engine (`tools/explore.py`, 4 Dec
2026) and was made general here the same day, so that any project can use it, astronomy or not (Ryan, 4 Dec 2026).

The engine knows nothing of what the data are. It deals in arrays, arrangements of them, scores and "does this
detection lie on what was planted". A project says what those mean in two files of its own.

| File | What it does |
|---|---|
| `engine.py` | The stages, statistics, register, ledger, questions, requests to models, and the command line |
| `worker.py` | One block and one hypothesis's code, sandboxed; also says what a project's adapter defines |
| `stats.py` | Thresholds set on calibration controls, false rates on held-out controls with Poisson bounds, intervals |
| `guard.py` | Refuses a model's code before it runs: imports outside the project's list, file and frame access |
| `models.py` | `claude -p` and the Anthropic API, under a weekly stop and a monthly cap shared by every project |
| `example/` | A project with nothing of astronomy in it (a row of sensors), used by the tests and as a template |

```bash
python ~/common/research/engine.py --domain DOMAIN.py seed      # the project's hand-made hypotheses, tested
python ~/common/research/engine.py --domain DOMAIN.py test DIR  # one hypothesis folder
python ~/common/research/engine.py --domain DOMAIN.py run       # dry: writes the next request to the inbox
python ~/common/research/engine.py --domain DOMAIN.py run --live --hypotheses 4   # asks models (costs usage)
python ~/common/research/engine.py --domain DOMAIN.py collect   # answers saved by hand in the inbox, taken in
python ~/common/research/engine.py --domain DOMAIN.py register  # the register, one line a hypothesis

cd ~/common/research && /home/facepipe/CTPaperTradingDashboard/venv/bin/python3 -m pytest   # its tests, about 40 s
```

The engine runs on the project's own Python (numpy needed; `anthropic` only for `--generator api`). A run of more
than a minute goes through `cj run`, as any long job.

## What a project gives

**Its domain** (a Python module, given by path): `NAME`; `OUT` (where its register, ledger and hypotheses go);
`ADAPTER` (the file below); `CLASSES` (its classes of block, the main one first) and `blocks(cls)`; `BASELINE`
(its own method, in words); the words of its brief (`BRIEF_INTRO`, `BRIEF_DATA`, `BRIEF_CODE`, `BRIEF_GOOD`) and
the `VIEWPOINTS` and `ASSUMPTIONS` requests rotate through. Optional, with the engine's defaults:

| Setting | Default | What it decides |
|---|---|---|
| `REQUIRED` | the main class | the classes where a gap must show before anything goes further |
| `SEARCH` | `"where_gap"` | search only the classes that showed a gap, or `"all"` |
| `held_out(block)` | none | blocks kept for a final test: the engine refuses to run on one |
| `STRENGTHS`, `RATE`, `GAP_DETECTOR`, `GAP_BASELINE`, `TEST_BLOCKS` | (0.3 ... 300), 0.1, 0.5, 0.2, 10 | the test itself |
| `SANDBOX` | `"unshare"` | `"unshare"` (Linux), `"wsl:DISTRO"` (the host is Windows), `"none"` (tests only) |
| `PYTHON`, `PROJECT` | the engine's Python, none | the worker's interpreter; a folder put on its path for the adapter |
| `IMPORTS` | math, numpy and the like | what hypothesis code may import (the project's own modules may be added) |
| `CALL_S`, `MEM_GB`, `OP_S` | 120, 6, 3600 | the limits on each call of a hypothesis's code, and on one trial |
| `SEEDS` | none | a folder of hand-made hypotheses, each a folder like the ones models write |
| `questions()` | none | the project's own unexplained observations, for "explain-observation" requests |
| `ready()` | none | raises if a live run must not start (SignalSearchYoke: its check has not passed today) |
| `block_key(block)` | the block as given | a block's name for seeds, so results don't change when the data move |
| `PROPOSERS`, `SHARE` | Opus and Sonnet in turn, True | the models asked; whether findings are offered to other projects |

**Its adapter**, run inside the sandbox: `load`, `arrays`, `controls`, `view`, `planted`, `truth`, `hit` and
`baseline` (worker.py's docstring says what each takes and returns), and `IMPORTS`. The baseline is the project's
own method, trusted, run in the worker; it returns scored candidates, so it is compared with the detector at the
same false rate by the same rule.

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

## Design decisions

- **Three kinds of record, fixed here**: recovery (plant and detect: can a new method find what the project's
  misses?), observation (a number in the true arrangement against the controls) and reasoning (argued, never
  supported until it becomes one of the other two). A fourth kind is added here, in common, when a project needs
  one, rather than a plug-in system for evaluators that nothing uses yet.
- **The models write hypotheses, never the test.** Thresholds, controls, gates and the baseline are the project's
  code and the engine's; a model's code runs only as `plant`, `detect` or `measure`, guarded and sandboxed. A
  strategy that learns which requests pay would replace `Engine.plan_request` and nothing else.
- **Gates are the project's.** `REQUIRED` says where a gap must show and `SEARCH` where the detector may look. A
  method that works in quiet data and fails in busy data is recorded as exactly that, with both measures.
- **Thresholds are never tested on the runs that set them.** The adapter's control arrangements are split: the
  even ones set the detector's threshold and the baseline's cut, the odd ones measure the false rate, reported
  with its 95% Poisson upper bound and whether that bound shows `RATE`. Showing 0.1 a run takes about 30
  held-out runs with nothing over; ten blocks of two held-out controls (20 runs) cannot, and the ledger says so.
- **What crosses between projects is words.** Each project's ideas, outcomes, measures and checked lessons go in
  one shared file (`~/.local/state/research-engine/findings.jsonl`); proposers that are shown the register are
  also shown other projects' latest. Blocks, leads and data never go there, so nothing of one project's data,
  held-out or not, reaches another's. An idea may carry over; a result does not, and the brief says so.
- **One budget for every project.** The `claude -p` weekly stop reads the account's own usage, which every call
  reports, from one log shared by all projects (`calls.jsonl` beside the findings; `RESEARCH_CALLS_LOG` moves
  it), and the API's monthly cap counts every project's spend.
- **Every result says what made it**: each ledger and register row carries common's commit (with "+changes" if
  the research folder was not committed), the hashes of the domain, adapter, worker and hypothesis code, and the
  planting seeds come from the hypothesis, block and strength, so a stage reruns the same. A stage whose code,
  blocks and settings have not changed is reused, not rerun.
- **Experimental code reaches nothing.** Inside the sandbox it has no network, no home folders, no drives and no
  environment, and cannot import a module that wasn't loaded before the files were hidden. The hiding is then
  locked: the worker moves into a nested user and mount namespace (where the hiding mounts cannot be undone),
  with an unprivileged id and no capabilities, so code that reaches libc past the guard still cannot unmount
  them. numpy runs single-threaded in the worker, since the kernel gives a threaded process no new namespace. The engine never
  touches production systems or hardware; a project's adapter must not either.

## What has been checked, and what has not

Checked (4 Dec 2026), by the tests: the statistics; the guard; held-out blocks refused; the gates; the alternation
of requests with and without memory; that shared findings hold no data; and the example project end to end, both
unsandboxed and in the `unshare` sandbox: its mover hypothesis shows a gap that its independent version confirms,
then searches every block but the held-out one; its two controls (nothing planted, and what the method already
finds) show no gap; hypothesis code in the sandbox sees no home folders or drives, and code calling libc's `umount2` directly cannot
undo the hiding (it could before the lock was added).

Not yet:
- **No real project runs on it.** SignalSearchYoke still runs its own copy, which differs in the split controls
  (it sets and reports on the same runs) and in its pipeline cut (a fixed list of cuts rather than scores).
  Moving it over means its own session writes its domain and adapter, runs its seeds on both, explains every
  difference, and only then removes its copy.
- **No model has been asked through it.** `models.py` is SignalSearchYoke's calling code moved here with the
  project named in each row; its live path has not run from common.
- **The `wsl:` sandbox** (a Windows host) is ported from SignalSearchYoke and has not run from here.
- Nothing has shown the register or the shared findings make proposals better. The alternation exists so that
  can be measured, once there are enough results.

Limits: the sandbox needs Linux user namespaces (WSL has them; macOS has none, so `none` there is unsandboxed);
planting happens in the true arrangement only; cross-tests use the main class only; held-out data are protected
only as well as a domain's `held_out` names them.
