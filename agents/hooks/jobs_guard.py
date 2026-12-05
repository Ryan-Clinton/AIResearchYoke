#!/usr/bin/env python3
"""Claude Code PreToolUse hook, for every project: a long command left
running in the background goes through `cj run`, so its output is written as
it comes, its ending is kept, and what follows it can be queued (common/jobs).

Only in a project that asks for it, in its .claude/jobs.json:
    {"enforce": true, "allow_background": ["npm run dev", "./serve.sh"]}
(commands starting with one of those may still run in the background as
they are). Elsewhere it does nothing: another project's dev server is not
this hook's business. A project that keeps its own guard (telescopeyoke:
.claude/hooks/guard.py, rule tracked-jobs) is left to it.

In the same projects, a job started with `cj run` must not send its output
to a file or through a filter (`> out.txt`, `| tail`, `| grep`): cj's log then
stays empty and the job shows as stalled until it ends. Tradingbots, 5 Dec
2026: two signal replays run as `cj run ... -- bash -c "... > file"` showed
nothing for twenty minutes. Let the job write to cj's log, and read it with
`cj tail NAME`; `2>&1` and `| tee` (with nothing after the tee) are fine.

Exit 2 refuses the call, with the reason on stderr; anything this cannot
read lets the call through (it guards a habit, not a safety limit).
"""
import json
import os
import re
import sys
from pathlib import Path

BACKGROUND = re.compile(r"(^|[^&>|])&\s*($|[;\n)])|\b(nohup|setsid|disown)\b")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2\s*(\n|$)", re.S)
FINE = ("cj ", "sleep ", "tail ", "until ", "while ")
CJ_RUN = re.compile(r"\bcj\s+run\b.*?\s--\s+(?:\S*/)?(?:ba|z)?sh\s+-l?c\s+(?P<q>[\"'])(?P<job>.*?)(?<!\\)(?P=q)", re.S)
HIDDEN = re.compile(r"(?<![0-9&<>])>>?\s*(?!&)\S|\b[0-9]>>?\s*(?!&)\S|&>\s*\S"
                    r"|\|\s*(tail|head|grep|egrep|rg|sed|awk|cut|sort|uniq|wc|less|more)\b|\|\s*tee\b[^|]*\|")


def hides_output(command):
    """A cj run whose job, a shell string (bash -c "..."), sends its output to a file or through a filter.
    Outside such a string a redirect or pipe takes only cj's own launch line: the job still writes to its log."""
    found = CJ_RUN.search(command)
    return bool(found and HIDDEN.search(found.group("job")))


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if payload.get("tool_name") not in ("Bash", "PowerShell"):
            return 0
        project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
        if (project / ".claude" / "hooks" / "guard.py").exists():
            return 0
        settings = json.loads((project / ".claude" / "jobs.json").read_text(encoding="utf-8"))
        if not settings.get("enforce"):
            return 0
        data = payload.get("tool_input") or {}
        command = HEREDOC.sub(r"<< HEREDOC\3\n", data.get("command", ""))
        if hides_output(command):
            print("This cj run sends its job's output to a file or through a filter, so cj's log stays empty and "
                  "the job looks stalled until it ends. Let it write to cj's log (2>&1 and | tee are fine) and read "
                  "it with cj tail NAME.", file=sys.stderr)
            return 2
        if not (data.get("run_in_background") or BACKGROUND.search(command)):
            return 0
        bare = command.strip().removeprefix("cd ").split("&&")[-1].strip() if command.strip().startswith("cd ") else command.strip()
        if bare.startswith(FINE) or any(bare.startswith(a) for a in settings.get("allow_background", [])):
            return 0
        print("A command left in the background goes through cj run NAME -- COMMAND (queue what follows with "
              "--after NAME), so its progress is kept and cj status can say how it goes. This project asks for it "
              "(.claude/jobs.json: enforce).", file=sys.stderr)
        return 2
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
