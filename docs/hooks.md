# The Claude Code hooks that tie cj to sessions

Three hooks in `agents/hooks/` connect [cj](cj.md) to Claude Code sessions. Each is a Python script
(standard library only) that Claude Code runs at a point in the session, giving it a JSON payload on
stdin.

| Hook | Claude Code event | Purpose |
|---|---|---|
| `jobs_running.py` | `SessionStart`, `UserPromptSubmit` | records which session this Claude Code process is; puts the session's jobs and open events in front of the agent with each message |
| `jobs_keepgoing.py` | `Stop` | sends the agent back when it tries to end its turn with work undone |
| `jobs_guard.py` | `PreToolUse` (matcher `Bash\|PowerShell`) | in projects that ask for it, refuses background commands outside `cj run`, and `cj run` commands that hide their output from the log |

All three find `jobs.py` at `../../jobs/` from their own folder (`Path(__file__).resolve().parents[2]
/ "jobs"`), so they must stay inside the repository's layout. All three work out the project from
`CLAUDE_PROJECT_DIR`, else the payload's `cwd`, else the current folder, and set `JOBS_PROJECT` to it.

## jobs_running.py

**Events**: `SessionStart` and `UserPromptSubmit`.

**Reads**: the payload's `session_id`, `cwd` and `prompt`; the project's jobs folder.

**Does**, in order:

1. Calls `jobs.remember_session(session_id, jobs.ancestors())`: for each of up to five ancestor
   processes (the nearest first; one of them is Claude Code), writes `sessions/PID.json` in the computer's
   register with the session ID, the process's start time and the boot. A command that does not carry
   `CLAUDE_CODE_SESSION_ID` but does carry `CLAUDE_PID` can then be matched to its session (`session()`
   in `jobs.py`).
2. If the project has its own `.claude/hooks/running.py`, stops here (the project keeps its own copy).
3. If the prompt matches a "keep going" pattern (`KEEP_GOING`: phrases such as "keep going", "until
   they are all done", "next 4 to 6 hours", "while you wait", "schedule them"), prints a reminder to
   record it with `cj busy-until`, queue each piece with `cj run`, and ask questions as they arise. This
   happens even in a project with no jobs folder.
4. If the project has no jobs folder, stops.
5. Builds the session's report (`jobs.report(sid=session_id)`) and, if it has jobs or open events,
   prints "Jobs now (cj status for all of it; act on and ack each open event):" followed by up to 12
   lines of it: open events, group headings, one line per active job, and the closing lines (computer,
   busy-until, "NOTHING ARMED", other sessions), with finished jobs left out.

**Output**: plain text on stdout, which Claude Code adds to the agent's context for these two events.

**Exit code**: always 0. Every step is inside a `try`; a report missed is better than a message blocked.

**Timeout**: 20 s in the recommended registration. The report reads every job folder of the project and
may run `nvidia-smi` (5 s timeout) and, in WSL on first use, `cmd.exe` to find the Windows user folder
and core count (10 s each, then cached).

## jobs_keepgoing.py

**Event**: `Stop`.

**Reads**: the payload's `session_id`, `cwd` and `stop_hook_active`; the project's jobs folder.

**Does**:

1. If the project has its own `.claude/hooks/keepgoing.py`, or no jobs folder, lets the turn end.
2. Collects up to three reasons, from this session's own jobs only (`strict`):
   - **Nothing armed**: the session has jobs running, waiting, stalled or queued, and no waiter of its
     own (`cj watch`, `cj wait` or `cj wait-event`) is alive and has beaten in the last 30 s. The reason
     tells the agent to run `cj wait-event` in the background or a Monitor on `cj watch`.
   - **Idle**: an open `idle` event (the session's busy-until stands and none of its work is getting
     done). The reason quotes the operator's ask and tells the agent to start or queue the next piece
     from the project's own plan, and to ask any question now, in one line, rather than save it for the
     end.
   - **Events not dealt with**: up to five open events of this session's jobs, with their IDs, and
     the instruction to act on each and `cj ack` it.
3. If there is no reason, lets the turn end.
4. Otherwise, applies the limit (below), and prints
   `{"decision": "block", "reason": "..."}` on stdout.

**Output**: the JSON decision above, which Claude Code reads as "do not stop; here is why", and the
agent continues with the reason as its instruction. Nothing is printed when the turn may end.

**Exit code**: always 0. Any exception lets the turn end.

**The limit**: `MOST_SENDS = 3`, `STRETCH_S = 900`. The count is kept in the jobs folder's
`stops-SESSION.json` (`{"count": N, "at": TIME}`). When Claude Code says `stop_hook_active` (the agent
is stopping again straight after being sent back) and the last send was under 15 minutes ago, the count
carries on; otherwise it starts again at 0. When the count has reached 3, the hook lets the turn end. In
effect: **at most three sends in a row**, each within 15 minutes of the one before. A new turn (the
operator's next message, or a wake from `cj wait-event`) starts the count again, so the hook can never
hold a session in a loop, and what is undone stays in front of the agent through `jobs_running.py`.

This is narrower than "three times in any 15 minutes", which is how `jobs/SPEC.md`, `jobs/README.md`
and `agents/README.md` describe it.

**Timeout**: 20 s in the recommended registration.

## jobs_guard.py

**Event**: `PreToolUse`, for the `Bash` and `PowerShell` tools.

**Enforces only where a project asks.** It reads the project's `.claude/jobs.json`; unless that has
`"enforce": true`, it allows everything. It also does nothing if the project has its own
`.claude/hooks/guard.py`, or if the tool is not `Bash` or `PowerShell`.

```json
{"enforce": true, "allow_background": ["npm run dev", "./serve.sh"]}
```

**Reads**: the payload's `tool_name`, `cwd`, `tool_input.command` and `tool_input.run_in_background`.
Heredoc bodies are removed from the command before it is examined.

**Refuses** (exit 2, the reason on stderr, which Claude Code shows the agent):

1. **A `cj run` whose job hides its output.** When the command after `--` is a shell string
   (`bash -c "..."`, `sh -c`, `zsh -c`, also `-lc`) and that string sends output to a file (`>`, `>>`,
   `2>`, `&>`) or pipes it into `tail`, `head`, `grep`, `egrep`, `rg`, `sed`, `awk`, `cut`, `sort`,
   `uniq`, `wc`, `less`, `more`, or through `tee` into another pipe. Such a job's log stays empty and it
   looks stalled until it ends. `2>&1` and a final `| tee FILE` are allowed. A redirect outside the shell
   string applies only to `cj run`'s own one-line output and is allowed.
2. **A command left in the background outside `cj run`**: `run_in_background` is true, or the command
   contains a lone `&` at the end of a command, `nohup`, `setsid` or `disown`. Allowed anyway when the
   command (after a leading `cd DIR &&`) starts with `cj `, `sleep `, `tail `, `until `, `while `, or
   one of the project's `allow_background` prefixes.

**Exit codes**: 0 allows the call; 2 refuses it. Anything the hook cannot read (no `jobs.json`, bad
JSON, an exception) allows the call: it guards a habit, not a safety limit.

**Timeout**: 10 s in the recommended registration.

**Registration**: its command must let exit code 2 and stderr through to Claude Code, so it must not end
with `|| true` or send stderr to `/dev/null`. An older registration that did both silently disabled it.

## Installing them

### Linux and WSL

In `~/.claude/settings.json` (user settings, so every project gets them; a project's
`.claude/settings.json` works too), replacing `/path/to/AIResearchYoke`:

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

The `2>/dev/null || true` on the first two keeps a broken Python from ever blocking a prompt or a stop;
both hooks exit 0 on their own anyway. Merge these entries into any hooks you already have.

### Native Windows

In `%USERPROFILE%\.claude\settings.json`, with Windows' Python on `PATH` and forward slashes in the
path (Claude Code on Windows runs hook commands through Git Bash, which would turn a quoted UNC path's
leading `\\` into one backslash):

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "timeout": 20,
      "command": "python \"//wsl.localhost/DISTRO/path/to/AIResearchYoke/agents/hooks/jobs_running.py\""}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "timeout": 20,
      "command": "python \"//wsl.localhost/DISTRO/path/to/AIResearchYoke/agents/hooks/jobs_running.py\""}]}],
    "Stop": [{"hooks": [{"type": "command", "timeout": 20,
      "command": "python \"//wsl.localhost/DISTRO/path/to/AIResearchYoke/agents/hooks/jobs_keepgoing.py\""}]}],
    "PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "timeout": 10,
      "command": "python \"//wsl.localhost/DISTRO/path/to/AIResearchYoke/agents/hooks/jobs_guard.py\""}]}]
  }
}
```

Use `C:/path/to/AIResearchYoke/...` for a native Windows checkout. Using the WSL checkout from Windows
keeps one copy of the code for both sides.

### Checking them

- Start a session in a project with a job running: the first message should show "Jobs now ...".
- `echo '{"session_id": "x", "cwd": "'$PWD'"}' | python3 agents/hooks/jobs_keepgoing.py` prints
  nothing, or a block decision if session `x` had undone work.
- In a project with `"enforce": true`, ask the agent to run a command in the background outside
  `cj run`, such as `python3 tools/x.py &`; it should be refused with the guard's reason.

## A project's own copies

Each hook steps aside when the project has a file of its own at `.claude/hooks/running.py`,
`.claude/hooks/keepgoing.py` or `.claude/hooks/guard.py` respectively. This lets a project that must not
depend on this repository (a public one, for instance) keep its own versions. Any project with a file of
that name is treated the same way, whatever the file does.
