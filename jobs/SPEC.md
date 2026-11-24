# Common Jobs: what it is for, and the state of each part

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
| A computer | the reservations of exclusive things, every project, every project's jobs folder seen, which session each Claude Code process is | `machine()`: `~/.local/state/common-jobs` (`JOBS_MACHINE`) |

Common owns the lifecycle, the reporting and the reservation of resources. Each project keeps
its own decisions about what to run, and its own safety checks.

## State of each part (24 November 2026)

| Part | State |
|---|---|
| Launcher, records, single writers, log caps, redaction | Built; used in telescopeyoke since 24 Nov |
| Progress from Python (`jobs.job`, `run_as`) | Built |
| Progress from any language (`cj step / expect / reading / milestone / waiting / resumed / release / result / heartbeat`, inside `cj run`) | Built; tried from a shell script |
| Events, canonical IDs, acks (locked), reopening, acked-not-resolved | Built |
| Stall: operation deadline, inactivity, heartbeat | Built |
| Queue: `--after`, `:ended`, `:released`, `:MILESTONE`; a cancelled job blocks what waits on it | Built; tried |
| Exclusive resources reserved per computer, under one computer-wide lock, seen by every project | Built; tried with two projects and one GPU |
| A project's adapter: its own resources; a failing adapter counts its resources as held (unknown) | Built |
| Session ownership: reports, watch, acks, busy-until, Stop hook; stop and requeue refused for another session's job without `--force` | Built; tried |
| Session when a command lacks `CLAUDE_CODE_SESSION_ID`: the hook records each Claude Code process's session, found again by `CLAUDE_PID` | Built; not yet needed on a real run |
| `cj status --host`: every project's jobs on this computer, and what is reserved | Built |
| Records carry schema, core revision, project and host; readers accept older records | Built |
| Restart: `cj requeue`, replacements followed in a chain | Built |
| Git: any jobs folder inside a checkout (a worktree too) added to its exclude; a failure said | Built |
| Hooks: report with each message, Stop hook (at most three sends in 15 min), guard (opt-in: `"enforce": true`) | Built; the guard is off unless a project asks |
| Installer: hooks and `cj` on Linux and WSL; `cj.cmd` and the hooks in native Windows' Claude Code | Built; Windows not yet run |
| `argv.json` private on Linux (0600) | Built; on Windows it has the user folder's own permissions, no tighter ACL |
| WSL and native Windows sharing one GPU | Not covered: each keeps its own register, and neither can see the other's processes |
| Across computers (`--all-hosts`) | Not built: each computer reports its own; SSH jobs report back through `cj state` |
| claude-link | Not used: sessions are told of jobs through the hooks; claude-link stays for messages between sessions |
| Telegram | Not used: a project that wants a phone alert for a failure sends it itself (`scripts/telegram.py`) |
| Servers (no common checkout) | Not covered: copy `jobs/jobs.py` with the app if a server job needs it, naming its `CORE` |

## telescopeyoke's copy

telescopeyoke is public and common is private, so telescopeyoke keeps its own copy (Ryan,
24 Nov 2026). Common is the authoritative generic core: a fix lands here first, with `CORE`
raised, and is carried to telescopeyoke's `jobs.py`, which names the core revision it
carries. Its telescope parts (camera, mount, keeper) stay there.
