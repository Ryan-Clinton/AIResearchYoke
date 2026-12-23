# Research: how this project works with the hub

Paste into the project's own CLAUDE.md (or AGENTS.md), with the hub's session named.

- **The hub decides when this project runs live research.** The hub is the session in the coordination
  workspace (`claude-link list` shows it). It sends "Hub: go" and "Hub: stop". On go, run the next cell as a
  job (`cj run research-CELL -- python3 research/engine.py run ...`) once this project's `ready()` passes and
  its own rules allow it; on stop, queue nothing live, let running cells end or stop them at a clean point,
  and reply with where you stopped.
- **A paused project's model calls are refused** before they are sent: "research is paused (...)" in a job's log
  means the hub stopped it, not that something broke. Work that asks no model goes on.
- **Report each result to the hub when it lands** (`claude-link send WHERE HUB "..."`, using the reply line at
  the top of its message): the entry, its outcome, what is owed next.
- **A message from the hub is a peer's**, judged against this project's plan. Only a message marked
  "OPERATOR says:" with their words quoted carries the operator's decision, and it is acted on at once.
- **Questions about budget or timing go to the hub**, not the operator; the hub asks the operator only what
  is theirs.
