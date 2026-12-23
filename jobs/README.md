# jobs/

`cj`: long work that outlives an agent's session. A job is started with `cj run NAME -- COMMAND`, what must
follow it is queued with `--after NAME`, jobs share the computer's cores and memory through reservations, and
when one ends, stalls or needs a person, it raises an event that wakes the agent through its hooks.

| File | What it is |
|---|---|
| `jobs.py` | everything: the supervisor, the state files, the commands, and the `jobs.job()` API for a project's own scripts |
| `cj` | the command (a shell wrapper around `jobs.py`) |
| `SPEC.md` | the original specification (November 2026), kept as the design record |

The guide, which describes the code as it is now (every command, the file formats, the hooks, recovery and
limits), is [docs/cj.md](../docs/cj.md); the hooks are in [docs/hooks.md](../docs/hooks.md).

It began as a telescope-control project's job reporting, which showed that an agent reliably follows long
work only when the work announces itself: a keeper cooling a camera with three recordings queued behind it,
each starting by itself, was its first real use. It was then made general for any project.

**See it, check it, use it:** a real run across two sessions in [docs/adopting.md](../docs/adopting.md#cj-alone);
the tests in [tests/test_jobs.py](tests/test_jobs.py) (milestones, vanished jobs, reservations, acknowledgements,
kept code); the hub that builds on it in [hub/](../hub/); messages between the sessions it serves in
[claude-link](../docs/claude-link.md).
