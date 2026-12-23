# Jobs: every long job's record, its queue and the progress report

One way for any project's long jobs to report, so the agent can say at any moment
what each job is doing, is woken when one finishes, fails, stalls or waits for
someone, and starts what follows without being asked again. `cj` is its command
(`~/.local/bin/cj`, linked by `~/common/claude/install.sh`; the source is `jobs/` in AIResearchYoke).

```bash
cj run NAME -- COMMAND ...                    # start a job; its output written as it comes
cj run NEXT --after NAME -- COMMAND ...       # queued: starts by itself when NAME is done
#   --after NAME:ended (however it ended), NAME:released, NAME:MILESTONE
#   --needs cpu:N,gpu (and a project's own, from its adapter)   --kind finite|service|routine|remote
#   --quiet MINUTES (how long it may go without a line before it counts as stalled)
cj status                                     # the progress report: this session's jobs, the computer
cj status --all                               # every session's
cj watch                                      # one line per event that needs the agent: run it as a Monitor
cj wait NAME                                  # blocks until the job ends (exit 0 only for done)
cj wait-event                                 # blocks until an event needs this session: run it in the
                                              # background, its exit wakes the session
cj ack EVENT "what was done"                  # each event, once acted on
cj busy-until 08:00 "the person's words"      # asked to keep going: the Stop hook holds the agent to it
cj busy-until done "the person's words"       # until it is all done; ended by cj busy-until off WORDS
cj busy-until done "words" --standing         # the project's own: shown to every session of it, new ones too,
                                              # held by each session that takes it the same way (only those are
                                              # made idle by it), until cj busy-until off WORDS --standing
cj tail NAME 20 | cj stop NAME | cj requeue NAME | cj state NAME   # another session's: --force
                                              # stop: SIGTERM to the job's whole process group, so a pool's
                                              # workers end with their command (Linux: its process group; Windows: its job object)
cj host                                       # every project's jobs on this computer, and what is reserved
cj --version

# inside a job started by cj run, from any language:
cj step 2 "registering" --of 4 ; cj expect 600 "registering 200 frames" ; cj reading "frame 50 of 200"
cj milestone "registered" --name registered ; cj waiting "needs the person's OK" --ask "reply in chat"
cj resumed ; cj release gpu ; cj result "200 frames stacked" ; cj heartbeat
```

`SPEC.md` is the authoritative description, with the state of each part.

In Python, with this `jobs/` folder on `sys.path` (`~/common/jobs` still reaches it):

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

A job Claude starts runs code the project keeps: `cj run` refuses a script outside the
project's checkout (or common's), one git-ignored inside it (`.cache/` and the like), and Python
handed in as text (`python -c`, `python - <<EOF`). Write it as a tracked script that reports
through `jobs.job`, then run that. (Ryan, 5 Dec 2026, after telescopeyoke's `ty bg` showed that
a rule alone did not hold and a refusal did.)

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

## Sharing the CPU

Every project on the computer, in WSL and native Windows alike, shares its cores through
the register. A job that works the CPU says how many threads it runs: `--needs cpu:N`
(`cpu` alone is 2). It starts only when:

- what every project has reserved, with N, fits in the computer's cores less 2 (32 less 2 on
  the desktop);
- on its own system there are N cores free, counting busy CPU that nothing reserved (work
  started outside `cj`); and
- no other cpu job has started on the computer in the last 45 s, so the measure catches up.

Busy CPU is measured from `/proc/stat` (Linux) and `GetSystemTimes` (Windows), not the load
average: processes stuck in D state count in the load and use no CPU, which held a laptop
job for 80 minutes. The job's own threads are capped to N (`OMP_NUM_THREADS`,
`OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and the like, and `JOBS_CPUS`), unless whoever started
it set them. Without the cap, six numpy jobs each took every core and ran a third as fast.
`cj host` and `cj status` show the threads reserved and by whom. Work already running outside
`cj` is put on the books by a job that waits on it (`cj run NAME --needs cpu:N -- ...` with a
command that waits for its process).

## Sharing memory

A job that holds memory says how much: `--needs mem:N`, N in GB of the computer's Linux side (WSL on the PC, where
every project's research workers run; a native Windows job asks WSL through `wsl.exe`). It starts only when WSL's
available memory, less what jobs started in the last 10 minutes reserved (still loading, so not yet in the
measure), holds N and 2 GB to spare, and no other memory job started in the last 45 s. Without it, three projects
each checked free memory at their own start, saw the same room, and together left 2 GB (14 Dec 2026). A job
with several workers asks for all of them (workers x GB each).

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
