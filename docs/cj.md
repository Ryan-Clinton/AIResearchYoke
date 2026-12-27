# cj: long jobs for AI agent sessions

`cj` runs long work for AI agent sessions (written for Claude Code, usable by anyone). It starts a
command under a supervisor that writes its output to a log as it comes, records how it ended, queues
what must follow it, reserves the computer's CPU, memory and exclusive devices across every project on
that computer, and raises events that wake the agent when it has something to act on.

The code is one file, `jobs/jobs.py` (Python 3.9 or later, standard library only), with a shell
wrapper `jobs/cj`. The three Claude Code hooks that tie it to sessions are in `agents/hooks/` and are
described in [hooks.md](hooks.md). `jobs/SPEC.md` is the older specification; where it and the code
differ, this guide follows the code and says so under [What SPEC.md and README.md say that the code does
not](#what-specmd-and-readmemd-say-that-the-code-does-not).

## Contents

- [The problem](#the-problem)
- [Concepts](#concepts)
- [Installation](#installation)
- [Commands](#commands)
- [Reporting progress from inside a job](#reporting-progress-from-inside-a-job)
- [Files and their formats](#files-and-their-formats)
- [How an agent is meant to use it](#how-an-agent-is-meant-to-use-it)
- [Recovery](#recovery)
- [Environment variables](#environment-variables)
- [Limits](#limits)
- [What SPEC.md and README.md say that the code does not](#what-specmd-and-readmemd-say-that-the-code-does-not)

## The problem

An agent session is a poor home for long work:

- **Sessions end.** A conversation is closed, crashes, or is replaced. A command started in the
  background of a session is often lost with it, and so is the knowledge that it was running.
- **Contexts are summarised.** After a long conversation the agent works from a summary. "The test is
  running and the search follows it" survives as a sentence, not as a fact anyone can check.
- **Agents stop when the turn ends.** An agent that starts a six-hour job and ends its turn is not woken
  when the job finishes, fails or stalls. Unless something wakes it, the work waits until the operator
  next types.
- **Several sessions share one computer.** Without a register, two projects each check free memory,
  each see the same room, and together exhaust it; two jobs take the one GPU.

`cj` answers each of these with files on disk:

- every job's state is read from its own folder, so any session (or a person at a terminal) can say
  what each job is doing at any moment, with no daemon to ask;
- what follows a job is queued at once with `--after`, so it starts by itself;
- events (done, failed, stalled, vanished, waiting for a person, a milestone, idle while the operator
  asked for work to go on) are kept until the agent acknowledges each with what it did;
- `cj watch` and `cj wait-event` turn those events into something that wakes the agent;
- one register per computer holds every project's reservations.

## Concepts

### Jobs and where they live

A **job** is one run of one command. It is identified by an ID of the form
`YYYYMMDD-HHMMSS-NAME-xxxxxx` (UTC time, the name with anything but letters, digits, `-` and `_` turned
into `-` and cut to 40 characters, and six random hex digits). Wherever a command takes `JOB`, it accepts
the full ID or a name; a name means the newest job whose cleaned name is exactly that word.

Each **project** keeps its jobs in its own **jobs folder** (`home()` in the code), chosen in this order:

1. the `JOBS_HOME` environment variable;
2. `"home"` in the project's `.claude/jobs.json` (relative to the project unless absolute);
3. `PROJECT/.jobs`.

The **project** (`project()`) is `JOBS_PROJECT`, else Claude Code's `CLAUDE_PROJECT_DIR`, else the top
of the git checkout the command runs in, else the current folder. A jobs folder inside a git checkout is
added to that checkout's `.git/info/exclude` (a worktree's own exclude file too), so logs and commands
are never committed; if that fails, `cj` says so on stderr.

Each **computer** has one **register** (`machine()`): `JOBS_MACHINE`, else, in WSL, the Windows user's
`.local/state/common-jobs` reached through `/mnt/c` (so WSL and native Windows on one PC share it), else
`$XDG_STATE_HOME/common-jobs` or `~/.local/state/common-jobs`. It holds reservations, the list of every
project's jobs folder, and which Claude Code process is which session.

### Kinds

`--kind` changes how a job is judged:

| Kind | Stall rules | Done event | Counts as work getting done | Kept after it ends |
|---|---|---|---|---|
| `finite` (default) | heartbeat, deadline, quiet | yes | yes, while running | 30 days |
| `service` (a server, a watcher) | heartbeat only | yes | no | 30 days |
| `routine` (a timer's regular run) | heartbeat, deadline, quiet | no (a failure still is; repeated failures of one routine are folded into the newest) | no | 2 days |
| `remote` (work on another computer, usually over ssh) | heartbeat, deadline, quiet | yes | yes, while running | 30 days |

"Counts as work getting done" matters for idle events (see [busy-until](#busy-until-and-standing-asks)).
A folder is never pruned while it has an event not yet acknowledged.

A command whose first word is `ssh` (any kind) is rewritten by the supervisor: the remote command is
prefixed with `export PYTHONUNBUFFERED=1` and the session's `CLAUDE_CODE_SESSION_ID`, and `-tt` is added
unless `-t` or `-tt` is already there, so that stopping the job hangs up the remote command too. A remote
command meant to outlive its connection must run under `nohup` at the far end.

### States, and how each is decided

Nothing keeps a job's state in memory. `look()` decides it each time from the files in the job's folder
(see [Files](#files-and-their-formats)): `process.json`, written only by the supervisor (the
"launcher"); `progress.json` and `heartbeat`, written by the job; the log's modification time; and the
process table.

| State | Decided by |
|---|---|
| `queued` | `process.json` says `queued` and the supervisor process is still alive |
| `running` | `process.json` says `running` and the command's process is alive (or the supervisor is alive and has not yet recorded the command's PID) |
| `waiting` | running, and `progress.json` has a `waiting` entry (the job said it is waiting for a person or another command) |
| `stalled` | running, but `stalled()` finds a reason (below) |
| `done` | an exit code was recorded and it is 0, and the job's result does not start with "failed" |
| `failed` | an exit code was recorded and it is not 0, or the job's result starts with "failed" |
| `blocked` | the supervisor recorded that it will never start: what it waits for cannot happen, or its reservation could not be written |
| `cancelled` | it was taken off the queue with `cj stop` |
| `vanished` | the records say queued or running, but the process they name is gone and no ending was recorded (a restart, a killed supervisor) |

"Alive" means more than a PID that exists. `running()` compares the PID, the process's start time
(`/proc/PID/stat` on Linux, `GetProcessTimes` on Windows) and the boot ID (`/proc/sys/kernel/random/boot_id`,
or the boot minute on Windows), so a PID reused by another process after a restart is not mistaken for
the job. A zombie counts as ended. A job recorded by the other side of a WSL and Windows pair is judged by
its supervisor's `launcher_beat` file, touched every 30 s, being under 120 s old, since neither side can
see the other's processes.

A running job is **stalled** (`stalled()`) when the first of these holds:

1. **Not responding**: a `heartbeat` file exists, it is more than 180 s old, and the job has written
   progress (or has no PID). A Python job's heartbeat is touched every 30 s by a background thread.
2. (`service` jobs stop here.)
3. **Past its deadline**: the job gave an operation a deadline with `expect()`, and that operation has
   run longer than deadline x 1.2 + 60 s, counted from when `expect()` began it. New words or new
   readings do not move the deadline.
4. **Quiet**: no output and no progress for 600 s, or for the `--quiet` minutes the job was started
   with.

A `waiting` job that gave a longest wait (`most_s` in Python) and has waited longer is flagged as a stall
too, while its state stays `waiting`.

### Events and acknowledgements

An **event** is something the agent must act on. `wake_events()` and `idle_event()` produce them, each
with an ID that stays the same until it is acknowledged:

| Event kind | Raised when | ID |
|---|---|---|
| `milestone` | the job calls `milestone()` (Python can pass `wake=False` to record one without waking) | `JOB:N` (its line number in `events.jsonl`) |
| `waiting` | the job calls `waiting()` | `JOB:N` |
| `done` | a job ends with 0; not for `routine` jobs, nor for a job started inside another job | `JOB:end` |
| `failed` | a job ends otherwise | `JOB:end` |
| `vanished` | the job's process is gone with no ending recorded; the words say `cj requeue JOB` will queue it again when its command was kept | `JOB:end` |
| `blocked` | what it was queued behind will never happen | `JOB:end` |
| `stalled` | a stall reason holds | `JOB:stall:SINCE` |
| `idle` | the session's busy-until stands and none of its work has been getting done for 120 s | `idle:SESSION:SINCE` |

`resumed` and `released` are recorded in `events.jsonl` but do not wake anyone. A `cancelled` job raises
no event.

An event stays **open** until it is acknowledged with `cj ack EVENT "what was done"`, which appends a
line to the jobs folder's `acks.jsonl` under a lock. An acknowledgement says what was done, not that it
worked: a `waiting`, `stalled` or `idle` event whose condition is still there **reopens** 30 minutes after
its first acknowledgement, then 60, 120 and so on (doubling with each acknowledgement), with the ID
`ORIGINAL:still:N`. Acknowledging a reopened ID acknowledges the original. `cj status` shows an
acknowledged event whose condition remains as "acked, not resolved".

### Sessions

Every job records the Claude Code session that started it (`session()`):

1. `CLAUDE_CODE_SESSION_ID` from the environment, which Claude Code passes to the commands it runs and
   which every job's children inherit;
2. failing that, `CLAUDE_PID` names a Claude Code process, and the register's `sessions/PID.json`
   (written by the `jobs_running.py` hook with each message, checked against the process's start time and
   boot) says which session it is;
3. failing both, none: the job is "the house's" (a person at a terminal, a timer).

A session's report, watch, acknowledgements, busy-until and Stop hook concern its own jobs and the
house's. The Stop hook and idle events consider only its own (`mine(..., strict=True)`). Another
session's jobs are counted in `cj status` ("Other sessions have N jobs going") and shown in full with
`--all`. `cj stop` and `cj requeue` refuse another session's job without `--force`. Ownership moves with
`cj handover` and `cj adopt` (below), recorded in the job's `owner.json`, since `process.json` has one writer. An agent whose session
cannot be determined (it runs under Claude Code, so `CLAUDECODE` is set, but no session is known) gets no
more than any other session, and `cj run` warns that its job will be kept as the house's. A person at a
terminal (no session, `CLAUDECODE` unset) may stop or requeue anything.

### Queues: --after

`cj run NAME --after CONDITION -- COMMAND` queues a job. The supervisor checks, every 5 s, whether it may
start. `--after` may be given more than once; every condition must hold.

| Condition | Satisfied when | Blocks the queued job when |
|---|---|---|
| `JOB` | JOB is `done` | JOB fails, vanishes, is blocked or is cancelled |
| `JOB:ended` | JOB is `done`, `failed`, `vanished`, `blocked` or `cancelled` | never |
| `JOB:released` | JOB is `done`, or has released something (`cj release` or `job.release()`) | JOB fails, vanishes, is blocked or cancelled first |
| `JOB:MILESTONE` | JOB has recorded a milestone with that name | JOB ends (even `done`) without it |

`JOB` must already exist in the same project's jobs folder: a name that matches no job blocks the queued
job at once ("no job NAME"). If JOB vanished and was requeued, the condition follows the replacement
(`replacement()` walks the chain of `replaces` records to its end), so a chain rebuilt after a restart
carries on.

### Reservations and --needs

`--needs` takes a comma-separated list:

| Need | Meaning |
|---|---|
| `cpu` | 2 threads (`CPU_DEFAULT`) |
| `cpu:N` | N threads |
| `mem:N` | N GB (decimals allowed) of the computer's Linux side's memory |
| `gpu` | the computer's one GPU, exclusive |
| a project resource | a name in the project adapter's `RESOURCES`, exclusive |

Any other word is refused. Before a queued job starts, `ready()` checks, under the register's lock:

- **Exclusive needs** (`gpu` and the adapter's resources) are not held. "Held" (`holds_now()`) means
  reserved in the register by any project, reported by the adapter's `holders()`, or claimed by a
  running, waiting or stalled job of this project (what it said it holds, and what it was started needing
  and has not released). Among queued jobs wanting the same exclusive thing, the earliest that could start
  goes first; one still waiting on its own `--after`, or on another thing that is held, does not hold up a
  later one.
- **CPU** (`cpu_room()`): no CPU job has started anywhere on the computer in the last 45 s (so the
  measure catches up); threads reserved by every project plus N fit in the computer's logical processors
  less 2 (`CPU_SPARE`); and on this system there are N cores free after counting reserved threads and busy
  CPU that nothing reserved (work started outside `cj`). Busy CPU is measured from `/proc/stat` (busy
  is everything except idle and iowait, so processes stuck in D state do not count, unlike the load
  average) or Windows' `GetSystemTimes`. In WSL the computer's core count is Windows' (asked once with
  `cmd.exe` and cached), since WSL may be given fewer. A job asking for more threads than the budget runs
  once the whole budget is free. The first look only takes a sample, so every CPU job waits at least one
  poll.
- **Memory** (`mem_room()`): no memory job has started on the computer in the last 45 s; and the Linux
  side's `MemAvailable` (sampled at most every 20 s and shared through the register), less what jobs
  reserved in the last 10 minutes (still loading, so not yet in the measure), holds N plus 2 GB. On native
  Windows, the Linux side is WSL's default distribution, read through `wsl.exe`. A job with several
  workers asks for all of them (workers x GB each).

When it may start, the supervisor writes the reservation (`held/JOB.json`) in its own name, then starts
the command. If the reservation cannot be written, the job is `blocked` rather than started. For CPU jobs
it sets `JOBS_CPUS=N` and caps the usual thread pools to N (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`,
`MKL_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `BLIS_NUM_THREADS`, `RAYON_NUM_THREADS`,
`POLARS_MAX_THREADS`) unless the caller already set them.

A reservation lives while its supervisor does: the supervisor rewrites its `beat` every 30 s, and any
reader removes a reservation whose process is gone (same system) or whose beat is over 120 s old (the
other system). It is removed when the command ends. For exclusive needs on Linux the supervisor first
waits, for up to 12 hours, until the command's whole process group has gone, so workers that outlive
their parent keep the GPU reserved. A job may give something back early with `cj release NAME` (or
`job.release("gpu")`); releasing `cpu` frees its threads. The register's lock is a folder made with
`mkdir` (atomic on Linux, on WSL's view of `C:` and on Windows), broken when older than 120 s.

CPU and memory jobs are not first come, first served: whichever queued job looks first when there is
room starts.

### busy-until and standing asks

When the operator asks for work to keep going ("keep going until they are all done"), the agent records
it:

```bash
cj busy-until 08:00 "the operator's words"      # until the next 08:00 UTC
cj busy-until 6 "the operator's words"          # for 6 hours
cj busy-until done "the operator's words"       # until ended by hand
cj busy-until off "why it ended"
```

While it stands, an **idle** event is raised whenever none of this session's own jobs is getting work
done (a `finite` or `remote` job running, or a job queued behind one that is running) for 120 s, and no
job of its own is stalled (a stall has its own event). The Stop hook then sends the agent back to work.
`cj status` also adds "Underused" notes while it stands: load under a quarter of the cores, or the GPU
under 10%.

A **standing** ask is the project's, not one session's:

```bash
cj busy-until done "the operator's words" --standing    # the project's own, shown to every session
cj busy-until off "why" --standing                      # ends the standing ask
```

`--standing` writes `busy-standing.json`, which every session of the project sees in its report (so a
new session learns of it), and, when the recording session is known and the time is not `off`, a copy as
that session's own, marked `done`. Only a session's own copy raises idle events: a session whose role is
different is shown the standing ask but is never made idle by it. A later session whose work it is takes
it on by running the same command. Note the details under [Limits](#limits): `off --standing` removes
only the standing file, and `--standing` with a clock time makes the session's own copy `done`.

### Project adapters and .claude/jobs.json

A project may have `.claude/jobs.json`:

```json
{
  "home": ".jobs",
  "adapter": "tools/jobs_adapter.py",
  "resources": ["camera", "mount"],
  "enforce": true,
  "allow_background": ["npm run dev", "./serve.sh"]
}
```

| Key | Used by | Meaning |
|---|---|---|
| `home` | `cj` | the jobs folder, relative to the project unless absolute |
| `adapter` | `cj` | a Python file, relative to the project, describing the project's own resources |
| `resources` | `cj` | the adapter's resources, used only when the adapter fails to load, so they count as held |
| `enforce` | `jobs_guard.py` | turn the guard hook on for this project ([hooks.md](hooks.md)) |
| `allow_background` | `jobs_guard.py` | command prefixes that may still run in the background outside `cj` |

The adapter module may define:

```python
RESOURCES = ["camera", "mount"]          # names a job may --needs; each one exclusive

def holders():
    """{resource: who holds it}, from the project's own view (a device's lock file, a port in use)."""
    return {"camera": "the observing script"} if camera_busy() else {}

def report_lines(held):
    """Extra lines for cj status, given {resource: holder}."""
    return [f"Camera at {camera_temperature()} C"]
```

If the adapter fails to load, `cj status` says "ADAPTER FAILED TO LOAD" and every name under `resources`
counts as held. If `holders()` raises, the adapter is "unknown" and every name in `RESOURCES` counts as
held. Not known is never taken as free.

### Kept code and scratch code

When `cj run` is called by an agent (the `CLAUDECODE` environment variable is set), `scratch_code()`
refuses a command that runs code the project does not keep:

- Python given code as text: `python -c ...` (also joined flags such as `-Ic`) or `python -` (a heredoc
  on stdin);
- a file ending `.py`, `.sh`, `.bash`, `.js`, `.mjs`, `.ts`, `.rb`, `.pl` or `.ps1` that exists and lies
  outside the project and every kept root;
- such a file inside the project or a kept root that git ignores (`.cache/` and the like).

The string after `bash -c` (or `sh`, `zsh`, `dash`) is examined too. The **kept roots**
(`KEPT_ROOTS`) are the checkout `jobs.py` lives in, plus each folder in `CJ_KEPT_ROOTS` (separated by
`:` on Linux and `;` on Windows); when `CJ_KEPT_ROOTS` is unset the default is `~/common` if that folder
exists, which is one installation's layout (see [Limits](#limits)). Set `CJ_KEPT_ROOTS` to the shared
tool checkouts your projects run scripts from.

The reason: a job's script is read again later, by the agent that started it, another session, or a
reviewer. A tracked script that reports through `jobs.job` can be; a scratch file in `/tmp` or a heredoc
cannot. In practice, telling agents not to do this did not hold; refusing did. A person at a terminal is
not checked.

## Installation

### Linux and WSL

```bash
git clone <this repository> ~/src/AIResearchYoke
mkdir -p ~/.local/bin
ln -sfn ~/src/AIResearchYoke/jobs/cj ~/.local/bin/cj     # ~/.local/bin must be on PATH
cj --version                                               # "common jobs core ..., records schema 1"
```

`jobs/cj` is a two-line bash script that follows its own link and runs `python3 jobs.py`, so the link
can live anywhere on `PATH`. Nothing else is needed: no service, no database, no packages.

Then add the hooks to Claude Code's user settings, `~/.claude/settings.json`, replacing
`/path/to/AIResearchYoke` with the checkout's absolute path:

```json
{
  "hooks": {
    "SessionStart": [
      {"hooks": [{"type": "command", "timeout": 20,
                  "command": "python3 \"/path/to/AIResearchYoke/agents/hooks/jobs_running.py\" 2>/dev/null || true"}]}
    ],
    "UserPromptSubmit": [
      {"hooks": [{"type": "command", "timeout": 20,
                  "command": "python3 \"/path/to/AIResearchYoke/agents/hooks/jobs_running.py\" 2>/dev/null || true"}]}
    ],
    "Stop": [
      {"hooks": [{"type": "command", "timeout": 20,
                  "command": "python3 \"/path/to/AIResearchYoke/agents/hooks/jobs_keepgoing.py\" 2>/dev/null || true"}]}
    ],
    "PreToolUse": [
      {"matcher": "Bash|PowerShell",
       "hooks": [{"type": "command", "timeout": 10,
                  "command": "python3 \"/path/to/AIResearchYoke/agents/hooks/jobs_guard.py\""}]}
    ]
  }
}
```

Merge these into any hooks you already have rather than replacing them. The guard's command must not end
in `|| true` or send stderr away: its refusal is exit code 2 with the reason on stderr. The hooks find
`jobs.py` at `../../jobs` from their own folder, so keep the repository's layout. [hooks.md](hooks.md)
describes each hook.

Optionally, in each project:

- `.claude/jobs.json` for an adapter, a different jobs folder, or the guard;
- `CJ_KEPT_ROOTS` in the environment Claude Code runs in, naming shared tool checkouts.

### Native Windows

`cj` runs on native Windows with Windows' own Python (`python` on `PATH`). There is no `cj` shell
wrapper for Windows in the repository; make `cj.cmd` in a folder on the user `PATH`:

```bat
@echo off
python "C:\path\to\AIResearchYoke\jobs\jobs.py" %*
```

The checkout may be a native one, or a WSL checkout reached as `\\wsl.localhost\DISTRO\path\...`. The
hooks go in `%USERPROFILE%\.claude\settings.json`, with `python` and forward slashes:

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "timeout": 20,
      "command": "python \"C:/path/to/AIResearchYoke/agents/hooks/jobs_running.py\""}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "timeout": 20,
      "command": "python \"C:/path/to/AIResearchYoke/agents/hooks/jobs_running.py\""}]}],
    "Stop": [{"hooks": [{"type": "command", "timeout": 20,
      "command": "python \"C:/path/to/AIResearchYoke/agents/hooks/jobs_keepgoing.py\""}]}],
    "PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "timeout": 10,
      "command": "python \"C:/path/to/AIResearchYoke/agents/hooks/jobs_guard.py\""}]}]
  }
}
```

Forward slashes matter: Claude Code on Windows runs hook commands through Git Bash, which turns a UNC
path's leading `\\` inside double quotes into one backslash. Windows' Python reads
`//wsl.localhost/DISTRO/...` as the same UNC path.

On Windows, `cj` starts its supervisor detached with no console window, puts each command and everything
it starts in a Windows job object named `Local\cj-job-JOB` (closed, and so ended, when the supervisor
ends, and terminated by `cj stop`), and writes `argv.json` with the user folder's ordinary permissions
(no tighter ACL).

### WSL and Windows on one PC

With no `JOBS_MACHINE` set, WSL finds the Windows user's folder once (`cmd.exe /c echo %USERPROFILE%`
then `wslpath`), caches it in `~/.local/state/common-jobs-windows-home`, and uses
`/mnt/c/Users/NAME/.local/state/common-jobs` as the register, which is the register native Windows uses
by default. Both sides then see each other's reservations and projects: a jobs folder recorded by the
other side is reached through `/mnt/c` (from WSL) or `//wsl.localhost/DISTRO` (from Windows, the
distribution names read from the registry). If you set `JOBS_MACHINE`, set it to the same folder on both
sides, or each gets its own register and they no longer share the cores.

## Commands

`cj` accepts subcommand words, which it rewrites to the long options its parser takes (`cj watch` is
`cj --watch`; both forms work). Every option below was checked against `jobs.py`'s argument parsers.

| Command | Does |
|---|---|
| `cj run NAME [options] -- COMMAND ...` | start or queue a job |
| `cj status [--all] [--json]` | the progress report |
| `cj tail JOB [N]` | the last N lines of a job's log (default 20) |
| `cj watch [--all]` | one line per new event, forever (for a Monitor) |
| `cj wait JOB` | block until the job has ended |
| `cj wait-event` | block until an event needs this session, print it, exit |
| `cj ack EVENT WORDS` | record what was done about an event (`all` for every open one) |
| `cj busy-until TIME WORDS [--standing]` | the operator asked for work until TIME (`HH:MM` UTC, hours, `done` or `off`) |
| `cj stop JOB [--force]` | stop a job, or take it off the queue |
| `cj requeue JOB [--force]` | queue a job again with its original command, conditions and needs |
| `cj close [--json]` | what this session still holds or has left behind; exit 1 while anything is left |
| `cj handover JOB\|all` | give this session's jobs up for the session taking over; nothing is stopped |
| `cj adopt JOB\|all [--from SESSION] [--force]` | take over handed-over jobs and other sessions' ended ones; `--from` only what SESSION handed over |
| `cj state JOB` | one job's state and last line, as JSON |
| `cj host [--json]` | every project's jobs on this computer, and what is reserved |
| `cj --version` | the core revision and record schema |

### cj run

```text
cj run NAME [--after JOB[:ended|:released|:MILESTONE]]... [--needs LIST] [--kind finite|service|routine|remote]
            [--why WORDS] [--quiet MINUTES] [--wait] -- COMMAND ...
```

| Option | Meaning |
|---|---|
| `NAME` | the job's name (cleaned and cut to 40 characters for its ID) |
| `--after` | a condition to wait for; repeat for several (see [Queues](#queues---after)) |
| `--needs` | comma-separated: `cpu`, `cpu:N`, `mem:N`, `gpu`, the adapter's resources |
| `--kind` | `finite` (default), `service`, `routine`, `remote` |
| `--why` | what it is for, in the operator's words; kept in `process.json` |
| `--quiet MINUTES` | how long the job may go without output or progress before it counts as stalled (default 10) |
| `--wait` | run in the foreground: output also goes to the terminal, signals are passed on to the command's process group, and `cj` exits with the command's exit code |

Without `--wait`, `cj run` starts a detached supervisor (`jobs.py _supervise ...`, a new session on
POSIX), waits up to 5 s for its `process.json`, and prints the job ID, its state and its log path:

```bash
$ cj run tests -- python -m pytest -q
20261223-101500-tests-3fa2c1 running  log: /path/to/project/.jobs/20261223-101500-tests-3fa2c1/log.txt
$ cj run search --after tests --needs cpu:8,mem:6 --why "search once the tests pass" -- python tools/search.py
20261223-101502-search-9b04de queued  log: ...
```

Write commands so that their output reaches `cj`'s log. Redirecting a job's output to a file or through a
filter (`> out.txt`, `| tail`) leaves the log empty and the job looks stalled; `2>&1` is fine. Read it with
`cj tail`.

### cj status

```bash
cj status            # this session's jobs and the house's
cj status --all      # every session's
cj status --json     # {"ok": true, "command": "jobs", "data": {...}}
```

The text report has, in order: open events ("Needs the agent", each with its ID in brackets); events
acknowledged but not resolved; running and stalled jobs; waiting and blocked jobs (blocked ones for 24
hours); queued jobs with what they wait for; jobs finished in the last 12 hours (not routine successes);
the computer (load, threads reserved, memory, disk, GPU through `nvidia-smi` if present); the adapter's
lines or what is held; the busy-until; "NOTHING ARMED" if the session has jobs going and no waiter; any
"Underused" notes; and a count of other sessions' jobs. Times are shown in UTC ("UT").

### cj tail, cj state

```bash
cj tail search 50                  # the last 50 lines
cj state search                    # {"phase": "running", "last_line": "..."}
```

`cj state` prints `{"phase": "unknown", "last_line": null}` for a job it cannot find, which makes it
usable from scripts and from a remote computer over ssh.

### cj watch, cj wait, cj wait-event

```bash
cj watch                # prints each new event once, checks every 15 s, never exits on its own
cj wait search          # checks every 5 s; prints "search done: ..." and exits 0 only for done
cj wait-event           # checks every 10 s; prints every open event and exits (at once if one is open)
```

Each of these writes a **waiter** record (`waiters/SESSION-PID.json`, refreshed every 10 s and removed on
exit) so the Stop hook and the report know the session has something armed to wake it. If `jobs.py`
changes while `cj watch` or `cj wait-event` is running, on Linux it re-executes itself on the new code;
on Windows it prints a line asking to be started again and exits.

### cj ack

```bash
cj ack 20261223-101500-tests-3fa2c1:end "tests failed on the new fixture; fixed it and requeued"
cj ack all "read them all; nothing to do"
```

Only an event open for this session can be acknowledged (`--all` does not change that: an
acknowledgement is always the session's own). Words are required.

### cj busy-until

See [busy-until and standing asks](#busy-until-and-standing-asks). `HH:MM` is UTC and means the next
such time; a plain number means hours from now.

### cj stop

```bash
cj stop search            # this session's or the house's job
cj stop search --force    # another session's, on the operator's say
```

- A queued job: its supervisor is sent SIGTERM (on Windows, terminated) and the job is marked
  `cancelled`.
- A vanished job that was queued: marked `cancelled`.
- A running, waiting or stalled job: SIGTERM to the command's whole process group on POSIX (the command
  leads its own session, so a pool's workers end with it), or the Windows job object is terminated
  (falling back to `taskkill /T /F`). The supervisor then records the exit code, so a stopped job usually
  ends `failed` and raises its end event.

### cj requeue

```bash
cj requeue search
```

Starts a new job with the old one's name, full command (from `argv.json`), `--after`, `--needs`,
`--kind`, `--why`, working folder and `--quiet`, recording `replaces` so that jobs queued behind the old
one follow the new one. It works on any job whose command was kept, not only vanished ones. It is never
done automatically: a command that drives hardware keeps its own protections, and starting it again is a
decision.

### cj close, cj handover, cj adopt

```bash
cj close                # before calling a session tidy, or handing it over
cj handover all         # the session giving the work up
cj adopt all --from SESSION   # the session taking it on: only what SESSION handed over
```

`cj close` lists, for this session: its jobs still going or queued; its open events; its own busy-until
commitment; jobs handed over and not yet adopted; other sessions' ended jobs whose events nobody answered
(blocked ones of any age included, which `cj status` stops showing after a day); and the project's
uncommitted files (`git status --porcelain`). It exits 0 only when the list is empty. A tidy-up or a
handover is finished when each item is done or has a named owner. It exists because tidy-ups were built
from the conversation and the docs rather than from what was still there: on 26 December 2026 a session
handed a telescope over and reported itself tidy while the mount's services were still its own, so when
a driver hung the taker could not restart it.

`cj handover` writes `owner.json` with no session and `handed: true`: the job keeps running and its
events become anyone's until adopted. It covers only what the session holds at that moment. `cj adopt`
takes a handed-over job, or another session's ended job (nothing runs, only its events wait), without
`--force`; another session's job still going needs `--force`, the operator's say, as `cj stop` does.
`cj handover all` prints the `cj adopt all --from SESSION` line for the session taking over. With `--from`,
`adopt all` takes only the jobs that session handed over. Without it, `adopt all` also takes every other
session's handed-over and ended jobs. On 27 December 2026 two sessions of one project resumed at once,
and each took the other's.

### cj host

```bash
$ cj host
project-a: 1 running, 3 queued (cell-7)
project-b: 2 running (fit, scrape)
Reserved: gpu by project-b's job fit (linux)
CPU: 14 of 30 threads reserved (project-a cell-7 8 on linux; project-b fit 6 on windows)
```

Every jobs folder that `cj run` has been used for on this computer is recorded in the register's
`homes/`; `cj host` reads each and counts its running, waiting, stalled, queued and blocked jobs.
`cj status --host` is the same.

## Reporting progress from inside a job

A job that reports progress lets the report say more than "running", lets deadlines catch a hang, and
lets other jobs queue behind its milestones.

### Python

Put the repository's `jobs/` folder on `sys.path`, then:

```python
import jobs

with jobs.job("stack", steps=["measure", "register", "stack"]) as job:
    job.step(1, "measuring 200 frames")
    job.expect(600, "measuring 200 frames")       # this operation should take at most 600 s
    for i in range(200):
        job.reading(f"frame {i + 1} of 200")      # progress, only when it changes
    job.milestone("measured", name="measured")    # wakes the agent; --after stack:measured starts now
    job.waiting("needs the operator's OK to overwrite", ask="reply in chat", most_s=3600)
    # ... later, when it may go on:
    job.resumed("the operator said yes")
    job.release("gpu")                            # let a queued job have the GPU now
    job.result("200 frames stacked")              # the one-line answer kept for the end
```

| Call | Does |
|---|---|
| `jobs.job(name, steps=None, expect_s=None, kind="finite", lazy_s=None)` | this process's job: a context manager. Inside `cj run`, it adopts the job `cj` started (when this process is the supervisor's direct child); otherwise it creates and keeps its own job record. `expect_s` gives an expected end time; `lazy_s` keeps no record until the job has run that long |
| `job.step(k, text="")` | step k (1 is the first) of the steps given |
| `job.expect(seconds, operation)` | the current operation and its deadline (see [stalled](#states-and-how-each-is-decided)) |
| `job.reading(text)` | a measurement; counts as progress only when it changes |
| `job.note(words)` | the current operation's description, keeping its deadline |
| `job.say(line)` | print a line to the log |
| `job.milestone(words, name=None, wake=True)` | an event; `name` is what `--after JOB:NAME` matches |
| `job.waiting(why, ask=None, holds=(), most_s=None)` | waiting for a person or a command; wakes the agent; `holds` lists resources kept meanwhile; past `most_s` it counts as a stall |
| `job.resumed(words="")` | the wait is over |
| `job.release(*what)` | give back resources, in the register too (`"cpu"` frees the threads) |
| `job.result(words)` | the job's answer in one line |
| `jobs.run_as(name, work, lazy_s=60)` | run `work()` as a job kept only if it lasts a minute or more |
| `jobs.current()` | the open job, or an object on which every call does nothing, for code deep in a script |

On leaving the `with` block the job records its end: success, `SystemExit` with 0 or `None`, gives
`done`; `SystemExit` with a string gives `failed: STRING`; `KeyboardInterrupt` gives exit 130; any other
exception gives `failed:` and its last line. No method raises: a record lost is never the work's failure.

A Python job run outside `cj run` keeps its own record (`"own": true` in `process.json`) and is judged
by its own process. A job started inside another job records it as `parent`, and its success does not
wake the agent.

### Any language

Inside a command started by `cj run`, the same words are subcommands of `cj`. They find the job through
`JOBS_JOB` and `JOBS_HOME`, which the supervisor sets, and refuse ("not inside a job") elsewhere:

```bash
cj step 2 "registering" --of 4
cj expect 600 "registering 200 frames"
cj reading "frame 50 of 200"
cj milestone "registered" --name registered
cj waiting "needs the operator's OK" --ask "reply in chat" --holds camera,mount
cj resumed "OK given"
cj release gpu
cj result "200 frames stacked"
cj heartbeat
```

`cj waiting` has no equivalent of Python's `most_s`. See [Limits](#limits) about heartbeats from shell
scripts.

## Files and their formats

### A job's folder: `JOBS_HOME/JOB/`

| File | Written by | Contents |
|---|---|---|
| `process.json` | the supervisor only (or an own Python job) | `id`, `name`, `kind`, `own`, `command` (redacted), `host`, `system` (`linux` or `windows`), `boot`, `supervisor`, `supervisor_start`, `parent`, `after`, `needs`, `why`, `pid`, `pid_start`, `queued`, `started`, `phase` (`queued`, `running`, `exited`, `blocked`, `cancelled`), `exit_code`, `ended`, `blocked` (the reason), `log`, `session`, `cwd`, `replaces`, `schema`, `core`, `project` |
| `owner.json` | `cj handover` or `cj adopt` | `session` (null when handed over), `handed`, `by`, `at`: overrides `process.json`'s `session` |
| `progress.json` | the job | `name`, `kind`, `steps`, `step`, `of`, `text`, `operation`, `deadline_s`, `operation_since`, `waiting` (`why`, `ask`, `since`, `most_s`), `holds`, `released`, `reading`, `result`, `last_progress`, `last_output`, `started`, `expect_end` |
| `heartbeat` | the job | empty; its modification time is the heartbeat |
| `events.jsonl` | the job | one JSON object a line: `id`, `job`, `kind` (`milestone`, `waiting`, `resumed`, `released`), `words`, `wake`, `at`, and `name`, `ask`, `holds` or `released` as they apply |
| `log.txt` | the supervisor | the command's stdout and stderr as they came; capped at 20 MB (2 MB when the disk has under 5 GB free) by keeping the newer half |
| `argv.json` | the supervisor | `{"argv": [...]}`, the full command for `cj requeue`; mode 0600 on POSIX |
| `quiet.json` | `cj run --quiet` | `{"seconds": N}` |
| `launcher_beat` | the supervisor | touched every 30 s while the command runs |

Every JSON record is written whole (to `NAME.part`, then renamed; on Windows the rename is retried for up
to 5 s while a reader has the file open). Times are Unix seconds. `command` in `process.json` is
redacted (`redact()`): bot tokens, `--token`/`--key`/`--password`-style options, `KEY=value`
assignments in capitals, `token = ...` and URL query strings become `***`. The unredacted command is only
in `argv.json`.

### The jobs folder itself

| File | Contents |
|---|---|
| `acks.jsonl` (and `acks.jsonl.lock`) | one acknowledgement a line: `event`, `words`, `at`, `session` |
| `busy-SESSION.json`, `busy-owner.json`, `busy-standing.json` | busy-until records: `until`, `done`, `why`, `set`, `session` |
| `stops-SESSION.json` | the Stop hook's count of sends ([hooks.md](hooks.md)) |
| `waiters/SESSION-PID.json` | waiters armed by `cj watch`, `cj wait`, `cj wait-event` |

Finished job folders are pruned when `cj run` is next used: after 30 days (`routine`: 2), never while
queued or live, and never while one of their events is open.

### The register: `machine()`

| Path | Contents |
|---|---|
| `held/JOB.json` | a reservation: `register` (protocol version 1), `job`, `name`, `project`, `resources`, `cpus`, `mem`, `system`, `host`, `pid`, `pid_start`, `boot`, `session`, `at`, `beat` |
| `lock.d/` | the register's lock |
| `homes/PROJECT-HASH` | the path of a project's jobs folder |
| `sessions/PID.json` | which session a Claude Code process is: `session`, `start`, `boot`, `at` |
| `cpu_last_start`, `mem_last_start` | touched when a CPU or memory job starts (the 45 s stagger) |
| `mem_sample.json` | the last memory sample, shared for 20 s |
| `research/` | not `cj`'s: the research engine's model-call ledger lives here by default ([guides/multi-project.md](guides/multi-project.md)) |

In WSL, two caches sit beside it in `~/.local/state/`: `common-jobs-windows-home` and
`common-jobs-windows-cores`.

## How an agent is meant to use it

1. **Anything longer than about a minute runs as a job**: `cj run NAME -- COMMAND`, from a script the
   project tracks.
2. **Queue what follows at once**: as soon as the next step is known, `cj run NEXT --after NAME -- ...`,
   so it starts by itself even if the session has ended.
3. **Arm something to wake the session before ending the turn.** In Claude Code, either keep a Monitor
   running on `cj watch` (each line it prints becomes a notification), or start `cj wait-event` as a
   background command (its exit wakes the session). Never end a turn with work running and nothing armed:
   the Stop hook checks for a waiter and sends the agent back if there is none, and `cj status` says
   "NOTHING ARMED".
4. **Act on each event, then acknowledge it** with what was done: `cj ack EVENT "requeued after fixing
   the path"`. An acknowledgement that did not fix a waiting, stalled or idle condition reopens.
5. **Answer "how is it going?" from `cj status`**, never "I can't tell until it finishes". The
   `jobs_running.py` hook puts the session's jobs and open events in front of the agent with every
   message anyway.
6. **When the operator asks for work to go on, record it** with `cj busy-until`, in their words; for a
   project's ongoing work, with `--standing`.
7. **Reserve what a job uses** (`--needs cpu:N,mem:N`), so sessions in other projects do not start
   work into a full machine.
8. **Leave other sessions' jobs alone.** `--force` is for when the operator says so.

## Recovery

| Situation | What to do |
|---|---|
| A job **vanished** (its event says so, typically after a reboot or WSL shutdown) | `cj requeue JOB`; jobs queued behind it with `--after` follow the replacement |
| A queued job's supervisor died | it shows as vanished; `cj stop JOB` marks it cancelled, or `cj requeue JOB` |
| A job is **stalled** | `cj tail JOB`; if it is really hung, `cj stop JOB` and `cj requeue JOB`; if it is legitimately quiet, start it next time with `--quiet MINUTES`, or report progress |
| A job is **blocked** | read why in `cj status`; fix the cause and start it again (`cj requeue` keeps the same `--after`, so change the condition with a fresh `cj run` if the condition was the problem) |
| Workers outlive a stopped command | on POSIX `cj stop` signals the whole process group, and a GPU reservation stands until the group has gone (up to 12 hours); on Windows the job object ends every process in it |
| The register's lock is left by a dead process | it is broken automatically after 120 s |
| A reservation is left by a dead supervisor | readers remove it when its process is gone or its beat is over 120 s old |
| An event will not go away | it is a `waiting`, `stalled` or `idle` condition still there: resolve the condition, not just the event |

## Environment variables

| Variable | Read or set | Meaning |
|---|---|---|
| `JOBS_HOME` | read; set for jobs | the jobs folder |
| `JOBS_PROJECT` | read; set for jobs | the project folder |
| `JOBS_MACHINE` | read | the register folder |
| `XDG_STATE_HOME` | read | where the default register goes outside WSL |
| `CJ_KEPT_ROOTS` | read | extra folders whose scripts count as kept code |
| `CLAUDE_CODE_SESSION_ID` | read | the session a job belongs to |
| `CLAUDE_PID` | read | a Claude Code process, used to find the session when the ID is not passed |
| `CLAUDECODE` | read | set by Claude Code; turns on the scratch-code check and the unknown-session warning |
| `CLAUDE_PROJECT_DIR` | read | Claude Code's project folder |
| `JOBS_JOB`, `JOBS_ADOPT` | set for jobs | the job a process belongs to, and the supervisor's PID so a Python child adopts it |
| `JOBS_CPUS` and the thread variables | set for CPU jobs | the threads reserved |
| `PYTHONUNBUFFERED` | set for jobs | `1`, so Python output reaches the log as it comes |

## Limits

- **One computer.** There is no view across computers; each reports its own. A job on another
  computer is run as a `remote` job over ssh, and can report back with `cj state` run over ssh.
- **One project per queue.** `--after` finds jobs only in the same project's jobs folder.
- **Names.** A name with characters other than letters, digits, `-` and `_`, or longer than 40
  characters, is found only by its cleaned form or full ID.
- **Times are UTC.** `busy-until HH:MM` means the next HH:MM UTC, and the report shows UTC.
- **Shell scripts and heartbeats.** The first in-job `cj` word creates a `heartbeat` file, but each `cj`
  word is a short-lived process, so nothing touches it afterwards unless the script does. Once
  `progress.json` exists, a heartbeat older than 180 s makes the job "not responding" (stalled). A
  shell script that reports progress should call `cj heartbeat` at least every three minutes, or report
  more often. Python jobs have a background thread for this.
- **Python adoption.** `jobs.job()` adopts the `cj run` job only when the Python process is the
  supervisor's direct child. Under a wrapper shell that forks, it creates a second job record (with the
  first as its parent) instead.
- **CPU and memory reservations need Linux's `/proc` or Windows.** On systems without `/proc/stat` and
  `/proc/meminfo` (macOS, for example), a job with `cpu` or `mem:N` waits for ever ("measuring the CPU").
  On native Windows, `mem:N` reads WSL's memory through `wsl.exe` and never starts if WSL is absent.
  `mem:N` measures the Linux side only.
- **The WSL and Windows pairing assumes one layout**: the register under the Windows user's
  `.local/state/common-jobs`, found with `cmd.exe` and cached; the core count asked of Windows and
  cached (delete the caches in `~/.local/state/` if either changes); the other side's jobs folders reached
  through `/mnt/DRIVE` and `//wsl.localhost/DISTRO`.
- **The kept-code default** is `~/common`, one installation's shared checkout. Set `CJ_KEPT_ROOTS` for
  your own. The check sees only script files that exist with the listed suffixes, `python -c` and
  `python -`; `python -m module` and other interpreters' inline code are not examined.
- **Reservations of CPU and memory end with the command**, not its process group; only exclusive
  needs wait for the group (on Linux, up to 12 hours).
- **First come, first served** applies to exclusive needs only.
- **Polling.** The queue looks every 5 s, `cj watch` every 15 s, `cj wait-event` every 10 s. Waking is
  not instant.
- **busy-until details.** `cj busy-until off WORDS --standing` removes only the project's standing file;
  the session's own copy (written when it took the ask, marked `done`) stays until `cj busy-until off
  WORDS` without `--standing`. `--standing` with a clock time writes the standing file with that time but
  the session's own copy as `done`.
- **The Stop hook's limit** is three sends in one chain of continuations ([hooks.md](hooks.md)).
- **Windows**: `argv.json` has the user folder's permissions only; a supervisor is ended with
  TerminateProcess, so a queued job's own cancel handler never runs (`cj stop` marks it cancelled
  itself).
- **Wording left from its first project.** `cj run`'s warning about an unknown session begins "ty bg:",
  and some report lines suggest `cj --wait-event`, `cj --watch` and `cj --busy-until off`, the long
  forms, which still work.
- **Servers** without this checkout: copy `jobs/jobs.py` with the application if a server job needs it.

## What SPEC.md and README.md say that the code does not

- **The Stop hook's limit.** SPEC.md, README.md and `agents/README.md` say "at most three sends in 15
  minutes". The code counts sends only while Claude Code reports `stop_hook_active` (the agent is
  stopping again straight after being sent back) and the last send was under 15 minutes ago; any other
  stop starts the count again. It is three sends in a row, not three in any 15-minute window.
- **Reservations and process groups.** SPEC.md says a reservation lasts while the workload's process
  group does. Only exclusive needs (`gpu`, adapter resources) wait for the group; `cpu` and `mem`
  reservations end when the command exits.
- **The core revision.** SPEC.md says a fix lands with `CORE` raised. `CORE` is `2026-12-05.1`, while
  memory reservations, Windows job objects and other fixes dated after it are in the code.
- **SPEC.md's table is dated 26 November 2026** and does not mention `--needs mem:N`, `--quiet`, Windows
  job objects, or `--standing`, all of which the code has (README.md covers most of them).
- **"All are quiet in a project with no jobs yet"** (README.md, about the hooks). `jobs_running.py` still
  prints its "record it with cj busy-until" reminder when a message asks for work to go on, and records
  the session, in a project with no jobs folder. The guard depends on `.claude/jobs.json`, not on jobs.
- **`cj run` refuses scratch code** (README.md) only when run under Claude Code (`CLAUDECODE` set).
- **README.md's line `cj tail NAME 20 | cj stop NAME | cj requeue NAME | cj state NAME   # another
  session's: --force`**: only `stop` and `requeue` take `--force`; `tail` and `state` read any job.
- **README.md's "`--standing` ... until `cj busy-until off WORDS --standing`"**: see the busy-until
  item under [Limits](#limits).
- **`cj --help`'s summary** omits `cj host`, `cj wait`, `cj wait-event`, `--quiet`, `mem:N` and the
  in-job words; this guide lists them.

## In practice

Terminal-style reconstructions of real exchanges, redrawn word for word from the saved sessions; [the showcase](showcase.md) has all fifteen, by capability.

<img src="img/conversations/a-long-run-recovers.png" alt="Recovery for real: a long experiment lost, a reboot, and a resume that worked" width="640">

**Recovery for real: a long experiment lost, a reboot, and a resume that worked.** An 11-hour run fails at its judging step; the session saves answers before judging; a reboot takes the stream; the hub asks it to resume; a mistaken stop of another job leaves a stale lock that stops it once more, and it resumes from 342 of 462 saved units. **Outcome:** resumed at 342 of 462 units after a stale lock stopped it; finished 180 of 180. **Verified by:** Commit 6cf5948 (answers kept a batch at a time, after the reboot lost the stream at 24 of 282 units). Job 20261215-004242-x0017-stream logged 'resuming with 342 units already answered' and reached 180 of 180 winter units (282 + 180 = 462). **Limits:** The first two attempts did not survive; the third did. The run ended 'no more comets before their report'. [As text](../tools/pictures/pictures.md#6-recovery-for-real-a-long-experiment-lost-a-reboot-and-a-resume-that-worked) · [in the showcase](showcase.md#recovery-for-real-a-long-experiment-lost-a-reboot-and-a-resume-that-worked)
