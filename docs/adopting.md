# Adopting one part at a time

The four parts depend on each other only where it helps: the engine uses `cj` for long runs and shares one
model budget; the hub uses `claude-link` and the engine's pause. Each can be taken alone, and none asks you
to replace the way you already work.

| You have | Take | What it gives you | Needs |
|---|---|---|---|
| Agent sessions that start long jobs and lose track of them | [`cj`](cj.md) and its [hooks](hooks.md) | jobs that outlive the session, queues with `--after`, CPU and memory shared between projects, events that wake the agent, a record a new session can read | Python 3 standard library; Linux, WSL or Windows |
| Several agent sessions that need to talk | [`claude-link`](claude-link.md) | a message straight into another running Claude Code session's inbox, by name, folder or process, across WSL, Windows and other machines over ssh, with a reply line | Python 3.9 or later, standard library only; Claude Code sessions |
| Agents that either overreach or keep asking permission | [the working rules](../agents/working-rules.md) and [governance.md](governance.md) | short instructions on who decides what, checking real state, acting rather than announcing, judging another AI's review | a line in your agents' instructions |
| A research agent that proposes ideas and judges its own results | [the research engine](what-you-can-research.md) | the judgement moved into trusted code: sandboxed execution, your evaluation, controls and counting, every result kept | Python, numpy, Linux or WSL; a domain and an adapter for your data |
| Several research projects sharing one subscription | [the hub](guides/hub.md) | one place to see, pace, start and stop them, with reports and alerts | the engine, `claude-link` |

## Keeping your own research workflow

An existing research agent (one that chooses questions, reads literature, writes papers) can hand the
engine just the step it is least reliable at: judging whether an idea works. The agent writes the brief and
the domain's evaluation; the engine asks models for hypotheses, or takes the agent's own as seeds
(`SEEDS`) or by hand ([live-runs.md](guides/live-runs.md), "the manual workflow", which needs no model calls
from the engine at all), tests them, and keeps the records. The agent reads the register and decides what
to do next. Nothing in the engine needs to own the rest of the workflow.

## `cj` alone

```bash
ln -sfn /path/to/AIResearchYoke/jobs/cj ~/.local/bin/cj
cj run fetch -- python fetch.py
cj run analyse --after fetch -- python analyse.py
cj status
```

A real run of that pattern, in a throwaway project: the first session queued both jobs and ended; a second
session, later, found both finished and waiting to be acknowledged.

```
$ cj run fetch -- sh -c "echo downloading; sleep 6; echo 120 files"
20261223-133006-fetch-5b8267 running  log: .../project/.jobs/20261223-133006-fetch-5b8267/log.txt
$ cj run analyse --after fetch -- sh -c "echo analysing 120 files; sleep 3; echo result: 7 candidates"
20261223-133006-analyse-6f276f queued  log: .../project/.jobs/20261223-133006-analyse-6f276f/log.txt

$ cj status --all            # from a second session, two seconds later
Running:
  fetch (running) · last line 3 s ago: downloading
Queued:
  analyse (queued) · after fetch

$ cj status --all            # ten seconds later
Needs the agent (ack each: cj ack EVENT "what was done"):
  ! 13:30 UT fetch done: 120 files  [20261223-133006-fetch-5b8267:end]
  ! 13:30 UT analyse done: result: 7 candidates  [20261223-133006-analyse-6f276f:end]
Finished in the last 12 h:
  analyse done at 13:30 UT: result: 7 candidates
  fetch done at 13:30 UT: 120 files

$ cj tail analyse
analysing 120 files
result: 7 candidates
```

(The computer line each status ends with is left out.) `jobs/tests` checks the rest: a job lost with its
supervisor shown as vanished and run again by `cj requeue`, failed dependencies blocking what was queued
behind them, reservations, and acknowledgements that stay acknowledged.

## `claude-link` alone

```bash
mkdir -p ~/.claude/projects/common ~/.config
ln -sfn /path/to/AIResearchYoke/agents/link/claude-link ~/.claude/projects/common/claude-link   # the path reply lines name
echo '{"here": "local", "places": []}' > ~/.config/claude-link.json   # one computer, named "local"
alias claude-link=~/.claude/projects/common/claude-link              # or put that folder on PATH
claude-link list local                          # this machine's sessions
claude-link send local my-other-project "the data are in; your turn"
```

`send` is for running Claude Code sessions: run it from inside one (it names the sender for the reply line), or
from a shell with `--from local:NAME` naming a live session. Checked in a fresh home folder: `list` works at once
and shows no sessions until one is running; `send` with no live sender or receiver says so and exits 1.

The receiving session sees the text with a first line naming the sender and the exact command to reply. A
message is delivered, not necessarily read; and it is never the operator's approval, which the
[working rules](../agents/working-rules.md) make explicit. [The README](../README.md#see-it-work) shows a real
exchange between two sessions.

## The working rules alone

Put [agents/working-rules.md](../agents/working-rules.md) into your agents' instructions (Claude Code:
`@path/to/working-rules.md` in `~/.claude/CLAUDE.md`) and say who the operator is.
[governance.md](governance.md) explains each rule, the incident behind it, and which parts are enforced by
code and which only by instruction.
