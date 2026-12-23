# The research engine

Models propose ideas about a project's data, and every proposal is tested the same way: on the project's own
data, against controls, against the project's own method, and kept in a register whether it worked or not. Later
proposers read what came before. It began as SignalSearchYoke's exploration engine (`tools/explore.py`, 4 Dec
2026) and was made general here the same day, so that any project can use it, astronomy or not (Ryan, 4 Dec 2026).

Where each project using it stands, and each week's log, are kept by the coordinating session in the private
`Ryan-Clinton/common` repository (`research/COORDINATION.md`), with this folder's files linked there so the path
every project uses, `~/common/research/engine.py`, still works.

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
python research/engine.py --domain DOMAIN.py seed      # the project's hand-made hypotheses, tested
python research/engine.py --domain DOMAIN.py test DIR  # one hypothesis folder
python research/engine.py --domain DOMAIN.py run       # dry: writes the next request to the inbox
python research/engine.py --domain DOMAIN.py run --live --hypotheses 4   # asks models (costs usage); one cell is 2 x PROPOSERS
python research/engine.py --domain DOMAIN.py collect   # answers saved by hand in the inbox, taken in
python research/engine.py --domain DOMAIN.py retake x0001_new   # a saved answer it could not read, read again (no call)
# a saved hypothesis that failed on the project's own code is tested again with `test DIR` under its own id: the
# register keeps its last row, so it counts once in tried
python research/engine.py --domain DOMAIN.py register  # the register, one line a hypothesis

cd research && python -m pytest   # its tests, about 2 min (numpy and pytest needed)
```

The engine runs on the project's own Python (numpy needed; `anthropic` only for `--generator api`). A run of more
than a minute goes through `cj run`, as any long job. One process a project at a time: `run`, `seed`, `test` and
`collect` hold the project's lock for as long as they work, renewing it, and a second is refused.
A live run first asks for what earlier hypotheses are still owed (the register's `follow_up_owed`): independent
versions (a seed's with a gap, or one whose call failed), then the lessons and critic a model's hypothesis never
got (its answer taken in again by `retake`, or the run stopped), so every hypothesis's workflow is completed before
a comparison of conditions counts it. Then each new hypothesis: its proposal and lessons, an independent version when it shows a gap, and a critic every
fourth request (so 13 to 19 calls for a cell of six). Each `claude -p` call runs with `--safe-mode`, so no CLAUDE.md,
plugin, hook or output style of the machine reaches the model. Code fenced as plain ```python, with no role named,
is taken in the record's order (signal, then detector), and the guard refuses a block in the wrong place.

## What a project gives

**Its domain** (a Python module, given by path): `NAME`; `OUT` (where its register, ledger and hypotheses go);
`ADAPTER` (the file below); `CLASSES` (its classes of block, the main one first) and `blocks(cls)` (in an order whose first `TEST_BLOCKS` stand for the whole class, since the engine tests on those: interleave sources, sites or dates rather than sorting by name; on 19 Dec 2026 SignalSearchYoke's name order made every test block one star's); `BASELINE`
(its own method, in words); the words of its brief (`BRIEF_INTRO`, `BRIEF_DATA`, `BRIEF_CODE`, `BRIEF_GOOD`) and
the `VIEWPOINTS` and `ASSUMPTIONS` requests rotate through. Optional, with the engine's defaults:

| Setting | Default | What it decides |
|---|---|---|
| `REQUIRED` | the main class | the classes where a gap must show before anything goes further (never empty) |
| `CAL_RATE` | None (= `RATE`) | the share of calibration runs the threshold lets over, stricter than `RATE`. With the two equal, the held-out runs come out over the threshold at about `RATE` too, so their verdict (upper 95% bound within `RATE`) can't be "shown" however many runs (SignalSearchYoke, 16 Dec 2026). At `CAL_RATE` 0.05 against a `RATE` of 0.1, about 80 to 100 held-out runs show it. A stricter threshold also lowers what the detector finds, so gaps may shrink; the verdict is still against `RATE` |
| `REFERENCE` | None | a `signal.py` the project wrote (a path from the domain's folder), planting what it truly wants found. Every detector with a gap is then run on it at its own threshold in each required class, on the same plantings whoever proposed it, its plain and control runs reused; the result is kept as the `reference` stage. Without it a detector can win on shapes it planted itself while finding nothing the project is after (SungrazerYoke, 18 Dec 2026: four gaps on self-chosen faint shapes, none of which added a reported comet) |
| `REFERENCE_GATE` | "record" | "record" keeps the reference result beside the gap; "must_gap" stops a hypothesis with no gap on the reference before its independent version is asked for |
| `FALSE_RATE_GATE` | `"stop_failed"` | what the held-out false-rate verdict blocks: `"record"` (nothing), `"stop_failed"` (a failed one), `"must_show"` (anything not shown) |
| `accept(cls, stage)` | none | the project's own acceptance of a class's stage (false candidates a day, say): None, or why not; a refusal stops it as the gate does. `stage["tried"]` is how many hypotheses of the kind have been tried, this one included (below) |
| `SCREEN` | none (off) | `{"strengths": some of STRENGTHS, "blocks": N, "audit_every": K}`: those strengths on the main class's first N blocks first; a hypothesis whose detector finds under `GAP_DETECTOR` at every one is "screened out (not fully tested)", kept in the register with its measures; one in K of those (chosen by its id) is tested in full anyway, so the screen's misses can be counted. The full test reuses the screen's trials (the same seeds) |
| `CONTROL_SPLIT` | `"arrangement"` | how the false rate is kept apart from the threshold: `"arrangement"` (odd control runs of the same blocks: screening) or `"block"` (one run of each block the threshold was not set on) or `"crossed"` (each half of the blocks sets a threshold the other half tests, one run of each block with the arrangement turning from block to block: every block held out and every arrangement among the runs tested, so a detector that answers to one arrangement shows, as do thresholds that do not carry across blocks; SungrazerYoke, 22 Dec 2026). A gap claimed for the whole class needs `"block"`: with `"arrangement"` the held-out runs come from the very blocks the threshold was set on, so a threshold that does not carry to the class's other blocks passes unseen (SignalSearchYoke, 19 Dec 2026: thresholds set on 10 blocks of one star let 39 to 45 of 120 runs of other blocks over, against 0.1) |
| `REPLICATE` | the required classes | the classes where the independent version must confirm the gap: within `REQUIRED`; empty for none (then everything is "unreplicated") |
| `SEARCH` | `"where_gap"` | search only classes that showed a gap and pass the gate, or `"all"` that pass the gate |
| `held_out(block)` | none | blocks kept for a final test: the engine refuses to run on one |
| `DEPENDS` | none | the project's files its adapter's method uses: a change to one reruns stored results |
| `fingerprint(block)` | names and SHA-256 of the block's files | what says a block's data changed |
| `measures(stage, done)` | none | the project's own measures of a stage (alerts a day, say), recorded beside the engine's |
| `EXPERIMENTS` | none | kinds of record of the project's own: `{kind: {"roles": {role: function}, "evaluate": f, "describe": words}}`; `evaluate` asks its roles through `engine.call_blocks` (with `at`, once a place in order, on the adapter's `view(state, plain, key, at)`); its roles may not be named `signal`, `detector` or `measure`, which the worker treats its own way |
| `OFFERED` | all | the kinds of record models may write here; a project whose adapter has no planting (no `planted`, `truth`, `hit` or `baseline`) offers only its own kinds and `reasoning`; one of another kind is refused at its test |
| `PUBLISH`, `RECEIVE` | False, True | whether its findings go to other projects; whether it is shown theirs |
| `STRENGTHS`, `RATE`, `GAP_DETECTOR`, `GAP_BASELINE`, `TEST_BLOCKS` | (0.3 ... 300), 0.1, 0.5, 0.2, 10 | the test itself |
| | | `RATE` is a share of control runs (one run is one control arrangement of one block, searched as a real one would be): the threshold lets `floor(RATE x calibration runs)` of them over, so with several arrangements a block it is looser than a rate a block. Runs of one block are not independent, which is why the held-out verdict on them is screening |
| `SANDBOX` | `"unshare"` | `"unshare"` (Linux; a Windows project runs the engine inside WSL); `"none"` only with `RESEARCH_UNSANDBOXED=1`, never live |
| `PYTHON`, `PROJECT` | the engine's Python, none | the worker's interpreter; a folder put on its path for the adapter |
| `IMPORTS` | math, numpy and the like | what hypothesis code may import (the project's own modules may be added) |
| `CALL_S`, `MEM_GB`, `OP_S` | 120, 6, 3600 | the limits on each call of a hypothesis's code, and on one trial |
| `WORKERS` | 2 | how many workers run at once (each may use up to `MEM_GB`); it changes how long a test takes, never its result |
| `SEEDS` | none | a folder of hand-made hypotheses, each a folder like the ones models write |
| `questions()`, `ready()`, `block_key(block)` | none | its own unexplained observations; a check before a live run; a block's name for seeds |
| `feasible(engine, h)` | none | the project's check that a model's proposal can be judged at all, asked after the guard and before any test (`h`: `record`, `idea`, `sources`): None, or why not (too few trades a block to tell, say). It may run the code on synthetic blocks through `engine.call_blocks`, read the proposal's own figures, or count (never score) on a real stretch the project sets aside for it, in no block, seal or final test, and kept out of them for good; never the test blocks. A refusal on counts alone, which say nothing of an edge, is why it is not a try. A refused proposal is asked once more, told why; a second refusal is recorded as failed at the stage "feasible", reaches no data, is not counted among `tried`, and may be retaken. Asked once per version of the code |
| `replications()`, `KINDS` | none, the engine's cycle | published findings to write as hypotheses (`[{"rid", "text", "source"}]`), asked in "replicate" cells, where each request gets its own finding (a request with none left is an ordinary new one) and is told not to improve, vary or combine it; `KINDS`, the project's own cycle of kinds of request (the engine's, plus "replicate"), e.g. `("replicate",)` for a replication campaign, which stops when no finding is left (a cycle with other kinds gives a new request instead). Each replication counts as a try like any other. A replication cell gives its requests different tasks, so it does not serve the comparison of memory |
| `PROPOSERS` | Opus and Sonnet | the models asked, balanced against the memory treatment |
| `MEMORY` | `"balanced"` | `"balanced"`: half of each cell is asked without the register, so its worth is measured; `"register"`: every request sees it, for a project with too few tries to spend half on proposers who cannot see what already failed (it then adds nothing to the measure of memory) |

**Its adapter**, run inside the sandbox: `load`, `arrays`, `controls`, `view`, `planted`, `truth`, `hit` and
`baseline`, and optionally `verify` (that what a planting changed is what it said it planted) and `IMPORTS`
(worker.py's docstring says what each takes and returns). What `view` returns must pickle (it is sent to the
judge) and must not say what the code should not know (whether it is a control, for one). The baseline is the project's own method, trusted, run
in the worker; it returns scored candidates, so it is compared with the detector at the same false rate by the
same rule. The adapter and its `IMPORTS` must start no thread: the sandbox's user namespace can be entered only by
a process with one thread, and pandas starts one (Tradingbots, 11 Dec 2026), so keep the worker side to numpy and
the standard library; the worker names the cause if one does. A hypothesis's own code runs with no thread or
process allowed (`RLIMIT_NPROC` 0, which counts threads), so a library call that starts a thread fails with
"Resource temporarily unavailable": `scipy.fft` does (SungrazerYoke, 12 Dec 2026), while `numpy.fft`,
`scipy.ndimage` filters and matrix products do not. Tell the proposers to use `numpy.fft`.

How the projects it was designed against fit it (telescopeyoke is left out for now; Tradingbots, which came
later, tests strategies as a kind of its own, `strategy`, and is in its `docs/30-research-engine-plan.md`):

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

## The final test (`final.py`)

Discovery is a screen: a pass there is not evidence. A candidate's one confirmation is `final.py`'s test, on sealed
data that played no part in choosing it, under a budget declared before the first candidate reaches it (most
families ever, each tested once at alpha divided by that number). Freezing a family records its files' SHA-256 and
spends one of the budget; a changed candidate, a second test, a sixth family of five, or a changed budget are
refused. The project computes one number a unit (a month's excess, say) from its own sealed data and hands them in;
`final.py` reads no data. Prospective units are recorded beside a family and never tested. A run calls `begin()` before reading any
sealed data, which spends the test at once (a run that dies cannot start again), and passes the project's own
requirements as `conditions`, which must all hold for a pass. `python final.py status
LEDGER` shows the ledger. Its tests (`tests/test_final.py`) check the t distribution against scipy.

Two more guards, both from Tradingbots (December 2026):
- **Power before freezing.** `final.power(effect_over_sd, units, families, alpha)` gives the chance the test passes
  for a true effect of that size, and `units_needed(...)` how many units that would take. Pass
  `freeze(..., planned=(units, effect_over_sd))` and the ledger shows the power beside the family. Tradingbots
  worked this out by hand for three candidates: 15%, 18% and 24 to 34%. A family frozen at that power would spend
  one of the budget's tests on an answer known in advance. Work it out from the effect's spread on open data,
  before deciding to freeze.
- **Exposed units.** Sealed data can be read by accident: Tradingbots lost two final months to a 60-day warm-up
  that reached into them. Record every such read with `exposed(labels, what, by)`. The family's test then leaves
  those units out and says which. Only exposures recorded before `begin()` count, so a unit can't be dropped after
  its value is seen. `final.overlaps(window, spans)` says which sealed spans a read's whole window touches, warm-up
  included. Check it in any script that reads near a seal.

**Questions a session asks itself.** The engine counts the model hypotheses it tries. It doesn't count questions a
session answers with its own scripts (a rerun, an effect measured on held data). Tradingbots' docs/38 shows the
way to do it:
- Write each question in a commit before its script runs: its data, its statistic, and how each possible answer
  will be read.
- Read each result against 0.05 divided by the number of questions asked so far on that data.
- Label anything looked at after the result as post hoc.

After a few dozen questions on the same span, another question is more likely to find chance than an effect.
That's the point to stop, or to move to data nobody has looked at. Where a source revises its data after
publishing, record each day's figures as first published from the day a question depends on them, so a later test
doesn't use numbers that were tidied up after the fact.

## Design decisions

- **Strict about evidence, open about questions.** What a project lets its models investigate is wide: an idea is
  not ruled out because an earlier version of it failed or was removed. What it accepts as evidence is narrow:
  controls, held-out data, a bar that rises with the number tried, and a person's decision before anything is used.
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
- **Thresholds are never tested on the runs that set them.** By default the adapter's control arrangements are
  split: the even ones set the detector's threshold and the baseline's cut, the odd ones measure the false rate.
  Those are arrangements of the same blocks, so not independent: that is screening, and the ledger says so
  (`unit`). With `CONTROL_SPLIT = "block"` the threshold is set on half the blocks and tested on one run of each
  of the others, which needs more blocks (about 30 held-out blocks to show 0.1 with none over, so about 60 a class in all). A project's `accept` can stop a
  class on its own measure (false candidates a run or a day), as the gate does. The ledger
  gives runs with anything over the threshold and false candidates in all (what a search would have to look at),
  each with its 95% bounds, and a verdict on the runs: "shown" (the upper bound is within RATE), "failed" (the
  lower bound is over it) or "insufficient". Showing 0.1 a run takes about 30 held-out runs with nothing over;
  ten blocks of two held-out controls cannot, and the ledger says so. No outcome says "validated".
- **How many were tried is counted, not the project's to remember.** The more hypotheses are tried, the likelier
  one passes by chance. Each acceptance is given `tried`: `{"kind": n, "class": {cls: n}}`, this hypothesis
  included, counted from the register: screened-out ones in (a screen is a draw from the same pool), and one that
  failed after it ran on any block (what it showed first may have shaped what came next); only one refused before
  it ran (an unreadable answer, the guard) left out; a hypothesis tested again or given an independent version counted once, and a class counting those
  that looked at its data or failed in it. The ledger keeps it beside the verdict, and a project's own kind gets it in its
  `evaluate`'s context. The bar that rises with it is the project's, in `accept`; per kind is the count for a
  final test on held-out data, which every hypothesis tried was a candidate for.
- **A result is what ran it.** Each block's runs are kept with a key of everything that could change them (the
  hypothesis's code, the block's file contents by SHA-256, the adapter, worker, the engine's trial and seed code
  and `DEPENDS`, the limits and imports, the interpreter and numpy, the sandbox) and the provenance of each run that
  added to it (when, the commit of the engine's checkout, kept in the field `common` since the engine grew up there, the code hashes). Each trial keeps every planted item as the adapter's
  `truth()` gave it, so where an idea planted can be checked without running it again. Its trials are kept one a strength, so a strength
  added, or one a screen already ran, runs only what is missing. A change reruns only what it touches; an
  interrupted stage resumes at the blocks not yet kept. The baseline's plain runs on a block (the true
  arrangement and every control) do not depend on the hypothesis: they are kept once a block in `OUT/baseline`,
  with a key of the block's contents and the project's code, limits, imports, interpreter and sandbox, and
  reused by every hypothesis; what is kept is the candidates and scores, never a cut, so each test sets its own. Ledger rows give "ran" (from the stored blocks) and
  "analysed" (now) apart, so reused results are never stamped with code that did not make them. The domain file
  as a whole is not in the key (rewording its brief would rerun hours of trials); the settings that change runs
  are, one by one. Code of the project's that its adapter uses and `DEPENDS` does not name is not seen: naming it
  is the project's part. A seed's result (`seed`) is kept only while what it rests on is unchanged: the seed's
  files, the domain file, the engine's code, the adapter and `DEPENDS`, the interpreter, how it was asked and every
  block's data (its `tested_by`); a seed that failed is tried again. Rerunning one reuses its stored blocks that
  still match.
- **The memory's worth can be measured.** Requests come in cells of 2 x len(PROPOSERS): every proposer is asked once
  with the register and once without, for the same task. A cell is fixed at its first request and kept
  (`OUT/cells/`): its kind, viewpoint, assumption, parents, and the memory text and parents' text as they were
  then, so results arriving during the cell change nothing in it. Its conditions come in an order shuffled by
  the cell's number, recorded. Each request records its memory as "full", "parents" (no register, but parent
  hypotheses shown) or "none", with its position and the SHA-256 of its text, and the text is kept beside its
  answer (`request.md`); "full" against "none" on "new" requests is the clean comparison.
- **What is measured and what is said are kept apart.** The register is the engine's measurements. A proposer's
  lessons are kept only if the outcome and gap it states match the measurements, and are shown as its
  interpretation (provisional, untested), never as findings; critics' notes are shown as arguments.
- **What crosses between projects is words, and only by choice.** A project with `PUBLISH` set puts each
  hypothesis's idea, outcome (negative ones too; code failures not), measures and interpretation (marked as such)
  in one shared file, with its source (register id, commit, code hashes), its block names and any paths scrubbed
  from the text. Blocks, leads and data never go there. A project with `RECEIVE` set is shown other projects'
  latest, labelled as measured on their own data: an idea may carry over, a result does not.
- **Locks are leases.** A lock is a folder made with mkdir, holding its owner's token; the holder renews it every
  20 s for as long as it holds it (a run of hours, a model call), and one not renewed for 2 minutes is taken as
  left by a dead process and broken. Only its owner removes it.
- **One budget for every project, kept under a lock.** The calls log and its lock live in the job system's register
  folder for the computer (`.local/state/common-jobs/research` in the Windows user's home, which WSL reaches
  through `/mnt/c`), so engines on Windows and in WSL count against the same limits. An API call's most possible
  cost is reserved under the lock before it is sent and settled with its real cost after; a reservation never
  settled stays counted. `claude -p` calls go one at a time on the computer, every project's (a queue), each
  checked against the weekly stop inside it, after the call before brought its reading of the account's usage.
- **Experimental code reaches nothing.** The worker is started in `/` with only `worker_env()`'s variables (the
  path and the locale, and a HOME of its own in `OUT/home`, which libraries such as astropy read as they are
  imported), so no key or token of the launching process ever enters its
  memory; a directory kept open would reach under the hiding, and deleting variables inside would not take them
  out of memory. It dies with the engine however the engine ends (`setpriv --pdeathsig` on `unshare`, and
  `unshare --kill-child`), since the sandbox's first process ignores SIGTERM as any namespace's init does. In the sandbox it has no network, no home folders, drives, `/tmp`,
  `/var/tmp` or `/dev/shm`, no environment, and cannot import a module not loaded before the files were hidden.
  The hiding is locked (a nested user and mount namespace, an unprivileged id, no capabilities, no new
  privileges), so code reaching libc past the guard cannot undo it. Each call runs in its own child that cannot
  write a file, fork, or reach stdout (so it cannot forge an answer), and has no descriptor but its own pipes.
  Code whose answer is scored (detector, measure, a project's roles) runs in children of a judge, a process
  forked before the block was named to the worker (it never holds even its name) and hidden the same way: each child is given its source and one view and
  nothing else, not the plain data (which would show it where a planting changed them), not the request (which
  would say whether it is a control), no seed, no truth. No process of the worker can be read through `/proc`
  (its memory, or its starting environment, where a key could be). numpy runs single-threaded in the worker, since the kernel
  gives a threaded process no new namespace.

## What has been checked, and what has not

Checked (5 Dec 2026) by the tests, 78 of them, about 2 minutes:
- the statistics, the Poisson bounds exact for large counts too, the three verdicts and the false-candidate count;
  the guard on every path;
- held-out blocks refused, by the domain's list and by the worker itself (a project's own kind passing its own
  blocks cannot reach one); the gates (`must_show` stops a gap whose false rate is not shown; the noisy class
  required); replication in both classes; a planting that lies refused by the adapter's `verify`;
- a screen stopping a weak idea, kept as not fully tested; one that passes going on, its full test running only
  the strengths and blocks the screen did not, with the same results as without a screen; one in `audit_every`
  of the screened-out tested in full; `SCREEN` checked; the baseline run once a block and reused by the next
  hypothesis, run again when the data or the adapter change, two at once leaving one whole copy;
- a seed tested again when its code, the settings or how it was asked change, or when it failed, its stored blocks
  reused; stored blocks reused with their own provenance; a lost block, a changed data file and a changed `DEPENDS` file
  each rerun exactly what they touch;
- the balanced request design, and "parents" told from "none"; lessons shown as interpretation; publishing off
  by default, scrubbed, with negative outcomes and provenance, receiving optional;
- three reservations at once at $98 of $100: one goes, two are refused; settling replaces the reservation; two
  `claude -p` calls at once go one after the other, and the second is refused when the first crossed the stop;
- a lock held for five leases is never broken, an abandoned one is; while one engine works on a project another
  cannot test, seed, collect or run it;
- a cell's task and memory unchanged by results arriving during it, its order shuffled, each request's text kept;
  requests numbered from 1, and the first 2 x PROPOSERS a run writes are exactly the first cell;
- the project's acceptance stopping a gap, and told how many of the kind were tried; a project offering only its own kinds; the false rate measured on separate blocks; replication settings
  checked, and "unreplicated" said in the outcome and on every lead;
- data contents changed with their times kept are seen, and a touch alone reruns nothing;
- a project's own kind of record, end to end, and asking a stream in order (one worker a block, the role once a
  place on the adapter's view of that place and nothing later, no controls when not wanted, each answer's cost); data with no-data values (NaN) planted in, a planting refused if
  it makes a value no-data or fills one; the worker's HOME its own; each trial keeping what was
  planted; a worker busy in a call killed with its engine when cj stops the engine;
- the sandbox against code written to get out, the guard bypassed: it sees no home folders or drives; cannot
  unmount the hiding, write to `/var/tmp`, `/dev/shm`, `/tmp`, `/`, `/etc` or `/usr`, fork, or reach the
  network; a detector searching its memory finds no planted truth, no other copy of the data and nothing saying
  whether it runs on a control; no other process's memory or environment can be read; a secret in the launching
  environment is in neither its environment nor its memory, its working directory is `/`, and the judge's
  memory holds no block name; a print cannot forge an answer. Before this work the launching environment, the
  project folder (through the inherited working directory), the truth, the plain data, the request, other processes' environments, the forking
  and the writes to `/var/tmp` and `/dev/shm` were all reachable;
- the example end to end, unsandboxed and sandboxed: its mover shows a gap confirmed by its independent version,
  its two controls show none; the manual workflow (a request written, an answer collected and tested); the live
  workflow with a stand-in model (hypothesis, independent version, lessons, critic), and a seed's owed
  independent version asked first; an answer whose fences name no role read in order; a saved answer
  taken in again, owed its lessons, which the next live run asks; every call in safe mode.

Not yet:
- **Three projects run on it** (11 Dec 2026): SungrazerYoke (live cells since 5 Dec), SignalSearchYoke (its
  first cell on 11 Dec, its old copy kept until Ryan agrees to retire it, `MIGRATING.md` step 7) and Tradingbots
  (built 11 Dec; its first live run follows once its `ready()` passes, on common's go). Where each stands is in `COORDINATION.md`.
- **Few results yet.** SungrazerYoke's first cell (7 hypotheses) passed none; nothing has yet passed a final test.
- **The weekly stop is a reading of the past**: the one call that crosses it goes through, and Ryan's own use
  between calls is not seen until the next reading. The queue covers engines using `models.py`, not other tools.
- **The sandbox is a set of tested walls, not a proof.** It hides a list of folders rather than building a
  filesystem from an allowlist; the rest of the system (`/usr`, `/etc`) is readable. Python modules loaded before
  the hiding (ctypes among them) can be imported by code that bypasses the guard; the tests show what that code
  can and cannot do with them.
- Nothing has shown the register or the shared findings make proposals better; the balanced design exists so that
  can be measured once there are enough results.

Limits: the sandbox needs Linux user namespaces (WSL has them; macOS has none), so the engine itself runs in
Linux or WSL (a `wsl:` mode that started it from Windows was removed on 4 Dec 2026: it had never worked); planting happens in the true
arrangement only; cross-tests use the main class only; held-out data are protected only as well as a domain's
`held_out` names them; scrubbing removes block names and paths from published text, not every number a proposer
might quote.
