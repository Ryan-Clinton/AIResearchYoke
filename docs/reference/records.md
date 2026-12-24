# Records reference

Everything the engine writes, file by file and field by field. There are two places:

- **the domain's `OUT` folder**: one project's register, ledger, hypotheses, requests and stored runs. Nothing there is shared with another project.
- **the shared state folder**: the call log, the usage stop, the call queue and the published findings, shared by every project (and every engine checkout) on the computer. [configuration.md](configuration.md) says how it is found and how to move it.

The examples below are real rows, trimmed (`...` marks what was cut, and long paths are shortened to `.../research-example/...`). They come from the example project (`research/example/domain.py`) run with `seed`, a dry `run`, and answers collected by hand, as [cli.md](cli.md) describes. Where an example is from somewhere else, it says so.

## Conventions

- **JSON Lines.** Files ending `.jsonl` hold one JSON object a line, only ever appended. Each append holds a short lock, `FILE.lock.d` beside the file (`models.append`), so several processes can add to the same file.
- **Short hashes.** Every hash the engine records is the first 16 hexadecimal digits of a SHA-256 (`engine._sha`), unless it says otherwise. `final.py` records full SHA-256s.
- **Times** are UTC, `YYYY-MM-DDTHH:MM:SSZ`.
- **Atomic writes.** Single-object JSON files (stored stages, baselines, cells) are written to a `.part` file and renamed over the old one, so a reader never sees half a file.
- **Ids.** A model's hypothesis is `xNNNN_KIND` (the request number from 1, and the kind of request: `x0003_explain-observation`). A seed is `seed_NAME` (its folder's name in `SEEDS`). A folder given to `test` keeps its own name.

## Provenance

Every result says what ran it and what analysed it, with one structure (`Engine.provenance`):

```json
{"utc": "2026-12-23T10:24:31Z", "common": "617c5aa+changes",
 "code": {"adapter": "69a4a80e1b51d300", "worker": "59e8c17438091f83",
          "domain": "54099ef946a19849", "depends": "44136fa355b3678a"}}
```

| Field | What it is |
|---|---|
| `utc` | When. |
| `common` | The engine checkout's commit: `git rev-parse --short HEAD` run in the engine's `research/` folder, with `+changes` added when `git status --porcelain -- .` there shows anything (a modified file, or an untracked file that is not ignored). `null` when git cannot say. The field is named `common` for historical reasons: the engine was first developed inside a repository of that name. It is the engine's commit, never the project's. |
| `code.adapter` | Hash of the adapter file's bytes. |
| `code.worker` | Hash of `research/worker.py`. |
| `code.domain` | Hash of the domain file. |
| `code.depends` | Hash of the JSON of `{path: hash}` for every file the domain names in `DEPENDS`. |

The project's own code version is not recorded: a project that wants it names the files in `DEPENDS`, or keeps its own commit beside the engine's results.

Provenance appears as `analysed` (when the row was written, by what code) on register and ledger rows, and as `ran` (when each stored block's runs were made) on ledger rows and stored stages. The two differ whenever stored results are reused: a block run last week by an older worker keeps that worker's hash in `ran`.

## The OUT folder

```
OUT/
  register.jsonl       one row a test, and update rows
  ledger.jsonl         one row a stage
  questions.jsonl      questions later requests are asked to answer
  cross.json           detectors run on other hypotheses' plantings
  cells/00000.json     each cell of requests, frozen at its first request
  inbox/               requests for a person to answer, and their answers
  hypotheses/ID/       one folder a hypothesis
  notes/critic_NNNN.md critics' answers from live runs
  baseline/HASH.json   the project's own method's plain runs, one file a block
  home/                the worker's HOME
  worker.err           the workers' standard error, appended
  run.lock.d/          the project's lock, while a command holds it
```

The example's domain also makes its synthetic data under `OUT/blocks/`; that is the example's own doing, not the engine's.

### register.jsonl

The register: every hypothesis's result, one row each time it is tested, plus update rows that add notes to it. Read it through `Engine.register()`, never line by line: that keeps each hypothesis's **last** test row, merges its update rows into a `notes` dict, and computes two things that are not stored:

- a reasoning record's outcome, made "argued" (critic plausibility 3 or more) or "argued against" (below 3) once a critic has noted it;
- `follow_up_owed`: what the hypothesis is still owed of its workflow (`owed_follow_up`), unless its notes have `superseded_by`. See [live-runs.md](../guides/live-runs.md#what-is-asked-first).

#### A test row

Written by `Engine._test` at the end of every test, whatever the outcome. The same object is written to `hypotheses/ID/result.json`.

| Field | When present | What it is |
|---|---|---|
| `id` | always | The hypothesis's id (its folder's name). |
| `utc` | always | When the test began. |
| `project` | always | The domain's `NAME`. |
| `record` | always | The kind of record: `recovery`, `observation`, `reasoning`, or one of the project's `EXPERIMENTS`. |
| `idea` | always | The contents of `idea.json`: the proposer's words and the request's metadata (below). |
| `folder` | always | The hypothesis folder's absolute path. |
| `stages` | always | Each stage's result, keyed by stage name (below). `{}` when it failed before any stage. |
| `gap_against` | always | The domain's `BASELINE` words: what the gap is measured against. |
| `required`, `replicate` | always | The classes where a gap must show, and where the independent version must confirm it, as set when it was tested. |
| `false_rate_gate` | always | `FALSE_RATE_GATE` when it was tested. |
| `format` | always | The engine's stored-result format (`FORMAT`, now 3). |
| `analysed` | always | Provenance of the test. |
| `tested_by` | seeds | The seed's key: hash of the seed basis and the seed folder's contents. A seed is retested when this would change. |
| `shas` | past the guard | `{role: hash}` of each code file tested. |
| `tried` | project kinds | How many hypotheses of the kind have been tried, this one included: `{"kind": n, "class": {cls: n}}`. For a recovery it is inside each class stage instead. |
| `screen` | with `SCREEN` | The screen's stage (as a class stage, below), plus `screened_out` (bool) and `audited` (bool: screened out but tested in full anyway, one in `audit_every`). |
| `cross` | recoveries past their gates | `{other_id: {strength: {"baseline": share, "detector": share}}}`: this detector on the plantings of up to three earlier recoveries (also kept in `cross.json`). |
| `outcome` | always | The result in words (table below). |
| `failed_stage`, `error` | when `outcome` is "failed" | The stage it failed in, and the error's last 2000 characters. |
| `measures` | always | The headline measures, each apart (below). |
| `seconds` | always | Wall time of the test. |

A real row, trimmed (`seed_drift`, the example's moving signal):

```json
{"id": "seed_drift", "utc": "2026-12-23T10:24:31Z", "project": "example", "record": "recovery",
 "idea": {"record": "recovery", "name": "a faint thing moving along the row", "kind": "seed", "...": "..."},
 "folder": ".../research-example/hypotheses/seed_drift",
 "stages": {"quiet": {"...": "..."}, "noisy": {"...": "..."}, "independent_quiet": {"...": "..."},
            "independent": {"counted_gap": {"quiet": [5.0]}}, "search": {"...": "..."}},
 "gap_against": "this project's method (a sensor far above the rest in any one reading)",
 "required": ["quiet"], "replicate": ["quiet"], "false_rate_gate": "stop_failed", "format": 3,
 "analysed": {"utc": "2026-12-23T10:24:31Z", "common": "617c5aa+changes", "code": {"...": "..."}},
 "tested_by": "74c53479d8a360e9", "shas": {"signal": "10940ecb041ab5ac", "detector": "2c249a8cb50652bd"},
 "cross": {}, "outcome": "gap, leads (exploratory)",
 "measures": {"gap": [5.0], "noisy_gap": [5.0, 8.0, 16.0],
              "false_rate": {"quiet": "insufficient", "noisy": "insufficient"},
              "independent_gap": {"quiet": [5.0]}},
 "seconds": 29}
```

#### A row for an answer that was never tested

When an answer is taken in (`Engine.take`) and cannot be read, is refused by the guard, or is refused by the project's `feasible()`, a shorter row is written and nothing runs. These are the only failures left out of `tried`.

| Field | What it is |
|---|---|
| `id`, `utc`, `idea`, `folder` | As above; `idea` is the request's metadata (and, past reading, the proposer's words). |
| `record` | Only for `guard` and `feasible` (an unreadable answer states none). |
| `outcome` | "failed". |
| `failed_stage` | `answer` (no readable JSON block or code), `guard`, or `feasible`. |
| `error` | Why: "the answer needs a ```json block", "refused: detector: ...", "not feasible: ...". |

A real one (an answer with no JSON block), then the same answer retaken:

```json
{"id": "x0002_new", "utc": "2026-12-23T11:17:05Z",
 "idea": {"kind": "new", "viewpoint": "signal processing", "assumption_key": "a thing shows in one reading",
          "parents": [], "saw_register": true, "memory": "full", "proposer": "by hand", "cell": 0,
          "position": 1, "cell_shown": ["x0001_new"], "memory_sha": "91b34f3356ad3dcf",
          "request_sha": "341f65787c93734b"},
 "outcome": "failed", "failed_stage": "answer", "error": "the answer needs a ```json block",
 "folder": ".../hypotheses/x0002_new"}
{"id": "x0002_new", "utc": "2026-12-23T11:17:05Z", "idea": {"...": "...", "retaken": "2026-12-23T11:17:05Z"},
 "outcome": "failed", "failed_stage": "answer", "error": "the answer needs a ```json block", "folder": "..."}
```

#### The idea and the request's metadata

`idea` (and `idea.json`) is the proposer's JSON block with the request's metadata merged over it. The proposer writes `record`, `name`, `idea`, `assumption_broken`, `why_real`, `prior_art` and, for a recovery, `strength_unit`; a reasoning record also gets `argument` (the answer's text, up to 20 000 characters). A seed's `idea.json` is whatever the project wrote. The metadata (`Engine.request`):

| Field | What it is |
|---|---|
| `kind` | The kind of request: `new`, `mutate`, `combine`, `revisit`, `explain`, `explain-observation`, `replicate` (or `seed` in a seed's own file). |
| `viewpoint`, `assumption_key` | The viewpoint and the assumption to break that the request gave. |
| `parents` | Ids of the hypotheses shown in full as parents. |
| `saw_register` | Whether the request held the register (memory). |
| `memory` | `full` (the register shown), `parents` (no register, but parent hypotheses shown) or `none`. |
| `proposer` | The model asked, or "by hand" for a request written to the inbox. |
| `cell`, `position` | The cell's number (from 0) and the request's place in it (from 0). |
| `cell_shown` | Ids of hypotheses proposed earlier in the same cell, whose names and ideas (not results) the request showed. |
| `memory_sha` | Hash of the memory text shown, or `null` when none was. |
| `request_sha` | Hash of the whole request text (kept in `request.md`). |
| `question`, `trigger` | For `explain`, `explain-observation` and `replicate`: the question's `qid` and what raised it. |
| `first_refused` | When the first answer could not be taken and the proposer was asked once more: why. |
| `retaken` | When `retake` took the answer in again. |

#### Stage results

Inside `stages`, by name:

| Stage name | Kind | Holds |
|---|---|---|
| a class name (`quiet`) | recovery | The class stage (below). |
| `independent_CLASS` | recovery | The independent version's run in a `REPLICATE` class, at the class stage's own threshold and cut (`threshold_given: true`), plus `counted_gap` (the strengths with a gap in both) and `signal_sha`. |
| `independent` | recovery | `{"counted_gap": {cls: [...]}}`, or `{"status": "pending: no independent signal.py yet"}`, or `{"status": "not asked: the project replicates nowhere (REPLICATE empty)"}`. |
| `reference` | recovery, with `REFERENCE` | `{cls: class stage + "signal_sha"}`: the detector on the project's own reference planting. |
| `search` | recovery | `blocks` (how many searched), `thresholds` ({cls: threshold}), `not_searched` ({cls: block count}), `n_leads`, `by_block` ({block: {class, count, best}}), `replicated_in`, `unreplicated_searched`, `leads` (the strongest 200: each the detector's detection plus `block`, `class`, `replicated`, `exploratory`), `exploratory: true`. |
| a class name | observation | `blocks`, `real_minus_controls` (mean over blocks of the true value less the controls' mean), `interval95` (bootstrap, or `null` under two blocks), `differs`, `flat_blocks` (blocks where every control equals the true value), `nothing_to_measure` (more than half the blocks flat). |
| anything | project kinds | Whatever the project's `evaluate` returned under `"stages"`. |

A recovery's class stage (`recovery_stage`), real and trimmed:

```json
{"blocks": [".../blocks/quiet/00", ".../blocks/quiet/01", "..."],
 "threshold": 4.129297185621556, "threshold_given": false, "silent": false, "baseline_cut": 4.05076143558134,
 "by_strength": {"1.0": {"baseline": 0.0, "detector": 0.0, "items": 30},
                 "5.0": {"baseline": 0.0333, "detector": 0.9, "items": 30},
                 "16.0": {"baseline": 1.0, "detector": 1.0, "items": 30}, "...": "..."},
 "gap": [5.0],
 "false_rate": {"runs_over": {"count": 1, "runs": 12, "per_run": 0.0833, "lower95": 0.0043, "upper95": 0.3953},
                "verdict": "insufficient", "target": 0.1, "runs_needed_to_show": 30,
                "calibration_runs": 12, "calibration_over": 1,
                "false_candidates": {"count": 1, "runs": 12, "per_run": 0.0833, "lower95": 0.0043, "upper95": 0.3953},
                "unit": "arrangement: the odd control runs of the same blocks (screening: runs of one block are not independent)",
                "calibrated_at": 0.1},
 "baseline_false_rate": {"runs_over": {"count": 0, "runs": 12, "...": "..."}, "verdict": "insufficient", "...": "..."},
 "gate": {"rule": "stop_failed", "passes": true, "project": null},
 "true_arrangement_over": 0, "over_by_arrangement": [1, 0, 0, 1],
 "copied_control_runs": {"detector": 0, "baseline": 18},
 "cost": {"block_seconds": [2.3, 2.1, 2.3, 2.3, "..."], "baseline_reused": 0},
 "tried": {"kind": 1, "class": {"quiet": 1, "noisy": 1}}}
```

| Field | What it is |
|---|---|
| `blocks` | The blocks tested. |
| `threshold` | The detector's threshold, set on the calibration control runs at `CAL_RATE` (or `RATE`); `null` when the runs allow everything. |
| `threshold_given` | True when the threshold came from another stage (independent, reference). |
| `silent` | The detector reported nothing on any run, planted or control: usually code that did not run as meant. |
| `baseline_cut` | The project's method's threshold, set the same way. |
| `by_strength` | For each strength: the share of planted items the baseline found, the share the detector found, and how many items. An item either already had on the plain data is not counted for it. |
| `gap` | The strengths where the detector found at least `GAP_DETECTOR`, the baseline at most `GAP_BASELINE`, and the detector's share pooled over that strength and every higher one is at least `GAP_DETECTOR`. |
| `false_rate` | The detector's false rate on held-out control runs (`stats.false_rate`): `runs_over` (runs with anything over the threshold, with Poisson 95% bounds), `verdict` (`shown`, `failed`, `insufficient`) against `target` (`RATE`), `runs_needed_to_show`, the calibration runs and how many of them were over, `false_candidates` (candidates over the threshold in all), `unit` (which control split), `calibrated_at`. [statistics.md](statistics.md) explains each. |
| `baseline_false_rate` | The same for the project's method. |
| `gate` | `rule` (`FALSE_RATE_GATE`), `passes`, and `project` (the domain's `accept()` refusal, or `null`). |
| `true_arrangement_over` | Detections over the threshold on the plain data in the true arrangement. |
| `over_by_arrangement` | For each control arrangement, how many blocks had that arrangement's run over the threshold. One arrangement far above the others is unlike the real data. |
| `copied_control_runs` | Control runs that repeat an earlier run of the same block exactly, for the detector and the baseline. Counted and recorded only; the statistics still count every run. |
| `cost` | Each block's seconds, and how many blocks reused the stored baseline. |
| `project_measures` | The domain's `measures(stage, done)`, if it defines one. |
| `screen` | True on the screen's stage. |
| `tried` | Hypotheses of the kind tried, this one included, overall and by class (not on screens or stages with a given threshold). |

#### Outcomes

| Outcome | Meaning |
|---|---|
| "failed" | It did not finish; `failed_stage` and `error` say where and why. |
| "screened out (not fully tested): ..." | Under `SCREEN`, the detector found under `GAP_DETECTOR` at every screen strength (or reported nothing at all). |
| "no gap", "no gap in A, B" | No gap in the main class, or in the required classes named. |
| "gap, but the project does not accept it in C (WHY)" | The domain's `accept()` refused it. |
| "gap, but its false rate failed in C" / "... is not yet shown in C" | The false-rate gate (`stop_failed` / `must_show`) stopped it. |
| "gap, but no gap on the project's reference signal in C" | `REFERENCE_GATE = "must_gap"` stopped it. |
| "gap, awaiting an independent version" | Its independent stage is pending. |
| "gap not confirmed by the independent version in C" | The independent version showed no gap at the same strengths in C. |
| "gap, leads (exploratory)", "gap, nothing over the threshold" | Through every stage; the search found places over the threshold, or none. With `REPLICATE` empty, "gap, unreplicated, ..." |
| "gap, not searched" | Through every stage, tested with `--no-search`. |
| "real differs from controls", "differs in X only", "no difference from controls", "nothing to measure" | An observation. |
| "unjudged", "argued", "argued against" | A reasoning record, before and after its critic. |
| anything else | A project kind's own outcome. |

#### Measures

`measures` (`engine.measures`) holds each headline figure apart; nothing combines them: `gap` (main class), `CLASS_gap` (each other class tested), `false_rate` ({class: verdict}), `screened_out` (true, or "audited: tested in full anyway"), `independent_gap` ({class: counted strengths}), and for an observation `real_minus_controls` and `interval95`.

#### Update rows

Notes added to a hypothesis after its test are separate rows with `update_of` (`Engine.note`). They never change the test row; `Engine.register()` merges them into `notes`, a later value of a field replacing an earlier one.

| Field | Written by | What it is |
|---|---|---|
| `update_of` | every update | The hypothesis's id. |
| `utc` | every update | When. |
| `lessons` | lessons | The proposer's lessons (at most 2000 characters), its interpretation. `null` if its answer had no JSON. |
| `numbers_match` | lessons | Whether the outcome (and gap, where the record has one) the proposer stated match the measured ones. Only lessons with `true` are shown to later proposers or published. |
| `numbers_mismatch` | lessons | Why not, or `null`. A person who withdraws lessons writes a note with `numbers_mismatch` starting "withdrawn", and they are asked again. |
| `critic_model` | critic | Who criticised it (a model id, or "by hand"). |
| `plausibility` | critic | 1 to 5. Absent when the critic's JSON could not be read. |
| `prior_art` | critic | "published", "close" or "none found" (as the critic wrote it, at most 40 characters). |
| `references` | critic | Up to 10 references, each at most 300 characters. |
| `independent_model` | independent version | Who wrote the independent version. |
| `independent_refused_first` | independent version | Why the first independent version was refused before it ran (it was then asked once more). |
| `independent_refused` | independent version | Why the version taken was refused; it was not tested, and the hypothesis is still owed one. |
| `superseded_by` | a person, by hand | The id of a copy that replaces this hypothesis: it is then left out of the memory, parents and questions, and owes nothing. |

Real rows, from answers collected by hand:

```json
{"update_of": "x0001_new", "utc": "2026-12-23T11:16:45Z", "critic_model": "by hand", "plausibility": 4,
 "prior_art": "published", "references": ["any text on signal averaging"]}
{"update_of": "x0001_new", "utc": "2026-12-23T11:16:45Z", "independent_model": "by hand"}
{"update_of": "x0001_new", "utc": "2026-12-23T11:17:03Z",
 "lessons": "Summing each sensor over the readings finds a steady faint offset that no single reading shows.",
 "numbers_match": false,
 "numbers_mismatch": "outcome 'gap, awaiting an independent version' is not 'gap, leads (exploratory)'"}
```

(The lessons here stated the outcome from before the independent version was taken in, so they were recorded as not matching.)

A note can be added by hand from Python; it takes no lock beyond the append's own:

```python
import engine
engine.Engine("DOMAIN.py").note("x0007_new", superseded_by="x0012_new")
```

### ledger.jsonl

One row a stage run, written as the stage ends (`Engine._ledger`), so it is the detailed history: every stage of every test, including tests later superseded in the register's view.

| Field | What it is |
|---|---|
| `id` | The hypothesis's id. For an independent stage, `ID:independent`. For a reference stage, the literal `reference` (the plantings are seeded by that name so that every hypothesis meets the same ones); find the hypothesis by the row's place after its class stages, or by `shas`. |
| `stage` | The stage's name: a class, `screen:CLASS`, `independent_CLASS`, `reference_CLASS`, `cross`, `search`, an observation's class, or a project kind's name. |
| `utc`, `project` | When, and the domain's `NAME`. |
| `ran` | The distinct provenance of the stored runs the stage used (several when blocks were run at different times or by different code); `null` for a project kind. |
| `analysed` | Provenance of the analysis, now. |

A recovery stage's row adds `blocks`, `threshold`, `baseline_cut`, `strengths`, `gap`, `gap_against`, `false_rate`, `baseline_false_rate`, `gate`, `project_measures`, `copied_control_runs`, `tried` (not on screens or given thresholds) and `shas`. A `search` row adds `blocks` (a count), `thresholds`, `not_searched`, `leads` (a count) and `exploratory`. A `cross` row adds `blocks`, `threshold` and `signals` (the ids run against). An observation's row adds `blocks`, `real_minus_controls`, `interval95`, `flat_blocks` and `shas`. A project kind's row adds `outcome`, `stages`, `tried` and `shas`.

A real row, trimmed:

```json
{"id": "seed_drift", "stage": "quiet", "utc": "2026-12-23T10:24:38Z", "project": "example",
 "ran": [{"utc": "2026-12-23T10:24:33Z", "common": "617c5aa+changes", "code": {"...": "..."}},
         {"utc": "2026-12-23T10:24:35Z", "...": "..."}, {"utc": "2026-12-23T10:24:38Z", "...": "..."}],
 "analysed": {"utc": "2026-12-23T10:24:38Z", "common": "617c5aa+changes", "code": {"...": "..."}},
 "blocks": [".../blocks/quiet/00", ".../blocks/quiet/01", "..."],
 "threshold": 4.129297185621556, "baseline_cut": 4.05076143558134, "strengths": [1.0, 3.0, 5.0, 8.0, 16.0],
 "gap": [5.0], "gap_against": "this project's method (a sensor far above the rest in any one reading)",
 "false_rate": {"runs_over": {"count": 1, "runs": 12, "...": "..."}, "verdict": "insufficient", "...": "..."},
 "baseline_false_rate": {"...": "..."}, "gate": {"rule": "stop_failed", "passes": true, "project": null},
 "project_measures": null, "copied_control_runs": {"detector": 0, "baseline": 18},
 "tried": {"kind": 1, "class": {"quiet": 1, "noisy": 1}},
 "shas": {"signal": "10940ecb041ab5ac", "detector": "2c249a8cb50652bd"}}
```

### hypotheses/ID/

One folder a hypothesis, made when its answer is taken in (or, for a seed, copied from `SEEDS`).

| File | What it is |
|---|---|
| `request.md` | The whole request text the proposer was given (absent for seeds, and for a hand answer collected without its `NAME.md` beside it). Its hash is `request_sha`. |
| `answer.md` | The answer taken in, whole. |
| `answer_first.md` | The first answer, when it could not be taken and the proposer was asked once more. |
| `idea.json` | The idea and the request's metadata (above). Absent when the answer could not be read. |
| `signal.py`, `detector.py`, `measure.py`, `ROLE.py` | The code, one file a role of the record's kind. |
| `signal_independent.py` | The independent version of the signal, from another model's answer (or written by hand for a seed). |
| `independent_answer.md` | The answer it was taken from. |
| `result.json` | The last test's row, as written to the register (without later notes). |
| `stages/STAGE/HASH.json` | Each stage's stored runs, one file a block (below). |

Lessons and critics are not files here: they are update rows in the register, and a live run's critic text is also in `OUT/notes/`.

#### Stored stages

`stages/STAGE/HASH.json`, where `HASH` is the hash of the block's key (the domain's `block_key(block)`, or the block as given). Each holds:

```json
{"key": [{"detector": "2c249a8cb50652bd", "signal": "10940ecb041ab5ac"}, 3, "69a4a80e1b51d300",
         "59e8c17438091f83", "45f73825ace77ef0", "44136fa355b3678a", 30, 1,
         ["bisect", "collections", "dataclasses", "functools", "heapq", "itertools", "math", "numpy",
          "statistics", "typing"],
         "3.12.16 2.2.6", "unshare", "quiet/05", "5d667910f2e4eaf7"],
 "ran": [{"utc": "2026-12-23T10:24:38Z", "common": "617c5aa+changes", "code": {"...": "..."}}],
 "result": {"...": "..."}}
```

The key (`stage_key` plus the block), in order: the hash of each role's source; `FORMAT`; the adapter's hash; the worker's hash; `TRIAL_CODE` (the hash of the source of `Engine._seed_of`, `block_tests` and `block_measures`, the code that makes trials and seeds); the `DEPENDS` hash; `CALL_S`; `MEM_GB`; the sorted `IMPORTS`; the worker's Python and numpy versions; `SANDBOX`; the block's key; the block's fingerprint (the domain's `fingerprint(block)`, or by default the hash of every file's relative name and content hash under the block's path). A stored block whose key differs is run again; one whose key matches is reused. The domain file as a whole is not in the key (rewording its brief reruns nothing), nor are `RATE`, `GAP_*` or the split, which change only the analysis.

`ran` is a list for a recovery (one provenance for each run that added to the block: a screen's trials, then the rest) and a single provenance for an observation.

A recovery block's `result`:

| Field | What it is |
|---|---|
| `block` | The block. |
| `plain` | The detector's detections on the plain data, true arrangement. |
| `controls` | The detector's highest score on each control arrangement (`null`: nothing reported). |
| `control_scores` | Each control run's scores, highest first, at most 1000 (`MAX_SCORES`). |
| `baseline_plain` | The project's method's scores on the plain data, highest first. |
| `baseline_controls`, `baseline_control_scores` | The same for the method on each control. |
| `trials_by` | One trial a strength, keyed `"INDEX:STRENGTH"` (`"2:5.0"`), so a strength added later runs only what is missing. |
| `baseline_reused` | Whether the method's plain runs came from `OUT/baseline/`. |
| `seconds` | Time spent on the block, summed over the runs that added to it. |

A trial, real (one planted item of five shown):

```json
{"items": [{"detector": 5.229893599965472, "detector_plain": 2.282049017698301,
            "baseline": 3.6339755646199374, "baseline_plain": 2.465733649870278,
            "truth": {"x": 160.0, "v": -2.0}}, "..."],
 "changed": [0],
 "cost": {"plant": {"wall_s": 0.031, "cpu_s": 0.022, "max_rss_mb": 34.0},
          "detect": {"wall_s": 0.049, "cpu_s": 0.045, "max_rss_mb": 35.3}, "baseline_s": 0.01, "wall_s": 0.1}}
```

Each item gives the best detector and baseline scores on that item with the planting and on the plain data, and the item as the adapter's `truth()` gave it, so where an idea planted can be checked without running it again. `changed` lists which arrays the planting changed.

An observation block's `result` is `{"block", "real", "controls": [...]}`: the measure in the true arrangement and in each control.

### baseline/HASH.json

The project's own method's plain runs on each block, kept once for every hypothesis (they do not depend on one), `HASH` being the hash of the block's key:

```json
{"key": [3, "69a4a80e1b51d300", "59e8c17438091f83", "44136fa355b3678a", 30, 1,
         ["bisect", "...", "typing"], "3.12.16 2.2.6", "unshare", "quiet/05", "5d667910f2e4eaf7"],
 "ran": {"utc": "...", "common": "...", "code": {"...": "..."}},
 "result": {"plain": [{"...": "..."}], "control_scores": [[...], [...], [...], [...]]}}
```

The key (`baseline_key`): `FORMAT`, the adapter's hash, the worker's hash, the `DEPENDS` hash, `CALL_S`, `MEM_GB`, `IMPORTS`, the Python and numpy versions, `SANDBOX`, the block's key and its fingerprint. It holds no hypothesis code. `result` keeps the candidates and scores, never a cut: each test sets its own. When the key no longer matches, the next test runs the method again and replaces the file.

### cells/CCCCC.json

A cell of requests, frozen when its first request is planned (`plan_request`, `_freeze_cell`), five digits from `00000`. Later requests of the cell read it and change nothing in it.

| Field | What it is |
|---|---|
| `kind` | The cell's kind of request, after fallbacks. |
| `viewpoint`, `assumption` | From the domain's `VIEWPOINTS` and `ASSUMPTIONS`. |
| `parents` | Ids shown in full to every request of the cell. |
| `question` | The open question it answers, or `null`. |
| `replications` | For a replication cell, the findings given to its requests, one each. |
| `order` | The shuffled order of conditions: `[proposer index, sees the register]` for each position. |
| `memory_text` | The memory as it was when the cell was frozen: the register, the lessons, the critics' notes, other projects' findings. |
| `parents_text` | The parents shown in full, with their code. |
| `register_ids` | The ids in the register at freezing. |
| `frozen_utc` | When. |

A real one, trimmed:

```json
{"kind": "new", "viewpoint": "signal processing", "assumption": "a thing shows in one reading",
 "parents": [], "question": null, "replications": [],
 "order": [[0, false], [0, true], [1, true], [1, false]],
 "memory_text": "\n## Every hypothesis tested so far (measured by the engine)\n\n- seed_drift [recovery, seed, ...",
 "parents_text": "", "register_ids": ["seed_drift", "seed_nothing", "seed_single"],
 "frozen_utc": "2026-12-23T11:14:39Z"}
```

### inbox/

Requests written for a person, and the answers saved beside them (see [cli.md](cli.md#collect)).

| File | Written by | What it is |
|---|---|---|
| `NAME.md` | dry or manual `run`; `seed` | The request text. `NAME` is a hypothesis id (`x0003_new`) or `ID.independent` for an independent version. |
| `NAME.meta.json` | the same | What will be recorded with the answer: the request's metadata and `"request"` (`hypothesis`, `independent`, `lessons` or `critic`), with `"of"` naming the hypothesis for the last three and optionally `"model"`. |
| `NAME.answer.md` | a person | The answer. |
| `NAME.taken` | `collect`; a live run | The time it was taken in. A live run that asks an owed independent version also writes `ID.independent.taken` if the inbox holds that request, so it is not answered twice. |

A real meta file from a dry run:

```json
{"kind": "new", "viewpoint": "signal processing", "assumption_key": "a thing shows in one reading", "parents": [],
 "saw_register": false, "memory": "none", "proposer": "by hand", "cell": 0, "position": 0, "cell_shown": [],
 "memory_sha": null, "request_sha": "8c5bab34f4331c0d", "request": "hypothesis"}
```

### questions.jsonl

Questions for later requests of kind `explain`, `explain-observation` or `replicate`. Each is added once (by `qid`) and is open until a register row's `idea.question` names it.

| Field | What it is |
|---|---|
| `qid` | `leads:ID` (a search found places over the threshold), `explain:ID:OTHER` (a detector finds another hypothesis's planting where the method does not), the domain's own `qid` (its `questions()`), or `rep:RID` (its `replications()`). |
| `kind` | `explain-observation`, `explain` or `replicate`. |
| `parents` | Hypotheses the question is about; shown in full to the request that takes it. |
| `text` | The question as the request states it. |
| `trigger` | What raised it (`{"leads": n}`, the cross-test figures, the domain's own, or `{"source": ...}`). |
| `utc` | When. |

A real one, trimmed:

```json
{"qid": "leads:seed_drift", "kind": "explain-observation", "parents": ["seed_drift"],
 "text": "seed_drift's detector, at its threshold, passed 1 places in the plain data of 13 blocks (exploratory). The strongest: [...]. What could they be? Propose hypotheses that would tell.",
 "trigger": {"leads": 1}, "utc": "2026-12-23T10:24:59Z"}
```

### Other files in OUT

| File | What it is |
|---|---|
| `cross.json` | `{ID: {OTHER_ID: {strength: {"baseline": share, "detector": share}}}}`: each detector, at its main-class threshold, on the plantings of up to three (`CROSS_MAX`) earlier non-failed recoveries, on the first three (`CROSS_BLOCKS`) blocks of the main class. Not stored block by block: rerun each time. |
| `notes/critic_NNNN.md` | A live run's critic answer for request NNNN, after a first line `<!-- critic: MODEL; proposer: MODEL (GENERATOR); web search: yes|no -->`. The last three are shown in full (up to 3000 characters) in later requests' memory, older ones as a 300-character line. |
| `home/` | The worker's `HOME` (libraries read settings there as they are imported). Usually empty. |
| `worker.err` | Every worker's standard error, appended: where to look when a worker "ended" or "did not start". |
| `run.lock.d/owner` | Present while a command holds the project's lock: `HOST PID TOKEN`. Its modification time is renewed every 20 s. |
| `*.jsonl.lock.d/` | Short-lived locks for appends. A leftover one older than 120 s is broken by the next writer. |

## The shared state folder

| File | What it is |
|---|---|
| `calls.jsonl` | Every model call, every project's: the call log the weekly stop and the monthly cap are read from. |
| `lock.d/` | The lock held while reading or writing the call log (`models.LOCK`). |
| `claude-queue.lock.d/` | The queue: held for the whole of each `claude -p` call, so calls go one at a time on the computer. |
| `weekly-stop.json` | A raised weekly stop, if any: `{"stop": 0.9, "until": EPOCH_SECONDS, "set": UTC}`. It ends at `until`, the week's reset. |
| `blank/` | An empty folder `claude -p` runs in, away from any project's files and instructions. |
| `findings.jsonl` | What projects publish to each other. |

### calls.jsonl

A `claude -p` call writes one row after it returns (`_claude_once`). A real row from a working installation, its project's name replaced:

```json
{"utc": "2026-12-23T10:42:07Z", "project": "PROJECT", "generator": "claude", "model": "claude-opus-5-5",
 "chars_in": 9906, "chars_out": 2347, "cost_usd": 0.0697458,
 "seven_day": {"utilization": 0.42, "resetsAt": 1798387200, "status": "allowed"},
 "five_hour": {"utilization": 0.07, "resetsAt": 1798034400, "status": "allowed"},
 "windows": {"five_hour": {"...": "..."}, "seven_day": {"...": "..."}}}
```

| Field | What it is |
|---|---|
| `project` | The domain's `NAME` (or whatever name another caller of `models.py` gave). |
| `model` | The model asked (`null` if none was named). |
| `chars_in`, `chars_out` | Characters of the request and of the answer. |
| `cost_usd` | The cost `claude -p` reports for the call. Under a subscription this is an estimate at API prices, not money spent. |
| `seven_day`, `five_hour` | The account's usage windows as the call's stream reported them: share used, reset time (Unix seconds), status. `seven_day` is what the weekly stop reads. |
| `windows` | Every window the account reported (a per-model allowance shows here too). |

An API call writes two rows: a reservation before it is sent (`{"utc", "project", "generator": "api", "id", "reserve_usd"}`) and, when it returns, a settlement (`{"utc", "project", "generator": "api", "settles": ID, "cost_usd", "model", "stop_reason", "input_tokens", "output_tokens", "cache_read", "cache_write", "request_id"}`). A reservation never settled (the call failed or the process died) stays counted at its full amount for the month.

### findings.jsonl

When a domain sets `PUBLISH`, each test row that is not "failed", and each later lessons note, appends the hypothesis in words (`Engine.publish`). A project with `RECEIVE` (the default) is shown other projects' latest finding for each hypothesis, the last 12, in its requests' memory, labelled as measured on their own data.

A real row (made from the example for this page, with a block name and a path put into its idea to show the scrubbing):

```json
{"project": "example", "id": "x0001_new", "utc": "2026-12-23T11:21:59Z", "record": "recovery",
 "name": "a faint steady sensor",
 "idea": "One sensor reads slightly high in every reading; ... Seen first in [a block], see [a path][a block][a path]",
 "assumption_broken": "a thing shows in one reading", "outcome": "gap, leads (exploratory)",
 "measures": {"gap": [5.0], "noisy_gap": [8.0, 16.0], "false_rate": {"quiet": "insufficient", "noisy": "insufficient"},
              "independent_gap": {"quiet": [5.0]}},
 "evidence": "outcome and measures: measured on example's own data by its engine; not shown anywhere else",
 "interpretation": "Summing each sensor over the readings finds a steady faint offset that no single reading shows.",
 "source": {"register_id": "x0001_new", "common": "c7b0aa7+changes",
            "shas": {"signal": "46041cbf25210912", "detector": "550992c3f3569d7c"}}}
```

What is scrubbed (`Engine._scrub`), in `name` (cut to 200 characters), `idea` (1200), `assumption_broken` (300) and `interpretation` (800): every block name and block key of the project longer than two characters becomes `[a block]`, and anything that looks like a path (a slash or backslash followed by six or more path characters, with an optional drive letter) becomes `[a path]`. Not scrubbed: `outcome`, `measures` (numbers; the search's `leads` are left out entirely), and `source`. Numbers a proposer quotes in its words are not removed. `interpretation` is the proposer's lessons only when they matched the measurements, else `null`. Failed tests are never published; negative outcomes are.

## The final test's ledger

`final.py` writes one JSON file (not JSON Lines) where the project's own script puts it, replaced atomically under an exclusive `flock` on `LEDGER.lock`. A real one, made for this page:

```json
{"declared": {"families": 3, "alpha": 0.05, "per_family": 0.016666666666666666,
              "utc": "2026-12-23T11:18:32Z", "common": "c7b0aa7475f3"},
 "families": {"demo": {
   "frozen": {"detector.py": "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881"},
   "frozen_utc": "2026-12-23T11:18:32Z", "note": "demo", "common": "c7b0aa7475f3",
   "test": {"n": 5, "mean": 0.38, "sd": 0.2387, "t": 3.559, "p": 0.0118, "left_out_exposed": ["2027-01"],
            "passes": true, "t_passes": true, "conditions": {}, "level": 0.016666666666666666,
            "units": [["2027-02", 0.5], "..."], "what": "demo units", "utc": "2026-12-23T11:18:32Z",
            "common": "c7b0aa7475f3"},
   "prospective": [],
   "planned": {"units": 24, "effect_over_sd": 0.6, "power": 0.747, "units_for_80": 27},
   "began": "2026-12-23T11:18:32Z"}},
 "exposed": [{"labels": ["2027-01"], "what": "a warm-up read", "by": "demo", "utc": "2026-12-23T11:18:32Z"}]}
```

`declared` is written once and never changes (a `FinalTest` opened with another budget is refused). Each family has `frozen` (full SHA-256 of each file of its candidate), `frozen_utc`, `note`, `common`, `test` (`null` until tested), `prospective` (`[label, value, utc]` units reported, never tested), and optionally `planned` and `began`. `exposed` lists sealed units already read; a test leaves out those recorded before its `begin`. Here `common` is a 12-character commit with no `+changes` marker, unlike the engine's.
