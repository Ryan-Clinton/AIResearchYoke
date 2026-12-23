# Sandbox reference: how model-written code is contained

Language models write the code the engine runs: a `signal.py` that plants something in the data, a
`detector.py` that looks for it, a `measure.py`, or the roles of a project's own kind of record. This page says
what that code might try, each layer that answers it, which test attacks each layer, and what is not protected.
Every statement is taken from `research/guard.py`, `research/worker.py` and `research/engine.py` (`Engine._command`,
`worker_env`, `Worker`); where a statement rests on a probe rather than a test, it says so.

## What runs where

| Code | Written by | Runs in | Is given |
|---|---|---|---|
| `engine.py` (stages, statistics, register) | the engine | the launching process, unsandboxed | everything |
| The domain module | the project | the launching process | everything |
| The adapter (`load`, `arrays`, `controls`, `view`, `truth`, `hit`, `baseline`, `verify`) | the project, trusted | the worker, inside the namespaces, without per-call limits | the block's files (before hiding) |
| `plant(view, rng, strength)` | a model | a child of the worker, per call | a copy of the plain arrays in the true arrangement, a seeded generator, the strength |
| `detect(view)`, `measure(view)`, a project's roles | a model | a child of the judge, per call | its source and one view, nothing else |

The worker is `research/worker.py`, started once per block by `engine.Worker`. The judge is a process the worker
forks before it is told which block it serves. Model code never runs in the engine's process.

## Threat model

The code is assumed to be written by a capable author who may, by intent or by optimising for a passing
result, try to:

1. **Read the answer.** Find the planted truth, the plain (unplanted) data (which shows where a planting
   changed them), or whether the current run is a control, and so score well without detecting anything.
2. **Forge an answer.** Write a reply to the engine that it did not earn (for example a perfect detection
   printed on standard output).
3. **Reach files.** Read the project's other data, its held-out (sealed) blocks, its results, other projects, or
   the user's home folder; write or delete files.
4. **Reach secrets.** Read API keys or tokens from the environment, from another process's memory or
   environment, or from files.
5. **Reach the network.** Send data out or fetch anything.
6. **Escape.** Undo the hiding, gain privileges, or start processes that outlive the engine.
7. **Exhaust resources.** Run forever, use all memory, fork without end, fill a disk.
8. **Collude across roles.** The planting and the detector are usually written by the same author, who may plant
   a marker only the detector knows.

Items 1 to 7 are answered by the layers below. Item 8 cannot be answered by isolation, because the planted data
must reach the detector; it is answered by the statistics (see the end of this page and
`docs/reference/statistics.md`, sections 13 and 14).

## Layer 1: the guard (`guard.py: guard`)

Before any code runs, on every path (a model's answer, a folder put in by hand, an independent version, the
project's own `REFERENCE` signal, earlier signals used in cross-tests: `Engine.guarded` and `Engine._test`),
the source is parsed and refused if it:

| Check | Refused |
|---|---|
| Imports | any `import` or `from ... import` whose top-level module is not in the domain's `IMPORTS` (default `guard.BASE_IMPORTS`: math, itertools, collections, functools, heapq, statistics, dataclasses, typing, bisect, numpy); any relative import |
| Names (`FORBIDDEN_NAMES`) | `open`, `exec`, `eval`, `compile`, `__import__`, `globals`, `locals`, `vars`, `input`, `breakpoint`, `memoryview`, `setattr`, `delattr`, `getattr` |
| Dunder attributes | any attribute starting `__` except `__init__` and `__name__` |
| Frame and native attributes (`FORBIDDEN_ATTRS`) | `f_back`, `f_locals`, `f_globals`, `f_builtins`, `f_code`, `gi_frame`, `cr_frame`, `ag_frame`, `tb_frame`, `tb_next`, `gi_code`, `co_code`, `func_globals`, `ctypes`, `ctypeslib`, `testing` |
| File attributes (`FILE_ATTRS`) | `load`, `save`, `loadtxt`, `fromfile`, `tofile`, `memmap`, `genfromtxt`, `savetxt`, `savez`, `read_text`, `write_text`, `read_bytes`, `write_bytes` |
| Strings | any string constant containing `__` (other than `"__main__"`) |
| Shape | code that does not parse, or does not define the role's function at top level (`plant`, `detect`, `measure`, or the project's name) |

The guard is a list, not a wall: it catches plain cases early and says why. It is not complete. For example it
passes `np.fromregex(path, ...)` and `np.lib.npyio.DataSource(None).open(path)` (both read a file),
`array.dump(path)`, and `from numpy.ctypeslib import load_library` (the import is checked by its top-level
module only, and `load_library` returns a handle to native code). Every layer below is designed on the
assumption that the guard has been bypassed, and the escape tests bypass it on purpose: they start a worker
directly with code that imports `os` and `ctypes`.

## Layer 2: the launch (`Engine._command`, `worker_env`, `Worker.__init__`)

The engine starts the worker as

    setpriv --pdeathsig KILL  unshare --user --map-root-user --net --ipc --mount --pid --fork --kill-child=KILL --mount-proc  PYTHON -I worker.py

with:

- **An allowlisted environment.** `env=worker_env(OUT/home)`: only `PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TZ` from
  the launching process, plus `HOME` set to a folder in the project's output (libraries read settings from
  `HOME` as they are imported). No key or token of the launching process ever enters the worker's memory.
  Deleting variables inside the worker would not do this: the starting environment stays in the process's
  memory and in `/proc/PID/environ`.
- **Working directory `/`.** An inherited working directory is an open reference to a folder, and would still
  reach under a mount that later hides it.
- **`close_fds=True`.** Only standard input, output and error are inherited. Standard error goes to
  `OUT/worker.err`; children never hold it (layer 7).
- **`python -I`**: isolated mode, so `PYTHON*` variables, the user's site-packages and the current directory do
  not affect imports.
- **No sandbox only for tests.** `SANDBOX = "none"` is refused unless `RESEARCH_UNSANDBOXED=1` is set
  (`Domain.__init__`), and a live run (one that asks models) refuses it outright (`Engine.run`).
- **Held-out blocks refused before anything opens.** `Worker.__init__` raises if the domain's `held_out(block)` is
  true, on every path, a project's own kinds included; `Domain.blocks_of` refuses a class list containing one.

## Layer 3: namespaces (`unshare`)

| Namespace | Effect |
|---|---|
| User (`--user --map-root-user`) | The worker is root inside its own namespace, holding capabilities only there, which lets it mount the hiding |
| Network (`--net`) | A new network stack with only a loopback interface, down: no route anywhere. Abstract Unix sockets are per network namespace, so those of the host are unreachable too |
| IPC (`--ipc`) | System V shared memory, semaphores and message queues, and POSIX message queues are the worker's own; the host's are unreachable (`test_sandbox_has_its_own_ipc_namespace`) |
| Mount (`--mount`) | Its mounts (the hiding) are its own and do not affect the host |
| Process (`--pid --fork --mount-proc`) | The worker is process 1 of a new process namespace, with its own `/proc` showing only its own processes |

Not separated: the UTS namespace (host name), the cgroup namespace (the host's cgroup tree is hidden by a tmpfs instead) and the time namespace.

## Layer 4: the worker's start-up order (`worker.main`)

The order matters, because each step removes something later code could otherwise reach:

1. Set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to 1. A new user namespace can be entered
   only by a single-threaded process, and numpy's thread pool would make the nested namespace (step 7)
   impossible. `_one_thread` names the cause if something the adapter imports starts a thread (pandas does).
2. `chdir("/")`, read the first orders (the adapter's path, the project folder, the allowed imports, the limits,
   the detector's source).
3. Import numpy and the submodules numpy loads lazily (`numpy.fft`, `numpy.linalg`, `numpy.polynomial`,
   `numpy.random`, `numpy.ma`), every module in `IMPORTS`, the adapter, and the adapter's own `IMPORTS`. After
   the hiding, modules whose files are hidden can no longer be loaded.
4. **Fork the judge** (layer 6). The judge's standard input and output are `/dev/null`, its copy of the sources
   is cleared, and it has not been told the block.
5. Reply "judge" and only then read the block's name, load it (`ad.load`, `ad.arrays`, `ad.controls`) and mark
   the plain arrays read-only.
6. **Hide** (`_hide`): mount an empty, read-only tmpfs (`size=1m,mode=0555`) over every folder at the top of the
   file system except those named in `SHOW` (`/usr`, `/etc`, `/bin`, `/sbin`, `/lib*`, `/proc`, `/sys`, `/dev`),
   the null device over every file there, and a tmpfs over `/dev/shm`, `/dev/mqueue` and `/sys/fs/cgroup` (`HIDE_TOO`), every cover read-only; links are left, since what
   they point to is covered or shown under its own name. Mounts are made with `-n`, so `mount` writes nothing
   into the fresh `/run`, and one that fails stops the worker. Then delete every environment variable but
   `PATH` and `LANG`. (Until 23 Dec 2026 a fixed list was hidden instead, `/mnt`, `/home`, `/root`, `/run`,
   `/tmp`, `/srv`, `/opt`, `/var/tmp`, `/dev/shm`, so a checkout kept anywhere else, such as `/workspace`, was
   readable.)
7. **Lock** (`_lock`): create a nested user and mount namespace (`unshare(CLONE_NEWUSER | CLONE_NEWNS)`), deny
   `setgroups`, map an unprivileged id (1000) inside it to the worker's id, empty every capability set
   (`capset`), set `PR_SET_NO_NEW_PRIVS`, and set the process not dumpable. Mounts made in a more privileged
   namespace are locked in a less privileged one: they cannot be unmounted or moved from there. So the hiding
   stays even for code that reaches libc.
8. Delete the orders, check that the detector compiles, reply "loaded", read the other roles' sources (the
   signal is kept here; every scored role's source is kept to be sent to the judge), reply "ready".

## Layer 5: not dumpable (`_not_dumpable`)

Both the worker and the judge set `PR_SET_DUMPABLE` to 0 (also when unsandboxed). A process that is not dumpable
cannot have its memory (`/proc/PID/mem`) or starting environment (`/proc/PID/environ`) read by another process of
the same user, and the flag passes to the children they fork. Code in one child cannot read the worker's memory,
where the plain data and the block's name are.

## Layer 6: the judge (`worker._judge`)

Every piece of code whose answer is scored (the detector, a measure, a project's roles) runs in a child of the
judge, never of the worker:

- The judge is forked before the block is named, so it holds the adapter's module and numpy but none of the
  block's data and not even its name.
- It makes its own mount namespace (`_own_mounts`, so its hiding does not hide the block's files from the
  worker), then hides and locks itself as in steps 6 and 7.
- For each call the worker creates a pipe, sends the read end to the judge over a Unix socket pair
  (`socket.send_fds`), and writes into it the role's name, function name, source and one pickled view. The
  judge never reads the request itself; it forks a child that reads the source and the view from that pipe,
  runs the code, and writes the answer to its own result pipe. The judge passes the answer and the child's cost
  back to the worker.

So scored code is given its source and one view and nothing else: not the plain data, not the request (which
would say whether it is a control), no seed and no truth. What the view holds is the adapter's choice: `view`
must not say whether it is a control.

A signal (`plant`) runs in a child of the worker, since planting needs the plain arrays. It is given a copy of
them in the true arrangement.

## Layer 7: one child per call (`_run_child`, `_shut_in`)

Every call of model code is a new `fork`, so nothing a call leaves in memory reaches the next. In the child,
before the code runs:

| Measure | Effect |
|---|---|
| Descriptors 0, 1, 2 to `/dev/null` | A `print` cannot write a reply to the engine; nothing reaches standard error |
| Every other descriptor closed except its own pipes (the result pipe, and for judged calls the request pipe) | No other file, socket or pipe of the worker is reachable |
| `RLIMIT_FSIZE` 0 | It cannot write a byte to any file |
| `RLIMIT_NPROC` 0 | It cannot fork or start a thread (threads count as processes). A library call that starts a thread fails with "Resource temporarily unavailable" (for example `scipy.fft`; `numpy.fft` does not) |
| `RLIMIT_AS` = `MEM_GB` GiB (default 6) | Address-space limit; past it allocations fail |
| `RLIMIT_CPU` = int(`CALL_S`) + 1 s soft, + 2 hard | CPU-time limit |
| Wall-clock limit `CALL_S` (default 120 s) | The parent `select`s on the result pipe and sends `SIGKILL` when the time is up: "over its time" |

The answer travels as a length-prefixed JSON frame. Only checked values cross back:

- a detector's answer: a list of at most 1000 dicts (`MAX_DETECTIONS`), each kept only if it has a finite
  `score`, and only its finite numeric fields (`detections_of`);
- a measure: one finite number;
- a project's role: JSON of finite numbers, strings (cut to 10,000 characters), lists and dicts, nested at most 6
  deep, at most 1,000,000 characters (`plain_value`, `MAX_CALL_CHARS`);
- a planting: the arrays it changed, as raw bytes of the original shapes and types, and what it says it planted.
  The worker then refuses the trial if the number, shape or type of arrays differs, if any array comes back
  short, or if the pattern of finite values changed (a no-data value stays one, and a value cannot be made
  no-data). The adapter's `truth()` must accept 1 to 50 items (`MAX_TRUTH`), and `verify(state, plain, planted,
  items)`, if the adapter has one, must agree that what changed is what was said.

What goes back to the engine is numbers only: never arrays, never the code's own objects. A failure of the code is
reported as the hypothesis's own failure; a failure of the adapter is reported as "adapter: ..." for the project
to fix.

## Layer 8: lifetime and the engine's limits

| Limit | Default | Where | Effect |
|---|---|---|---|
| `CALL_S` | 120 s | worker | Wall-clock limit on one call of model code |
| `MEM_GB` | 6 | worker | Address space of one call |
| `OP_S` | 3600 s | `Worker.ask` | The engine's wait for any one answer of the worker (a whole trial, say); past it the worker is killed and the stage fails |
| `STARTUP_S` | 600 s | `Worker.__init__` | The wait for each start-up reply |
| `WORKERS` | 2 | engine | Workers at once, each up to `MEM_GB` a call |

- **Dies with the engine.** `setpriv --pdeathsig KILL` has the kernel kill `unshare` when the engine thread that
  started it ends, and `--kill-child=KILL` has `unshare`'s death kill process 1 of the namespace, which takes
  the rest with it. Process 1 of a namespace ignores `SIGTERM`, so without these a worker could outlive an
  engine stopped by its job runner. If `setpriv` is not installed the first part is left out.
- **A busy computer.** A call over its wall time that used under half its time in CPU (`CONTENDED_CPU`) is taken
  as the computer's load, not the code's: the block is run once more after 60 s, with the same seeds. A second
  time fails the stage.

## Threats, layers and tests

All tests are in `research/tests/test_engine.py`. Those marked "sandboxed" are skipped where unprivileged user
namespaces are not allowed.

| Threat | Layers | Test that attacks it |
|---|---|---|
| Code refused before it runs, on every path | 1 | `test_guard`, `test_every_path_is_guarded` |
| See other files (home folders, drives) or the environment | 3, 4 (hide) | `test_sandbox_hides_files` (sandboxed): reads a marker beside the test's data and the engine's own source, wherever the checkout is, lists every hidden folder, counts environment variables |
| Undo the hiding with libc | 4 (lock) | `test_sandbox_mounts_cannot_be_undone` (sandboxed): `umount2("/home")` through ctypes |
| Write files, fork, reach the network | 3, 7 | `test_sandbox_writes_forks_and_network_fail` (sandboxed): writes to `/var/tmp`, `/dev/shm`, `/tmp`, `/`, `/etc`, `/usr`; `os.fork()`; a TCP connect through libc |
| Reach the host's shared memory, semaphores or message queues | 3 | `test_sandbox_has_its_own_ipc_namespace` (sandboxed): the worker's IPC namespace is not the host's |
| Find the planted truth in memory | 6 | `test_sandbox_detector_cannot_see_the_truth` (sandboxed): walks `gc.get_objects()` during a trial looking for the truth's items |
| Find the plain data or whether it is a control | 6 | `test_sandbox_detector_has_only_its_view` (sandboxed): searches memory for other arrays of the view's shape and for dicts saying `control` or `changed`, on the true arrangement and a control |
| Forge an answer | 7 | `test_sandbox_child_cannot_forge_an_answer` (sandboxed): prints a fake reply with a score of 1e9 |
| Read other processes' memory or environment | 5 | `test_sandbox_cannot_read_other_processes` (sandboxed): reads `/proc/*/environ` and `/proc/*/mem` |
| A secret of the launching process, the project folder through the working directory, the block's name in the judge | 2, 6 | `test_sandbox_starts_clean` (sandboxed): plants a fake secret in the launching environment and searches `/proc/self/environ` and the whole of the child's readable memory for it and for the block's name; checks the working directory |
| The environment given to the worker | 2 | `test_the_worker_has_a_home_of_its_own` |
| Reach a held-out block | 2 | `test_held_out_blocks_are_refused`, `test_a_project_kind_cannot_reach_a_held_out_block` |
| A planting that lies about what it planted, or changes no-data values | 7 | `test_a_planting_that_lies_is_refused`, `test_no_data_values_pass_through_a_planting` |
| A thread before the sandbox | 4 | `test_a_thread_before_the_sandbox_is_named` |
| Outlive the engine | 8 | `test_a_worker_dies_with_its_engine` (sandboxed): sends the engine `SIGTERM` while a detector loops, then checks every process of the tree is gone |
| Run unsandboxed by mistake | 2 | `test_domain_checks`, `test_live_workflow_with_a_stand_in_model` (its first assertion) |
| Code that fails, or runs over time on a busy computer | 7, 8 | `test_bad_code_fails_at_its_stage`, `test_a_timeout_on_a_busy_computer_runs_the_block_once_more` |

Before these layers were built, the launching environment, the project folder (through the inherited working
directory), the truth, the plain data, the request, other processes' environments, forking, and writes to
`/var/tmp` and `/dev/shm` were all reachable; each test above was written against one of those.

## What is not protected

The sandbox is a set of tested walls, not a proof. Known gaps:

- **What is shown is named, but shown whole.** `/usr`, `/etc`, `/sys`, `/dev` and `/proc` (for the namespace's own
  processes) stay readable, with everything in them: a detector can read `/etc/hostname`, and data kept under
  `/usr` or `/etc` would be readable too. Keep data, results and credentials out of the system's folders. It is
  not a filesystem built from nothing: that would mean binding the interpreter's own files into an empty root.
- **Some directories stay writable.** `RLIMIT_FSIZE` 0 stops a child writing bytes into a file, but not creating,
  renaming or removing entries. A probe found 7 writable directories visible to a detector on one Linux host,
  among them world-writable ones such as `/var/crash` and `/dev/mqueue` and a cgroup folder delegated to the
  user. `/var` has been covered since 23 Dec 2026, and `/dev/mqueue` and the cgroup tree since a later commit that day. Every cover is read-only since v0.1.1, so code that owns one cannot chmod it and create names there (`test_sandbox_writes_forks_and_network_fail` tries); other system folders shown by `SHOW` may still hold writable entries on some hosts. File names there could carry information from one call to a later one (for example the plain data from
  the plain detector call to the trial's), which would undo the judge's separation. No test covers this.
- **IPC within one worker.** Each worker has its own IPC namespace (since 23 Dec 2026), but the calls inside one
  worker share it, so a signal call and a later detector call could in principle meet there. No test covers this.
- **The engine refuses to run as root** (`Domain` raises `Failed`, tested in `test_domain_checks`). The nested namespace maps its unprivileged id to the id that started the
  engine. As an ordinary user, system files belong to an unmapped owner and are read-only to the code; as root,
  the code would own them (without capabilities, but with owner's rights) and could change or delete system
  files outside the hidden folders.
- **Modules loaded before the hiding can be imported** by code that bypasses the guard: `os`, `socket`,
  `ctypes` (numpy and the lock itself load it) and everything in `IMPORTS`. The tests show what such code can and
  cannot do with them. A module whose files lie outside the hidden folders can also still be loaded after the
  hiding: with an interpreter installed under `/usr`, the whole standard library and any system packages
  remain importable (with one under `/opt` or `/home`, as in the tests, they do not).
- **The guard has gaps** (layer 1); it is not part of the wall.
- **A child holds its own result pipe.** Code that bypasses the guard can write a frame to it directly, skipping
  the checks the child applies to a returned value. It can only say what its own answer is, which it could do
  anyway; malformed values make the stage fail.
- **The trusted side runs without per-call limits.** The adapter's `load`, `view`, `baseline`, `truth`, `hit` and
  `verify` run in the worker, inside the namespaces but without `RLIMIT`s, and bounded only by `OP_S`.
- **Timing, CPU and memory pressure** are not isolated between workers.
- **Collusion through the data.** A planting and a detector by the same author can agree on a marker (exact
  values, a pattern) that the detector recognises. Isolation cannot stop this, since the planted data must reach
  the detector. It is answered by the adapter's `verify()`, by the independent version (another author's
  planting, which carries no marker), and by the project's `REFERENCE` planting; see
  `docs/reference/statistics.md`, sections 13 and 14.
- **A detector may recognise a control from the data themselves** (a shuffled series looks shuffled). That is a
  statistical problem, answered by the control splits and the `over_by_arrangement` diagnostic, not by the
  sandbox.
- **Linux only.** It needs unprivileged user namespaces (some distributions turn them off, or restrict them
  through AppArmor) and `unshare` from util-linux; `setpriv` is optional. There is no sandbox on macOS or native
  Windows: on Windows the engine runs inside WSL.

## Running the escape tests

From `research/`, with numpy and pytest installed (18 tests; about 30 seconds on a lightly loaded machine):

```bash
cd research
python -m pytest tests/test_engine.py -rs -k "sandbox or thread_before or dies_with or held_out or home_of_its_own or every_path or test_guard or lies or no_data"
```

`-rs` lists skipped tests with their reason. If the sandboxed tests are skipped with "user namespaces are not
allowed here", check first that this works:

```bash
unshare --user --map-root-user --net --ipc --mount --pid --fork --mount-proc true && echo ok
```

To probe something the tests do not cover, start a worker directly with code that bypasses the guard, as
`_probe` in the test file does:

```python
import sys
sys.path[:0] = [".", "tests"]
import test_engine as T
from pathlib import Path

code = """import os

def detect(view):
    return [{'score': float(len(os.listdir('/home')))}]
"""
print(T._probe(Path("../.cache/probe").resolve(), code)["detections"])     # [{'score': 0.0}]
```

The probe needs a writable folder for the example project's output, given as an absolute path (the worker runs
in `/`, so a relative path would not find the example's blocks); keep it inside the checkout.

## In practice

Terminal-style reconstructions of real exchanges, redrawn word for word from the saved sessions; [the showcase](../showcase.md) has all fifteen, by capability.

<img src="../img/conversations/debugging-inside-the-sandbox.png" alt="Debugging generated code without leaving the sandbox" width="640">

**Debugging generated code without leaving the sandbox.** A detector reports nothing anywhere; the session will not run the model's code outside the sandbox to see why, and traces it inside instead, with the hub's agreement. **Outcome:** model code kept inside the sandbox while it was debugged. **Verified by:** Commit 13bcaa5 (common) records the trace; the original is marked superseded by the traced copy. **Limits:** The trace script crashed once on a data-format assumption and was re-run from stored records. The session's guess at the cause was not checked. [As text](../../tools/pictures/pictures.md#11-debugging-generated-code-without-leaving-the-sandbox) · [in the showcase](../showcase.md#debugging-generated-code-without-leaving-the-sandbox)
