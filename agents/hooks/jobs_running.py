#!/usr/bin/env python3
"""Claude Code hook, for every project (SessionStart, UserPromptSubmit): the
session's jobs and every event still open, put in front of the agent with
each of the person's messages (common/jobs, `cj status`).

So "progress report" is answered from the state of that moment, and an event
raised while no session was watching is still there until it is dealt with.
When the person asks for work to go on ("keep going until they are all
done"), it says to record that with `cj busy-until`.

Quiet in a project with no jobs yet, and in one that keeps its own copy of
this hook (telescopeyoke: .claude/hooks/running.py). Installed into
~/.claude/settings.json by claude/install.sh. Never blocks: whatever goes
wrong here, it exits 0.
"""
import json
import os
import re
import sys
from pathlib import Path

JOBS = Path(__file__).resolve().parents[2] / "jobs"
SHOWN = 12
KEEP_GOING = re.compile(r"keep (going|busy|yoursel)|until (they are|it'?s|its|all) (all )?(done|finished)|"
                        r"fill the next|next \d+ ?(-|to) ?\d+ hours|busy fo?r? \d|while you wait|"
                        r"shedule|schedule (them|it|up)", re.I)


def ancestors(most=4):
    """This hook's parent processes, Claude Code's among them."""
    pids, pid = [], os.getppid()
    for _ in range(most):
        if pid <= 1:
            break
        pids.append(pid)
        try:
            pid = int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return pids


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        payload = {}
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
    try:
        # Which session this Claude Code process is, for a command of its
        # that does not carry CLAUDE_CODE_SESSION_ID (it carries CLAUDE_PID).
        sys.path.insert(0, str(JOBS))
        import jobs
        jobs.remember_session(payload.get("session_id"), ancestors())
    except Exception:
        pass
    if (project / ".claude" / "hooks" / "running.py").exists():
        return 0                       # the project keeps its own
    try:
        if KEEP_GOING.search(str(payload.get("prompt") or "")):
            print("The person is asking for work to go on until it is all done. Record it: cj busy-until HH:MM "
                  "\"their words\" (the Stop hook then sends you back whenever no work is getting done), queue each "
                  "piece with cj run NAME [--after JOB] -- COMMAND, and ask any question the moment it arises while "
                  "the rest goes on.")
        os.environ["JOBS_PROJECT"] = str(project)
        if not jobs.home().exists():
            return 0
        r = jobs.report(sid=payload.get("session_id") or None)
        if not r["jobs"] and not r["open_events"]:
            return 0
        lines = jobs.text(r).splitlines()
        cut = [ln for ln in lines if not ln.startswith(("Finished", "  ")) or ln.startswith("  !")
               or any(ln.startswith(f"  {j['name']} (") for j in r["jobs"])]
        print("Jobs now (cj status for all of it; act on and ack each open event):")
        print("\n".join(cut[:SHOWN] + ([f"... and {len(cut) - SHOWN} more lines"] if len(cut) > SHOWN else [])))
    except Exception:   # a report missed is better than work stopped
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
