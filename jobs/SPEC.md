# Common Jobs: what it is for, and the state of each part

The original specification (26 November 2026), kept as the design record. Some of it has since changed: [docs/cj.md](../docs/cj.md) describes the code as it is, and lists where this page and the code differ.

The authoritative description of `common/jobs` (`cj`). Its reasons, and the incidents behind
them, are in telescopeyoke's `docs/job-reporting-spec.md`, where it began.

## What it must do

1. Say at any moment what each long job is doing, from its own records: never "I can't tell
   until it finishes".
2. Wake the agent only when it must act (a job done, failed, waiting for someone, stalled,
   vanished, blocked; a milestone; no work getting done while the person asked for work), and
   keep each such event open until the agent records what it did.
3. Start what follows by itself (`--after`), and never let two jobs take one exclusive thing.
4. Keep each session's work its own, and every computer's resources visible to all.
5. Work for any project in any language, on Linux, WSL and Windows, without a server.
6. Never loosen a project's own protections: a queued command keeps every check of its own.

## Who owns what

| Scope | Holds | Where |
|---|---|---|
| A job | its process record (the launcher's), progress, heartbeat, events, log, full command | the project's jobs folder, `ID/` |
| A session | its jobs, its acks, its busy-until, its Stop hook | records carry `session` |
| A project | its jobs folder, its adapter's resources (`.claude/jobs.json`) | `PROJECT/.jobs` by default |
| A computer | the reservations of exclusive things, every project's jobs folder seen, which session each Claude Code process is | `machine()`: `JOBS_MACHINE`; in WSL the Windows user's `.local/state/common-jobs` through `/mnt/c`, so WSL and native Windows share one; elsewhere `~/.local/state/common-jobs` |

Common owns the lifecycle, the reporting and the reservation of resources. Each project keeps
its own decisions about what to run, and its own safety checks.

## State of each part (26 November 2026)

| Part | State |
|---|---|
| Launcher, records, single writers, log caps, redaction | Built; used in telescopeyoke since 24 Nov |
| Progress from Python (`jobs.job`, `run_as`) | Built |
| Progress from any language (`cj step / expect / reading / milestone / waiting / resumed / release / result / heartbeat`, inside `cj run`) | Built; tried from a shell script |
| Events, canonical IDs, acks (locked), reopening, acked-not-resolved | Built |
| Stall: operation deadline, inactivity, heartbeat | Built |
| Queue: `--after`, `:ended`, `:released`, `:MILESTONE`; a cancelled job blocks what waits on it | Built; tried |
| Exclusive resources reserved per computer, under one computer-wide lock, seen by every project | Built; tried with two projects and one GPU |
| The reservation made before the job starts; if it cannot be kept, the job is blocked, not started | Built |
| `cj release` / `job.release()` frees the reservation itself, and what the job was started needing | Built; tried (a released GPU let another project's job start at once) |
| A reservation lasts while the workload's process group does (workers that outlive the command, POSIX) | Built; tried. On Windows the command and its workers share a job object, which cj stop ends and which ends with the launcher |
| The reservation protocol (version 1), the same in telescopeyoke's copy: one register, mkdir lock, liveness by process on the same system and by heartbeat from the other | Built; telescopeyoke's reservations seen in common's register. WSL and native Windows on one register: built, not yet run on the PC |
| CPU shared across projects and both systems: threads reserved per job (`--needs cpu:N`) in the register against the computer's cores less 2; busy CPU measured from /proc/stat and GetSystemTimes, not the load average; the job's threads capped to N; cpu starts 45 s apart | Built 26 Nov; tried in WSL and Windows on a register of their own (the budget, another system's reservation, a dead one, the measure, the cap, the stagger, the release) |
| A project's adapter: its own resources; a failing adapter counts its resources as held (unknown) | Built |
| Session ownership: reports, watch, acks, busy-until, Stop hook; stop and requeue refused for another session's job without `--force` | Built; tried |
| Session when a command lacks `CLAUDE_CODE_SESSION_ID`: the hook records each Claude Code process's session with its start time and boot (Linux and Windows ancestors), found again by `CLAUDE_PID` | Built; Windows not yet run |
| An agent whose session is not known gets no more than any other session (stop and requeue need `--force`); an ack is always the session's own, `--all` or not | Built; tried |
| Adapter health in the report: not configured, loaded, failed to load, unknown (its resources count as held) | Built |
| `cj status --host`: every project's jobs on this computer, and what is reserved | Built. WSL's and native Windows' projects are seen from both since 26 Nov: a jobs folder recorded by the other system is reached through /mnt/c or //wsl.localhost/DISTRO, and its jobs are judged alive by their launcher's beat (`launcher_beat`, every 30 s), since neither system sees the other's processes; records name their `system`. Run on the PC 26 Nov (SignalSearchYoke's Windows jobs in WSL's report, a WSL job in Windows') |
| Records carry schema, core revision, project and host; readers accept older records | Built |
| Restart: `cj requeue`, replacements followed in a chain | Built |
| Waiters: `cj wait JOB`, `cj wait-event` (its exit wakes a session); the Stop hook sends a session back when it has jobs going and no waiter of its own beating; `busy-until done`; `--standing`, the project's own commitment, held for every session of it when the session has none in force | Built 24 Nov after telescopeyoke's incident (a session idle three hours after its job ended); tried. `--standing` added 7 Dec after SignalSearchYoke's (9.5 hours idle on a question, with no busy-until recorded); tried on a scratch jobs folder |
| Git: any jobs folder inside a checkout (a worktree too) added to its exclude; a failure said | Built |
| Hooks: report with each message, Stop hook (at most three sends in 15 min), guard (opt-in: `"enforce": true`) | Built; the guard is off unless a project asks. Registered so its refusal (exit 2) and reason reach Claude Code; an older registration that swallowed them is replaced |
| Installer: hooks and `cj` on Linux and WSL; `cj.cmd`, the hooks and the user PATH in native Windows' Claude Code, with `--check` running cj from Windows (Python found, the WSL checkout readable) | Built; `cj run` and `cj status` run from Windows 26 Nov (SignalSearchYoke). A record replaced while a reader had it open failed on Windows and left a job shown queued; the write now tries again for up to 5 s |
| `argv.json` private on Linux (0600) | Built; on Windows it has the user folder's own permissions, no tighter ACL |
| WSL and native Windows sharing one GPU | Built (above), not yet run: one register on C:, each system judging its own processes and the other's by heartbeat |
| Across computers (`--all-hosts`) | Not built: each computer reports its own; SSH jobs report back through `cj state` |
| claude-link | Not used: sessions are told of jobs through the hooks; claude-link stays for messages between sessions |
| Telegram | Not used: a project that wants a phone alert for a failure sends it itself (`scripts/telegram.py`) |
| Servers (no common checkout) | Not covered: copy `jobs/jobs.py` with the app if a server job needs it, naming its `CORE` |

## The telescope project's copy

The telescope-control project this came from is public and keeps its own copy, with its telescope parts
(camera, mount, keeper). This is the authoritative generic core: a fix lands here first, with `CORE` raised,
and is carried to that copy, which names the core revision it carries.
