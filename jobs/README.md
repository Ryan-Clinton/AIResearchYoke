# Jobs: every long job's record, its queue and the progress report

One way for any project's long jobs to report, so the agent can say at any moment
what each job is doing, is woken when one finishes, fails, stalls or waits for
someone, and starts what follows without being asked again. `cj` is its command
(`~/.local/bin/cj`, linked by `claude/install.sh`).

```bash
cj run NAME -- COMMAND ...                    # start a job; its output written as it comes
cj run NEXT --after NAME -- COMMAND ...       # queued: starts by itself when NAME is done
#   --after NAME:ended (however it ended), NAME:released, NAME:MILESTONE
#   --needs cpu,gpu (and a project's own, from its adapter)   --kind finite|service|routine|remote
cj status                                     # the progress report: this session's jobs, the computer
cj status --all                               # every session's
cj watch                                      # one line per event that needs the agent: run it as a Monitor
cj wait NAME                                  # blocks until the job ends (exit 0 only for done)
cj wait-event                                 # blocks until an event needs this session: run it in the
                                              # background, its exit wakes the session
cj ack EVENT "what was done"                  # each event, once acted on
cj busy-until 08:00 "the person's words"      # asked to keep going: the Stop hook holds the agent to it
cj busy-until done "the person's words"       # until it is all done; ended by cj busy-until off WORDS
cj tail NAME 20 | cj stop NAME | cj requeue NAME | cj state NAME   # another session's: --force
cj host                                       # every project's jobs on this computer, and what is reserved
cj --version

# inside a job started by cj run, from any language:
cj step 2 "registering" --of 4 ; cj expect 600 "registering 200 frames" ; cj reading "frame 50 of 200"
cj milestone "registered" --name registered ; cj waiting "needs the person's OK" --ask "reply in chat"
cj resumed ; cj release gpu ; cj result "200 frames stacked" ; cj heartbeat
```

`SPEC.md` is the authoritative description, with the state of each part.

In Python, with `~/common/jobs` on `sys.path`:

```python
import jobs
with jobs.job("stack", steps=["measure", "register", "stack"]) as job:
    job.step(1, "measuring 200 frames")
    job.expect(600, "measuring 200 frames")      # this operation's deadline
    job.reading("frame 50 of 200")                # progress
    job.milestone("measured", name="measured")    # wakes the agent; --after stack:measured starts on it
    job.waiting("needs the person's OK for X", ask="reply in chat")   # wakes the agent at once
    job.result("200 frames stacked")
# or: jobs.run_as("name", work)  (kept only once it has run a minute)
```

Any other language: run it through `cj run`, which writes its output as it comes and
records how it ended.

## Where its records are

Each project's jobs are in its own folder: `JOBS_HOME`, else `"home"` in the project's
`.claude/jobs.json` (relative to the project), else `PROJECT/.jobs`, which `cj` adds to
`.git/info/exclude`. Runtime only: never committed. A job's folder holds `process.json`
(its launcher's), `progress.json`, `heartbeat`, `events.jsonl` (the job's), `log.txt`, and
`argv.json` (the full command, this user only, for `cj requeue`).

A project's own resources (a camera, a mount) come from an adapter named in
`.claude/jobs.json`, `{"adapter": "path/to/file.py"}`, which may define `RESOURCES` (names a
job can `--need`, each one exclusive), `holders()` returning `{resource: who holds it}`, and
`report_lines(held)` returning lines for the report.

## This computer

Exclusive resources (the GPU, and a project's own from its adapter) are reserved on the
computer, not the project: a register in `~/.local/state/common-jobs` (`JOBS_MACHINE`), under
one lock, so two projects never take the one GPU at once. It also lists every project's jobs
folder (`cj host`) and which session each Claude Code process is.

## Sessions

Every job records the Claude Code session that started it (`CLAUDE_CODE_SESSION_ID`,
inherited by its children and passed over SSH). A session's report, watch, acks,
busy-until and Stop hook are its own jobs' and the house's (timers, anything no session
started). The computer and the project's resources are shown to every session.

## The hooks

`claude/install.sh` adds three to `~/.claude/settings.json` (and to native Windows' Claude
Code, with `cj.cmd`): `jobs_running.py` (the session's jobs and open events with each message,
and a reminder to set `busy-until` when the person asks for work to go on), `jobs_keepgoing.py`
(a Stop hook that sends the agent back, at most three times in fifteen minutes, while its work
is undone) and `jobs_guard.py` (refuses a command left in the background outside `cj run`, only
in a project whose `.claude/jobs.json` says `"enforce": true`, with any `"allow_background"`
commands it names). All are quiet in a project with no jobs yet, and in one that keeps its own
copy.

## Where it came from

Copied from telescopeyoke's `jobs.py` on 24 November 2026, after three rounds of review of
its spec (telescopeyoke's `docs/job-reporting-spec.md`, which has the reasons for every
part). telescopeyoke is public, so it keeps its own copy and its own hooks (Ryan, 24 Nov
2026); this copy is for every other project. A fix to one is made to the other.

What is proven is what was seen on real work: in telescopeyoke on 24 November, a keeper
cooling with three videos queued behind it, each starting by itself, then the warm-up and
test mode off.
