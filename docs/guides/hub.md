# Running several projects from one hub

This is how AIResearchYoke is meant to be run once there is more than one project: one Claude Code session
per research project, and one more, the hub, that coordinates them. The operator talks to the hub. The hub
tells the project sessions when to run, keeps the model budget, and is the one place to start and stop all of
them.

```mermaid
flowchart LR
    OP([Operator]) -- "coordinate / stop / raise the stop" --> HUB
    subgraph HUB [Hub session: the coordination workspace]
        H[hub.py: status, spend, go, stop, report, alert]
        C[(COORDINATION.md)]
    end
    HUB -- "claude-link: Hub: go / Hub: stop" --> A[Project session: alpha]
    HUB -- claude-link --> B[Project session: beta]
    HUB -- claude-link --> G[Project session: gamma]
    A & B & G -- "cells as cj jobs" --> E[research engine]
    E -- "every model call" --> M{{models.py: pause, weekly stop, monthly cap, one queue}}
    H -- "pause file" --> M
    A & B & G -- "results" --> HUB
    H -- "report, alerts" --> OP
```

## Why a hub

Each project's session knows its own data, plan and code, and nothing else. Left to themselves, three sessions
sharing one subscription each spend as if the week were theirs, ask the operator the same budget questions
three times, and stop only when each is told separately. A hub fixes that with one session whose whole job
is the shared things:

| Shared thing | Who keeps it | How it is enforced |
|---|---|---|
| The subscription's week | the hub paces it; the operator sets the stop | `models.py` refuses every call over the stop |
| The month's API spend | the hub watches it | `models.py` reserves each call's cost first, refuses past the cap |
| Start and stop | the hub | `hub stop` writes a pause that `models.py` checks before every call; the message tells the session to end its cells |
| One computer's CPU and memory | each cell's job | `cj run --needs` reservations |
| What each project is doing | the hub's COORDINATION.md | instructed, and checked by `hub status` |

The pause is the part that does not rely on a session doing as it is told: a paused project's next model
call is refused before it is sent, whatever its session does.

## Setting it up

1. **Install AIResearchYoke** where every session can reach it, and make `cj` and `claude-link` available
   ([getting started](../getting-started.md), [cj](../cj.md), [claude-link](../claude-link.md)).
2. **Make the hub's workspace**: a folder (a private git repository is best: its log is the history of every
   decision). Copy in `hub/template/`:
   - `CLAUDE.md`: the hub session's instructions. Name the operator in it.
   - `hub.json`: one entry a project (below).
   - `COORDINATION.md`: the hub's record, which it keeps up to date.
3. **Give each project the hub's rules**: paste `hub/template/project-session.md` into the project's own
   CLAUDE.md or AGENTS.md, with the operator's name in place of OPERATOR.
4. **Open the sessions.** One Claude Code session in each project's checkout, then one in the hub's
   workspace. `hub sessions` should list them all.
5. **Tell the hub to coordinate.** It reads COORDINATION.md, runs `hub spend` and `hub status`, and sends go
   to the projects whose turn it is.

### hub.json

| Field | Meaning |
|---|---|
| `title` | the report's title |
| `operator` | the name relayed words are marked with ("Alex says:") |
| `link` | claude-link's path, if it is not this checkout's `agents/link/claude-link` |
| `projects[].name` | the domain's `NAME` (the name its model calls are logged and paused under; case is ignored) |
| `projects[].checkout` | the project's folder; a Windows path is read through `/mnt/X` from WSL |
| `projects[].where` | the place claude-link lists its session at: this machine's name (see One computer), `wsl` or `windows` on a Windows PC, or another machine's ssh alias |
| `projects[].session` | the start of its research session's name: needed when more than one session is open in the folder, since the hub never guesses which to message |
| `projects[].register` | the register's path inside the checkout (the domain's `OUT/register.jsonl`) |
| `projects[].when` | the project's own rule on when it may run, shown in `hub status` and sent with go |
| `notify` | the alert command: a list, given the digest on standard input |

The hub file is found from `--hub`, then `$HUB_FILE`, then `./hub.json`, then `./research/hub.json`.

### One computer

Nothing needs a second machine or Windows. On one Linux computer, give the machine a name for claude-link in
`~/.config/claude-link.json`:

```json
{"here": "local", "places": []}
```

and give every project `"where": "local"` in `hub.json`. `claude-link list local` and `hub sessions` then show
the sessions on this computer, and the budget, pause and queue are this computer's state folder. The
components stay optional: the engine runs without the hub, `cj` or `claude-link`, and `cj` and `claude-link`
run without the engine.

## Day to day

| The operator says | The hub does |
|---|---|
| "coordinate the research" | `hub spend`, `hub status`, then `hub go` the projects whose turn it is under the pace, and logs it |
| "how's it going?" | `hub status` and `hub spend`, quoting the reading's time |
| "stop everything" | `hub stop all --says "stop everything"`; the pause takes effect on the next call |
| "stop beta for today" | `hub stop beta --says "stop beta for today" --why "operator, for today"` |
| "start them again" | `hub go all --says "start them again"` |
| "raise the stop to 90%" | `python3 research/models.py raise-stop 0.9` (until the week resets), then `hub go` |
| "send me a summary" | `hub report --pdf week.pdf`, or `hub alert --send` |

Between those, the hub acts on what comes back: a project reporting a result, a project idle with budget to
spare, or the pace running ahead.

### Pacing

The subscription's week is shared. `hub spend` prints the week's usage, the stop, how far through the week it
is, and the pace (the stop times the share of the week gone):

```text
week: 42% used of a 75% stop, read at 2026-12-23T10:42:07Z (only as fresh as the last research call); 40% of the week gone, so the pace is 30%: ahead of pace; resets Sun 27 Dec 16:00 UTC
      about 11% of the week a day keeps the stop from being reached early
      research calls this week: projA 8, projB 61
month: $0.00 of $100.00 on the API, reservations included
paused: nothing
```

The reading comes with each `claude -p` call's answer, so with no research running it goes stale: the time
beside it says how stale. Ahead of pace, the hub holds back the projects least advanced in their plans; behind
it, it sends go to more of them.

### Stopping

`hub stop` does two things, in this order:

1. It writes the pause (`pause.json` in the shared state folder) under the engine's lock. From then on
   `models.call_claude` and `models.reserve` refuse the project's calls with "research is paused (WHY; ...)". A
   call already sent finishes; at the next, `engine.py run` prints "stopped: research is paused (...)" and exits
   with code 2, as it does at the weekly stop. What the cell finished before then is kept; the request the refused
   call was for is asked again on the next live run.
2. It messages the project's session to let its running cells end or stop them cleanly, to queue nothing live,
   and to report where it stopped.

`hub stop all` pauses every project, including ones added later, until `hub go all`. `hub go NAME` cannot lift
a pause on all: it says so.

### Watching

- `hub status`: each project's session, its jobs (from cj), any pause, and its latest register entries.
- `hub report [--out F] [--pdf F]`: one self-contained HTML page with no network or dependencies. It shows
  entries tested over time, what stopped each entry, the week against its pace and stop, model use a day at API
  prices, and each project's jobs and latest results. Every chart has a table under it. `--pdf` prints it
  through a headless Chrome or Chromium.
- `hub serve [--port 8765]`: the same page at `http://127.0.0.1:8765/`. It is rebuilt in the background every
  five minutes (`--every`) and served from the last build, so a load never waits; the page reloads itself
  as often (`--refresh`). It listens on this computer only. Run it as a `cj run NAME --kind service` job so
  it outlives the session.
- `hub alert [--send]`: a digest of new results since the last alert (the last day, the first time), the
  week, the month and each project's jobs. Without `--send` it only prints. With it, the text goes to the
  `notify` command on standard input, and the time is recorded beside hub.json so the next alert starts there.
  A Telegram bot, a mail command or a chat webhook script all fit.

## What the hub may and may not decide

The hub decides the order and timing of live research within the budget, what each project's session is told,
and when to report. The budget is enforced where the model calls are made: the call log, the queue, the pause and the API ledger
live in one state folder (`RESEARCH_STATE`, by default per computer, shared between WSL and Windows on one PC).
Projects on another computer keep their own unless that folder is shared with them; messages between machines
do not make one budget. The weekly reading itself comes from the subscription, so it is the same everywhere.
The hub changes the shared engine only between cells: a commit to its checkout is live at once in every
project that runs from it.

The operator decides the budget itself (raising the weekly stop or the monthly cap), which
projects exist, and anything that reaches outside the computer. The rules for both are in
[governance](../governance.md); the hub's own instructions are `hub/template/CLAUDE.md`.

## Limits

- The pause is checked when a call is about to be sent. A cell already running stops at its next model call,
  not at once; jobs that ask no model are not touched.
- `hub go` and `hub stop` message one session a project. With several sessions open in a project's folder, set
  that project's `session` in hub.json.
- The hub reads each project's jobs by running cj in its checkout; a Windows checkout read from WSL takes about a
  minute, so `hub status` and `hub report` read them in parallel.
- The week's reading is only as fresh as the last `claude -p` call on the computer.
