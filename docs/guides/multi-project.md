# Running several research projects and agent sessions together

This guide is for an operator who runs more than one research project at once, each worked by a
long-lived Claude Code session, on one or two computers. It shows how [cj](../cj.md), its
[hooks](../hooks.md), [claude-link](../claude-link.md) and the research engine's shared model budget
(`research/models.py`) fit together. It assumes they are installed as those pages describe.

## The shape

| Who | Owns | Does not |
|---|---|---|
| **The operator** (a person) | each project's objective; decisions with outside effects (publishing, spending, messages to people); the gates each project names; preferences and risks | run the steps |
| **One session per project** | that project's code, data, domain module and adapter, its gates and baselines; its jobs | edit another project's checkout |
| **One coordinating session** | the shared engine and its settings; when live research runs; the shared budget; a log of what each project found; asking a project for the analysis it owes | edit a project's code, or change its gates to suit a result |

One session per project keeps each context about one subject, and each project's jobs, events and
standing asks belong to the session doing its work. The coordinator sees across projects by reading
their checkouts and results, and talks to their sessions by message.

Give each session a name after its project and role, so `claude-link list` and
`cj status` are readable, and so a project's session can be reached by its folder name.

## Sharing one computer

Every project on a computer shares one `cj` register (see [cj.md](../cj.md#reservations-and---needs)).
For it to protect anyone, every job that uses real CPU or memory must say so:

```bash
cj run cell-7 --needs cpu:8,mem:12 -- python research/engine.py --domain domain.py run --live --hypotheses 4
```

- `cpu:N` is the number of threads the job runs. `cj` caps the usual thread pools (OpenMP, BLAS, MKL and
  others) to N, and starts the job only when N fits in the computer's cores less 2, counting every
  project's reservations and any busy CPU nobody reserved.
- `mem:N` is the GB it will hold at its peak, for all its workers together. It starts only when the
  available memory, less what jobs started in the last ten minutes reserved, leaves N plus 2 GB.
- CPU and memory jobs start at least 45 s apart across the whole computer, so each start shows in the
  next measure.
- `gpu` and a project's own devices (from its adapter) are exclusive: one job at a time, first come,
  first served.

`cj host` shows every project's jobs and the threads each holds. A job that does not declare its needs is
invisible to the others and can starve them; the guard hook ([hooks.md](../hooks.md#jobs_guardpy)) can
make each project start its long commands through `cj run` at all.

On a Windows PC running projects in both WSL and native Windows, both sides share one register by
default, so they share the cores too.

## Queuing a project's cells

A research **cell** is one batch of model-proposed hypotheses tested on the project's data
(`research/engine.py ... run --live`). Each is long, so each runs as a job, and the ones that must follow
are queued at once:

```bash
cj run cell-7 --needs cpu:8,mem:12 -- python research/engine.py --domain domain.py run --live --hypotheses 4
cj run cell-7-register --after cell-7:ended -- python research/engine.py --domain domain.py register
cj run cell-8 --after cell-7 --needs cpu:8,mem:12 -- python research/engine.py --domain domain.py run --live --hypotheses 4
```

- `--after cell-7` starts only if cell 7 succeeded; a failure blocks cell 8 and raises an event, so a
  broken setup does not spend a second cell's budget.
- `--after cell-7:ended` runs however it ended (useful for summaries and clean-up).
- A job can raise a named milestone part-way (`job.milestone("calibrated", name="calibrated")`) and the
  next can start from it with `--after cell-7:calibrated`.

The engine itself holds a per-project lock, so a second engine process in the same project is refused
rather than run alongside.

## Waking on events

Each project session keeps something armed while its jobs run: a Monitor on `cj watch`, or `cj
wait-event` in the background. The Stop hook enforces this: a session that tries to end its turn with
jobs going and nothing armed is sent back. An event (a cell done or failed, a job stalled, a job waiting
for the operator, a milestone) wakes the session, which acts on it and acknowledges it with `cj ack`.

When the operator gives a project ongoing work ("keep the cells going all week"), its session records
it with the operator's words:

```bash
cj busy-until done "keep the cells going all week" --standing
```

Every session of that project then sees the ask in its report, and the session that took it is woken by
an idle event whenever none of its work is getting done, and sent back by the Stop hook if it tries to
stop. A session of the same project with a different role (a review, say) sees the ask but is not made
idle by it.

## Messaging between sessions

Sessions talk with `claude-link`. Typical messages:

- a project to the coordinator: "cell 7 done: two gaps, both failed the reference; register line
  attached";
- the coordinator to a project: "before the next cell, measure how long the reference's signals stay
  visible; no model calls needed";
- the coordinator relaying the operator's decision: `Operator says: "start the live runs"`, with the
  operator's own words quoted.

Each message carries its sender's PID and the exact command to reply with. A message from another
session is never the operator's approval; only a relay that quotes the operator's own words counts as
theirs, and only within those words ([claude-link.md](../claude-link.md#the-authority-rule-for-agents)).

Messages carry words, never data. Each project's results stay in its own checkout, where the
coordinator reads them.

## One budget for model calls

Every project's model calls go through `research/models.py`, whose state lives in the computer's `cj`
register (`research/` inside it; `RESEARCH_STATE` moves it). That gives every project one set of limits:

- **Subscription calls** (`claude -p`) go one at a time on the computer, in a queue, and each is checked
  inside the queue against a weekly stop (`WEEKLY_STOP`, 0.75 of the subscription's weekly usage by
  default). The reading is the account's own, carried back by each call, so the newest reading from any
  project counts for all. Past the stop, calls are refused until the week resets. The operator may raise
  the stop for the rest of one week: `python research/models.py raise-stop 0.9`.
- **API calls** reserve their worst-case cost under a lock before they are sent, against a monthly cap
  across every project (`MONTHLY_CAP_USD`, 100 by default), and settle their real cost afterwards.

Research calls can also be paused for named projects, or for all (`"*"`): `models.set_pause()` writes
`pause.json` beside the ledger, and every call of a paused project (subscription or API) is refused until
`models.lift_pause()` lifts it.

A refused call stops model-asked research only. Each project's session goes on with the rest of its
plan: analysis, checks of earlier results, work that needs no model.

Deciding when live runs happen, and in what order across projects, is the coordinator's job, within
these limits. The limits themselves, and raising them, are the operator's.

## A worked day

Two projects, A and B, on one computer with 32 logical cores (30 reservable) and 64 GB. Each has its
session; a third session coordinates. Times are UTC.

**08:00.** The operator tells the coordinator: "run the cells of A and B today, the reference check of B
first".
The coordinator relays to each session, quoting those words:

```bash
claude-link send wsl project-b 'Operator says: "run the cells of A and B today, the reference check of B first". Start with the reference check.'
claude-link send wsl project-a 'Operator says: "run the cells of A and B today". Queue your next two cells.'
```

**08:02.** Project A's session records the ask and queues its work:

```bash
cj busy-until done "run the cells of A and B today" --standing
cj run a-cell-12 --needs cpu:8,mem:12 -- python research/engine.py --domain domain.py run --live --hypotheses 4
cj run a-cell-13 --after a-cell-12 --needs cpu:8,mem:12 -- python research/engine.py --domain domain.py run --live --hypotheses 4
```

It starts `cj wait-event` in the background and ends its turn. `a-cell-12` starts; `a-cell-13` is
queued.

**08:03.** Project B's session does the same with its reference check, which needs no model:

```bash
cj busy-until done "run the cells of A and B today" --standing
cj run b-reference --needs cpu:12,mem:20 -- python tools/reference_check.py
cj run b-cell-5 --after b-reference --needs cpu:8,mem:16 -- python research/engine.py --domain domain.py run --live --hypotheses 4
```

`b-reference` starts once 45 s have passed since A's cell started (the stagger). The computer now has 20 of 30
threads reserved.

**10:40.** `b-reference` finishes. B's `cj wait-event` exits with `b-reference done: ...`, waking the
session. B reads the result, acknowledges it (`cj ack 2026...-b-reference-...:end "reference holds;
cell 5 starting"`), messages the coordinator a one-line summary, and arms `cj wait-event` again.
`b-cell-5` has already started by itself.

**11:15.** `a-cell-12` fails: the domain module raised on one block. A's session is woken, reads `cj tail
a-cell-12 40`, fixes the domain, commits, and queues both again. `a-cell-13` was blocked by the
failure; requeued, its `--after a-cell-12` finds the newest job of that name, the replacement:

```bash
cj requeue a-cell-12
cj requeue a-cell-13
cj ack all "domain fixed (block names); cell 12 requeued, cell 13 queued again behind it"
```

**13:30.** The coordinator's `cj host` shows A and B each running a cell. The weekly reading after the
last call is 0.61. The coordinator notes in its log that the week has room for about four more cells.

**15:00.** B's data-fetching script, run as a job, raises a `waiting` event: it needs the operator to
choose between two data releases (`job.waiting("which release?", ask="reply in chat")`). B's session asks
the operator in one line, with its recommendation, and carries on with other work meanwhile. The job's
reservation stands while it waits unless the script releases it (`job.release("cpu")`). When the answer
comes, the session passes it to the script by the route the script reads (a file, say), and the script
calls `job.resumed()`.

**17:45.** A call is refused: the weekly reading has reached 0.75. The engine running `a-cell-13` asks
no more models, and its log says why. A's session acknowledges it, tells the coordinator, and goes on
with the analysis its plan owes, which needs no model calls. The coordinator tells the operator the stop has been reached,
when the week resets, and that raising it is theirs to decide.

**18:00.** `cj status --all` in each project shows nothing open; every event is acknowledged with what
was done; every result is committed. The day's ask is over, so each project's session ends it, both the
standing record and its own copy:

```bash
cj busy-until off "the day's cells are done" --standing
cj busy-until off "the day's cells are done"
```

## Practical points

- **Give each project's session the project folder as its working folder**, so `cj` puts its jobs in
  that project's jobs folder and `claude-link` can find it by folder name.
- **Keep the coordinator out of project checkouts.** It reads them and messages their sessions; a change
  a project needs is asked of that project's session.
- **Check state, not memory.** `cj status`, `cj host`, the register's model-call ledger and the
  projects' own results are the record. A session's summary of yesterday is a claim to check against
  them.
- **One computer, one register.** Across two computers, each has its own register and budget queue: the
  weekly reading is shared through the account, but the call queue and the API ledger are per computer
  unless `RESEARCH_STATE` points both at one shared folder.
