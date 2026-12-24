# Command-line reference

The engine has two programs with a command line:

- `research/engine.py`: everything that tests hypotheses and asks models for them (`seed`, `test`, `run`, `collect`, `retake`, `register`);
- `research/final.py`: the final test's ledger (`status`). Its other operations are a Python API, called from a project's own script.

A third, `research/models.py`, shows and raises the weekly usage stop; it is covered at the end.

Every command here is run from the `research/` folder of the engine's checkout, with a Python that has numpy (and `anthropic`, only for `--generator api`). The worker runs on the interpreter the domain names in `PYTHON` (by default the one running the engine). Anything that runs for more than a minute is best started under a job runner, so it outlives the terminal or agent session that started it.

## engine.py

```
usage: engine.py [-h] --domain DOMAIN
                 {seed,test,run,collect,retake,register} ...
```

| Option | Required | What it is |
|---|---|---|
| `--domain DOMAIN` | yes | The project's domain module: a path to a `.py` file, loaded by path (it need not be importable). It goes before the subcommand. |

`--domain` is checked before anything else runs: `Domain.__init__` loads the module (running its top level, so a domain that makes its data on first use, as the example does, makes it here) and refuses it if a required name is missing or a setting is out of range (see [domain.md](domain.md)). `Engine.__init__` then runs `git` once to record the engine checkout's commit for provenance.

### What every command shares

**The lock.** Every command that writes a project's research state (`seed`, `test`, `run`, `collect`, `retake`) holds the project's lock for its whole length: a folder `OUT/run.lock.d` made with `mkdir`, holding an `owner` file with the holder's host name, process id and a random token (`models.locked`, entered through `Engine.busy`). The holder renews it every 20 seconds (`RENEW_S`); a lock not renewed for 120 seconds (`LEASE_S`) is taken as left by a dead process and broken by the next process that wants it. A second command on the same project waits one second for it, then stops:

```
stopped: the lock .../research-example/run.lock.d is held by HOST 12345 0a1b2c3d4e5f
```

`register` reads only and takes no lock. Appends to the shared files (`register.jsonl`, `ledger.jsonl`, `questions.jsonl`, `findings.jsonl`, the call log) each take a short lock of their own, `FILE.lock.d` beside the file (`models.append`).

**Exit codes.**

| Code | When |
|---|---|
| 0 | The command finished. A hypothesis that failed its test still exits 0: the failure is a result, recorded in the register. |
| 2 | `stopped: REASON` was printed: a `Failed` or `models.Refused` reached `main` (a domain that does not load, the lock held, no `SEEDS` folder, a `retake` of something that cannot be retaken, the weekly stop or monthly cap reached, a live run on an unsandboxed domain, no finding left in a replication-only cycle). Also argparse's own errors (a missing `--domain` or subcommand). |
| 1 | Any other exception, with a Python traceback: for example `claude -p` running past its 30-minute timeout (`subprocess.TimeoutExpired`), or an error raised by the `anthropic` client. (Ctrl-C ends a command the same way, with a traceback.) The project's lock is released on the way out; work already recorded stays recorded. |

**Output.** Progress goes to standard output: a line a block (`  ID BLOCK: N s`), a line a stage when control runs repeat each other, a line a search, and a closing line a hypothesis (`ID: OUTCOME (gap at [...]), N s`). Nothing is written to standard error by the engine itself; the worker's standard error goes to `OUT/worker.err`.

### seed

```
usage: engine.py seed [-h] [--blocks BLOCKS] [--no-search]
```

Tests the project's hand-made hypotheses: each subfolder of the domain's `SEEDS` folder.

| Option | Default | What it does |
|---|---|---|
| `--blocks N` | the domain's `TEST_BLOCKS` | Test on the first N blocks of each class instead. |
| `--no-search` | search on | Stop after the independent stage: a hypothesis that would have searched ends "gap, not searched". |

Step by step (`Engine.seed`, `Engine._seed`):

1. Takes the project's lock.
2. Adds the domain's `questions()` and `replications()` to `OUT/questions.jsonl`, each only once (`queue_domain_questions`).
3. Stops with "the domain names no SEEDS folder" (exit 2) if `SEEDS` is not set.
4. Works out the seed basis (`_seed_basis`): the engine's own code (`engine.py`, `stats.py`, `guard.py`), the domain's code hashes (adapter, worker, domain file, `DEPENDS`), the worker's Python and numpy versions, `SANDBOX`, the `--blocks` and search settings, and every block's key and content fingerprint in every class.
5. For each seed folder, in name order: its id is `seed_NAME`; its key (`tested_by`) is the SHA-256 of the basis and the seed folder's file contents. If the register's last row for that id has the same `tested_by` and did not fail, the seed is skipped, silently. Otherwise the folder is copied over `OUT/hypotheses/seed_NAME/` (its stored block results are kept, and reused where their own keys still match) and tested as `test` does, with `tested_by` recorded on the row.
6. For a seed whose independent stage is pending (it showed a gap and has no `signal_independent.py`), writes the request for its independent version to the inbox: `OUT/inbox/seed_NAME.independent.md` and `.meta.json` (`{"request": "independent", "of": "seed_NAME"}`). Nothing is sent.

Writes: `OUT/hypotheses/seed_*/` (copied files, `stages/`, `result.json`), rows in `register.jsonl` and `ledger.jsonl`, `OUT/baseline/`, possibly `OUT/questions.jsonl`, `OUT/cross.json` and inbox requests; `findings.jsonl` in the shared state folder if the domain sets `PUBLISH`.

A seed run whose seeds are all up to date prints nothing and exits 0. A seed that failed is tested again on every `seed`.

```bash
python engine.py --domain example/domain.py seed
python engine.py --domain ../../myproject/research/domain.py seed --blocks 4 --no-search
```

### test

```
usage: engine.py test [-h] [--blocks BLOCKS] [--no-search] folder
```

Tests one hypothesis folder through its stages and adds its row to the register.

| Argument or option | Default | What it does |
|---|---|---|
| `folder` | (required) | A folder holding `idea.json` and the code its kind of record needs (`signal.py` and `detector.py` for a recovery, `measure.py` for an observation, the project's own roles for its own kinds), and optionally `signal_independent.py`. Its name is the hypothesis's id. |
| `--blocks N` | `TEST_BLOCKS` | The first N blocks of each class. The search, when it runs, still covers every block of the classes it searches. |
| `--no-search` | search on | Skip the search stage. |

Step by step (`Engine.test`, `Engine._test`):

1. Takes the project's lock.
2. Reads `idea.json`; the kind of record is its `"record"` (default `"recovery"`). An unknown kind, or one the domain's `OFFERED` leaves out, fails at stage `start`.
3. Reads each role's file and guards it (`guard.guard`), and `signal_independent.py` too if it exists. Anything refused fails the hypothesis at stage `guard` with "refused: ...". No feasibility check is made here: the domain's `feasible()` is asked only when an answer is taken in (`take`).
4. Lists the blocks of each class (`blocks_of`, first N), refusing a block the domain marks `held_out`.
5. By kind:
   - **reasoning**: outcome "unjudged" (a critic later makes it "argued" or "argued against");
   - **observation**: the measure on every block of each class, true arrangement and every control (`observation_stage`); outcome "real differs from controls" (in every required class), "differs in X only" (in some), "no difference from controls" or "nothing to measure" (`observation_outcome`);
   - **a project's own kind** (`EXPERIMENTS`): the domain's `evaluate(engine, context)`, its stages and outcome recorded, a ledger row with the stage named after the kind;
   - **recovery**: the screen if the domain sets `SCREEN`, each class (stopping at the first required class with no gap or a gate that refuses), the reference stage if the domain sets `REFERENCE`, the independent stage in each `REPLICATE` class, the cross-tests against up to three earlier recoveries, and the search (`_recovery`).
6. Records the row in `register.jsonl` (even when it failed: then with `failed_stage` and `error`), writes it to `FOLDER/result.json`, and publishes it to `findings.jsonl` if the domain sets `PUBLISH` and the outcome is not "failed".

Writes: `FOLDER/stages/STAGE/*.json` (one file a block, resumable), `FOLDER/result.json`, rows in `register.jsonl` and `ledger.jsonl`, `OUT/baseline/*.json`, possibly `OUT/cross.json` and `OUT/questions.jsonl`.

The folder can be anywhere; it does not have to be under `OUT/hypotheses/`. Testing a folder again appends a new row with the same id; the register's view keeps the last one, so the hypothesis counts once among those tried. This is how a model's hypothesis that failed on the project's own code (not its own) is tested again once that code is fixed: `test OUT/hypotheses/x0012_new`.

```bash
python engine.py --domain example/domain.py test ../.cache/research-example/hypotheses/seed_drift
python engine.py --domain example/domain.py test /path/to/my_idea --blocks 3 --no-search
```

### run

```
usage: engine.py run [-h] [--hypotheses HYPOTHESES] [--live]
                     [--generator {manual,claude,api}] [--model MODEL]
                     [--critic-model CRITIC_MODEL]
```

Writes or sends requests for new hypotheses. Without `--live` it is a dry run that sends nothing.

| Option | Default | What it does |
|---|---|---|
| `--hypotheses N` | 1 | How many new requests. In a live run, the follow-ups owed by earlier hypotheses are asked first and are not counted in N, so `--hypotheses 0 --live` asks only what is owed. |
| `--live` | off | Actually ask (or, with `--generator manual`, write every request). |
| `--generator` | `claude` | `claude`: `claude -p` under the subscription's weekly stop and the computer's call queue. `api`: the Anthropic API under the monthly cap. `manual`: nothing is called; requests are written to the inbox for a person to answer. Ignored without `--live`. |
| `--model M` | each request's proposer from `PROPOSERS` | Use M for every proposal (and for owed lessons and independent versions) instead of the cell's proposer. The proposer recorded is then M. |
| `--critic-model M` | the other model than the proposer (`models.other_model`) | The critic's model for new requests. Owed critics asked at the start of a run always use the other model. |

Step by step, dry run (`run` without `--live`):

1. Takes the project's lock; adds the domain's questions.
2. Numbers the next request: one more than the highest `xNNNN_*` folder in `OUT/hypotheses/` (requests waiting in the inbox are not counted).
3. Plans it (`plan_request`): the cell is `(n - 1) // (2 x len(PROPOSERS))`. If `OUT/cells/CCCCC.json` does not exist yet, the cell is frozen now, from the register as it stands, and written there. A dry run therefore fixes the task and memory of a cell that a later live run will use.
4. Writes `OUT/inbox/xNNNN_KIND.md` (the whole request text) and `xNNNN_KIND.meta.json` (what will be recorded with the answer, with `"request": "hypothesis"` and `"proposer": "by hand"`), prints its path and approximate size in tokens, and stops after this one request whatever N is.

Step by step, live run (`run --live`, `Engine._run`):

1. Refuses a domain with `SANDBOX = "none"` (exit 2).
2. Takes the project's lock.
3. For `claude` and `api`: calls the domain's `ready()` (a project's own check; it raises to stop the run), and makes the provider's `ask` function.
4. Adds the domain's questions.
5. For `claude` and `api`: asks what earlier hypotheses are owed (`_ask_owed`): first every pending independent version, then, row by row, lessons and critics never asked. See [live-runs.md](../guides/live-runs.md).
6. For each of N requests: plans it as above, asks the proposer (once more if the answer cannot be read, is refused by the guard, or is refused by the project's `feasible()`), takes the answer in and tests it, asks for an independent version if it showed a gap, asks the proposer for its lessons, and on every fourth request number (and for any reasoning) asks a critic. A call that fails with an error (`RuntimeError`) is reported and the run goes on to the next request; a refusal by the weekly stop or monthly cap stops the run (exit 2).
7. With `--generator manual`: writes all N requests to the inbox as a dry run writes one, calls nothing, asks nothing owed, and does not call `ready()`.

Writes: `OUT/cells/`, `OUT/inbox/` (dry and manual), `OUT/hypotheses/xNNNN_KIND/` (request, answers, code, results), `OUT/notes/critic_NNNN.md`, register update rows (lessons, critic, independent), `OUT/questions.jsonl`, and in the shared state folder `calls.jsonl` (one row a call; two for an API call), `blank/`, and `findings.jsonl` if publishing.

```bash
python engine.py --domain DOMAIN.py run                                   # dry: one request to the inbox
python engine.py --domain DOMAIN.py run --live --generator manual --hypotheses 4
python engine.py --domain DOMAIN.py run --live --hypotheses 4             # one cell with two proposers
python engine.py --domain DOMAIN.py run --live --hypotheses 0             # only what is owed
python engine.py --domain DOMAIN.py run --live --generator api --model claude-sonnet-5-5
```

Do not mix a dry or manual run with a live one before the inbox's requests are answered and collected: both number requests from the folders in `OUT/hypotheses/`, so a live run reuses the number of a request still waiting in the inbox, and collecting that request's answer later would write into the live hypothesis's folder.

### collect

```
usage: engine.py collect [-h]
```

Takes in answers saved by hand in the inbox. No options.

Step by step (`Engine.collect`, `_collect`):

1. Takes the project's lock.
2. For each `OUT/inbox/NAME.answer.md`, in name order, that has no `NAME.taken` beside it: reads `NAME.meta.json` (or, if there is none, treats it as a hypothesis) and acts on its `"request"`:
   - `"hypothesis"`: the answer is taken in as hypothesis `NAME` (`take`): `request.md` (copied from `NAME.md` if present) and `answer.md` written to `OUT/hypotheses/NAME/`, the idea and code extracted, guarded, checked by the domain's `feasible()`, and tested. An answer that cannot be read, is refused, or is not feasible is recorded as failed at stage `answer`, `guard` or `feasible`. There is no second ask by hand: write a new answer and use `retake`.
   - `"independent"` with `"of": ID`: the answer's last ```` ```python ```` block becomes `signal_independent.py` of hypothesis ID (`take_independent`), and ID is tested again; a refused version is noted (`independent_refused`) and not tested. `"model"` in the meta is recorded as `independent_model` (default "by hand").
   - `"lessons"` with `"of": ID`: checked against ID's current row (`check_lessons`) and noted.
   - `"critic"` with `"of": ID`: parsed (`parse_critic`) and noted, with `"model"` as `critic_model` (default "by hand"). The critic's text is not kept under `OUT/notes/`, so it does not appear among the critics' notes later requests are shown.
   - anything else, or an `"of"` that names no hypothesis: "NAME: nothing to take it into", left untaken.
3. Writes `NAME.taken` (a timestamp) beside each answer taken.

Only `seed` writes independent requests to the inbox. For a hypothesis taken in by hand that shows a gap, either let the next live run ask for its independent version (it is owed), or write the request yourself (`Engine.independent_request(row)` gives its text) and save the answer as `ID.independent.answer.md` with `ID.independent.meta.json` = `{"request": "independent", "of": "ID"}`. The same pattern, with `"lessons"` or `"critic"`, takes in lessons and critics written by hand; the request texts are `Engine.lessons_request(row)` and `Engine.critic_request(row)`.

Lessons are checked against the hypothesis's row as it is when they are collected. Answers are taken in name order, so `ID.independent.answer.md` is collected before `ID.lessons.answer.md`: lessons stating the outcome from before the independent version was tested are then recorded with `numbers_match: false`.

```bash
python engine.py --domain DOMAIN.py collect
```

### retake

```
usage: engine.py retake [-h] name [name ...]
```

Takes a saved answer in again, without asking anyone: for an answer the engine failed to read or refused, after the engine (or the domain's `feasible()`) has been fixed.

| Argument | What it is |
|---|---|
| `name ...` | One or more hypothesis ids (`x0007_new`), taken in order. The first that cannot be retaken stops the rest (exit 2). |

Step by step (`Engine.retake`):

1. Takes the project's lock.
2. Finds the register's row for the name and `OUT/hypotheses/NAME/answer.md`; stops with "no saved answer of that name" if either is missing.
3. Stops with "only an answer that was not read or was refused is taken again" unless the row's outcome is "failed" at stage `answer`, `guard` or `feasible`.
4. Takes `answer.md` in as `collect` does, with the original request's metadata (from the row's `idea`) and `retaken` set to the time. A new row is appended; the register's view keeps the newest.

Lessons and critics the hypothesis never got are not asked here; they are owed, and the next live run asks them. A retake that fails again still exits 0 (the failure is recorded).

```bash
python engine.py --domain DOMAIN.py retake x0007_new x0009_mutate
```

### register

```
usage: engine.py register [-h]
```

Prints the register, one line a hypothesis, in the order hypotheses first appeared (`register_text(Engine.register())`). No lock; writes nothing. Each line reads:

```
- ID [RECORD, KIND, VIEWPOINT] NAME: breaks 'ASSUMPTION'. OUTCOME (at stage S: ERROR); MEASURE VALUE; ...; critic plausibility N/5, prior art: X. By strength: S: baseline B, detector D, ... Follow-up not yet asked: ...
```

A real line from the example:

```
- seed_nothing [recovery, seed, statistics] nothing planted (a control): breaks 'none: a control'. no gap; gap []; false_rate {'quiet': 'insufficient'}. By strength: 1.0: baseline 0.0, detector 0.0, 3.0: baseline 0.0, ...
```

This is the same text later proposers are shown as the register. An empty register prints "(nothing tested yet)".

```bash
python engine.py --domain DOMAIN.py register
```

## final.py

```
python final.py status LEDGER
```

| Argument | What it is |
|---|---|
| `LEDGER` | The path of a final-test ledger (a JSON file a project's own script made through `final.FinalTest`). |

Prints the declared budget and each frozen family's state, reading the file without its lock. Any other arguments print the module's documentation to standard error and exit 1. A real output, from a ledger made for this page:

```
budget: 3 families at 0.05 (0.01667 each), declared 2026-12-23T11:18:32Z; 1 frozen
- demo (frozen 2026-12-23T11:18:32Z): PASSED 2026-12-23T11:18:32Z: n 5, mean 0.38, t 3.559, p 0.0118 against 0.01667; planned 24 units at 0.6 SD: power 75% (27 units for 80%); left out as exposed: 2027-01
```

A family's state is one of: "untested"; "began B, no result: spent" (its `begin()` was called and no test recorded, which counts as failed); "PASSED" or "failed" with the test's figures and each of the project's conditions ("yes" or "NO"). It adds the planned power if the family was frozen with `planned`, the units left out as exposed, and the prospective units' count and mean.

The rest of `final.py` is called from Python: `FinalTest(ledger, families, alpha)`, then `.freeze(family, files, note, planned)`, `.begin(family, files)`, `.test(family, files, units, what, conditions)`, `.exposed(labels, what, by)`, `.monitor(family, label, value)`, `.state()`; and `power()`, `units_needed()`, `overlaps()`. Each operation that writes holds an exclusive `flock` on `LEDGER.lock` and replaces the ledger atomically. What they refuse is in the module's documentation and in [records.md](records.md#the-final-tests-ledger).

## models.py

```
python models.py                    # the newest weekly reading and the stop in force
python models.py raise-stop 0.9     # the stop for the rest of the current week
```

With no arguments it prints, for example, `week 42% used, resets 2026-12-27 16:00 UTC ; stop in force 75%`, or "no reading this week". It reads the shared call log and writes nothing.

`raise-stop S` sets the weekly stop to S for the rest of the current week (`raise_stop`): S must be from `WEEKLY_STOP` (0.75) up to but not including 1, and a reading of this week must exist (its reset time is when the raised stop ends). It writes `weekly-stop.json` in the shared state folder and prints until when. A stop below `WEEKLY_STOP` cannot be set this way. Raising the stop spends more of a shared subscription, so it is the operator's decision, not an agent's. Exit codes: 0 on success, 1 with a traceback for a value out of range (`ValueError`) or no reading yet (`Refused`).

See [configuration.md](configuration.md) for where the shared state folder is, and [live-runs.md](../guides/live-runs.md) for how the stop and the cap are kept.
