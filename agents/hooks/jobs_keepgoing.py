#!/usr/bin/env python3
"""Claude Code Stop hook, for every project: the agent does not end its turn
with the person's work undone (common/jobs).

It sends the agent back, with the reason, when the person asked for work
until a time (`cj busy-until`) and none of this session's work is getting
done, or when an event of this session's jobs (done, failed, waiting,
stalled, vanished, blocked) has not been dealt with and acked. At most three
times in fifteen minutes, so it can never hold a session in a loop; what is
undone then stays in front of the agent with each message (jobs_running.py).
Only this session's own jobs and commitments count.

Quiet in a project with no jobs, and in one that keeps its own copy
(telescopeyoke: .claude/hooks/keepgoing.py). Installed by claude/install.sh.
Any failure here lets the turn end.

24 November 2026: a session told to "schedule them and keep going until they
are all done" stopped with three of four tests done and its questions saved
for the end; another sat four hours after its test finished.
"""
import json
import os
import sys
import time
from pathlib import Path

JOBS = Path(__file__).resolve().parents[2] / "jobs"
MOST_SENDS = 3
STRETCH_S = 900


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
        if (project / ".claude" / "hooks" / "keepgoing.py").exists():
            return 0
        os.environ["JOBS_PROJECT"] = str(project)
        sys.path.insert(0, str(JOBS))
        import jobs
        if not jobs.home().exists():
            return 0
        sid = payload.get("session_id") or None
        now = time.time()
        listing = jobs.look_all(now)
        events = jobs.open_events(listing, now, sid=sid, strict=True)
        said = []
        going = jobs.active_own(listing, sid) if sid else []
        if going and not jobs.armed(sid, now):
            said.append(f"{len(going)} job(s) of this session's are going ({', '.join(j['name'] for j in going[:4])}) "
                        "and nothing is armed to wake you when they need you: run `cj wait-event` in the background "
                        "(or a Monitor on `cj watch`) before ending the turn.")
        if any(e["kind"] == "idle" for e in events):
            b = jobs.busy(sid) or {}
            said.append(f"The person asked for work {jobs.until_words(b)} ({b.get('why')}), and none "
                        "of this session's work is getting done. Start or queue the next piece (cj run NAME [--after "
                        "JOB] -- COMMAND), taken from the project's own plan: research stopped or waiting is not the "
                        "project stopped. A question for the person is asked now, in one line, while the work that "
                        "does not need the answer goes on: never saved for the end.")
        others = [e for e in events if e["kind"] != "idle"]
        if others:
            listed = "; ".join(f"{e['name']} {e['kind']}: {e['words'][:100]} [{e['id']}]" for e in others[:5])
            said.append(f"{len(others)} job event{'s' if len(others) != 1 else ''} not dealt with: {listed}. Act on "
                        "each and ack it: cj ack EVENT \"what was done\".")
        if not said:
            return 0
        count_file = jobs.home() / f"stops-{sid or 'owner'}.json"
        sent = jobs.records.read(count_file, {}) or {}
        count = sent.get("count", 0) if payload.get("stop_hook_active") and now - sent.get("at", 0) < STRETCH_S else 0
        if count >= MOST_SENDS:
            return 0
        jobs.records.write(count_file, {"count": count + 1, "at": now})
        print(json.dumps({"decision": "block", "reason": " ".join(said)}))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
