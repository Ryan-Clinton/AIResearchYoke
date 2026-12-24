# Configuration reference

The engine is configured in three places:

1. **the domain module**: everything about one project (its data, classes, gates, proposers, limits). Every setting, with its default, is in [domain.md](domain.md); the ones that shape live runs are also explained in [live-runs.md](../guides/live-runs.md).
2. **environment variables**: a handful, listed below, mostly for tests and for moving shared state.
3. **constants in the code**: the usage stop, the monthly cap, prices, lock timings. Changing one means editing the file (and is a change to every project using that checkout).

## Environment variables

Every variable the engine, its worker, `models.py`, the job system's folder logic and the example read (from a search for `os.environ` and `getenv` across `research/` and `jobs/jobs.py`):

| Variable | Read by | Default | Effect |
|---|---|---|---|
| `RESEARCH_STATE` | `models._state` | unset: the job system's machine folder plus `research` (below) | The shared state folder: the call log, its lock, the call queue, the raised stop, `blank/` and `findings.jsonl`. Read once, when `models.py` is first imported, so it must be set before the engine starts. |
| `RESEARCH_UNSANDBOXED` | `Domain.__init__` | unset | Must be `1` for a domain with `SANDBOX = "none"` to load at all. Meant for tests of trusted code only. A live run refuses an unsandboxed domain whatever this says. |
| `RESEARCH_EXAMPLE_OUT` | `example/domain.py` | `.cache/research-example` in the engine's checkout | The example project's `OUT` folder. Point it elsewhere to run the example without touching an existing copy. |
| `RESEARCH_EXAMPLE_SANDBOX` | `example/domain.py` | `unshare` | The example's `SANDBOX`. `none` also needs `RESEARCH_UNSANDBOXED=1`. |
| `JOBS_MACHINE` | `jobs.machine` | unset | The job system's per-computer folder. When `RESEARCH_STATE` is unset, the research state is `JOBS_MACHINE/research`. |
| `WSL_DISTRO_NAME` | `jobs.in_wsl` | set by WSL | Says the engine runs in WSL (as does "microsoft" in `/proc/version`). In WSL the machine folder is in the Windows user's folder, so engines in WSL and on Windows share one state. |
| `XDG_STATE_HOME` | `jobs.machine` | `~/.local/state` | Where the machine folder goes on Linux outside WSL: `XDG_STATE_HOME/common-jobs`. |
| `PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TZ` | `engine.worker_env` | the engine's own | The only variables passed to the worker (`WORKER_ENV`), plus `HOME`, which is set to `OUT/home`. Inside the sandbox the worker then deletes everything but `PATH` and `LANG` (`worker._hide`). |
| `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS` | set by `worker.main` | (set to `1`) | Not read: the worker sets them so numpy starts no threads, since a process with several threads cannot enter the nested namespace that locks the sandbox. |

Two more are read by programs the engine starts, not by the engine:

- **`ANTHROPIC_API_KEY`** (and the `anthropic` package's other settings): read by `anthropic.Anthropic()` in `models.call_api`, for `--generator api`. The engine itself never reads or records it, and the worker never receives it.
- **`claude -p`** (for `--generator claude`) inherits the engine's whole environment and uses whatever sign-in the `claude` command line has. It runs in the state folder's `blank/` with `--safe-mode`, so no project's instructions, plugins, hooks or output style reach it. If the environment carries an API key that `claude` would use instead of a subscription sign-in, the calls may be billed to that key and carry no weekly reading; check before a first live run that a call's row in `calls.jsonl` has a `seven_day` reading.

The test suite's `research/tests/conftest.py` gives each run its own folder, `.cache/pytest-research/run-PID` in the checkout (pytest's temporary files in `tmp`, `RESEARCH_STATE` in `state`; folders of ended runs are removed), and sets and `RESEARCH_UNSANDBOXED=1`, before anything is imported, so tests never touch the real call log or stop.

## The shared state folder

Every project on a computer shares one state folder, so that one weekly stop, one call queue and one monthly cap cover all of them. `models._state` finds it:

1. `RESEARCH_STATE`, if set.
2. Otherwise the job system's machine folder plus `research`. `models.py` imports `jobs` from the `jobs/` folder beside `research/` in the same checkout, and `jobs.machine()` gives:
   1. `JOBS_MACHINE`, if set;
   2. in WSL, the Windows user's folder as WSL sees it, plus `.local/state/common-jobs`. The Windows folder is asked of Windows once (`cmd.exe /c echo %USERPROFILE%`, converted with `wslpath`) and kept in `~/.local/state/common-jobs-windows-home` on the Linux side;
   3. otherwise `XDG_STATE_HOME/common-jobs`, or `~/.local/state/common-jobs`.
3. If importing `jobs` or asking it fails, `~/.local/state/common-jobs/research` (this fallback ignores `XDG_STATE_HOME`).

So, by default:

| Where the engine runs | State folder |
|---|---|
| Linux | `~/.local/state/common-jobs/research` (or under `XDG_STATE_HOME`) |
| WSL | the Windows user's folder, reached from WSL through `/mnt/c/...`, then `.local/state/common-jobs/research` |
| Windows (the engine's model calls only; the sandbox needs Linux) | `%USERPROFILE%\.local\state\common-jobs\research` |

In WSL, if Windows cannot be asked (interop switched off, say) the folder silently falls back to the Linux one, and engines in WSL and on Windows stop sharing a stop and a cap. `python models.py` from each side shows the reading each one sees; if they differ, check where each points.

To see where the state folder is:

```bash
cd research && python -c "import models; print(models.STATE)"
```

What it holds is described in [records.md](records.md#the-shared-state-folder). The domain's `OUT` folder is separate and per project: it is whatever the domain module sets `OUT` to.

## Pointing a test or a second installation at its own state

**A test, or an experiment with the example.** Give it its own state and its own `OUT`, so nothing it does is counted against, or shown to, real projects:

```bash
cd research
export RESEARCH_STATE="$PWD/../.cache/my-test-state"
export RESEARCH_EXAMPLE_OUT="$PWD/../.cache/my-test-example"
python engine.py --domain example/domain.py seed
python engine.py --domain example/domain.py run          # dry: a request in the new OUT's inbox
```

A domain of your own for tests can read its `OUT` from a variable of its own, as the example does. Set `RESEARCH_STATE` in the environment, not inside Python after the engine is imported: `models.STATE` and `engine.FINDINGS` are fixed at import.

**A second installation on the same computer** (another checkout of the engine, or another user's) shares the first one's state by default, which is usually right: both spend the same subscription and the same API account. Give it its own `RESEARCH_STATE` only when it uses a different account, and then remember that the weekly reading is the account's own: two state folders for one account means two queues (calls can run at once) and two caps (each counting only its own calls), while the weekly stop still sees the account's whole use through each call's reading.

**A second installation that should share state across systems** (one engine in WSL, one on Windows, one on another Linux user) needs every side to resolve to the same folder: set `RESEARCH_STATE` (or `JOBS_MACHINE`) to the same path on each, as each sees it. The locks are folders made with `mkdir` and renewed by touching a file, which works on a shared Windows drive seen from WSL.

## Constants in the code

None of these is an environment variable. Each is a module-level name; changing it means editing the file.

`research/models.py`:

| Name | Value | What it does |
|---|---|---|
| `WEEKLY_STOP` | 0.75 | No `claude -p` call once the newest weekly reading is at or over this share. Can be raised for one week with `python models.py raise-stop S`. |
| `MONTHLY_CAP_USD` | 100.0 | API spend per calendar month (UTC), every project's, settled plus reserved. |
| `PRICES` | per model: input, output, cache read, cache write, in dollars a million tokens | Used to reserve an API call's most possible cost and to price its settlement. An unknown model is priced as `DEFAULT_MODEL`. |
| `DEFAULT_MODEL` | `claude-opus-5-5` | The API's model when none is named. |
| `MAX_TOKENS` | 64000 | An API call's output limit, and part of its reservation. |
| `CRITIC_TOOLS` | `WebSearch,WebFetch` | The only tools a critic gets under `claude -p` (to look for prior art). Every other call has no tools. |
| `QUEUE_WAIT_S` | 14400 (4 hours) | How long a `claude -p` call waits for the queue before it is refused. |
| `LEASE_S`, `RENEW_S` | 120, 20 | A lock not renewed for `LEASE_S` seconds is broken; holders renew every `RENEW_S`. |

`research/engine.py`:

| Name | Value | What it does |
|---|---|---|
| `KINDS` | `new, mutate, explain-observation, new, combine, explain, new, revisit` | The default cycle of kinds of request, one a cell. A domain's `KINDS` replaces it. |
| `CRITIC_EVERY` | 4 | A critic is asked on every request whose number is a multiple of this (and on every reasoning record). |
| `CROSS_BLOCKS`, `CROSS_MAX` | 3, 3 | Cross-tests: on this many blocks of the main class, against this many earlier recoveries. |
| `SURPRISE_DETECTOR`, `SURPRISE_BASELINE` | 0.5, 0.2 | A cross-test that finds another planting at least this well, where the method found at most this, raises an `explain` question. |
| `MAX_LEADS`, `MAX_SCORES` | 200, 1000 | Leads kept in a search's record; scores kept for each control run. |
| `STARTUP_S` | 600 | How long a worker may take to start and load a block. |
| `LOAD_RETRY_S` | 60, 300, 900 | Waits before starting a worker again when loading a block failed (the project's adapter, no model code). Also used to retry a file read that fails in passing. |
| `CONTENDED_CPU`, `CONTENDED_WAIT_S` | 0.5, 60 | Code that runs out of wall-clock time while using under half its CPU limit is taken to have met a busy computer: the block is run once more after 60 s. |
| `FORMAT` | 3 | The stored-result format; results of another format are run again. |

`research/worker.py`: `SHOW` (the top-level folders the sandbox leaves; every other is emptied) and `HIDE_TOO` (folders inside them emptied too), `MAX_TRUTH` (50 planted items), `MAX_DETECTIONS` (1000), `MAX_CALL_CHARS` (an answer of a project's own role, at most 1 000 000 characters as JSON).

The per-project limits (`CALL_S`, `MEM_GB`, `OP_S`, `WORKERS`, `TEST_BLOCKS` and the rest) are domain settings: see [domain.md](domain.md).
