# hub/

The coordinator for several research projects: one session runs `hub.py` from its own workspace to see every
project, keep the shared model budget, and start or stop their live research together.

| File | What it is |
|---|---|
| `hub.py` | the command: `status`, `spend`, `go`, `stop`, `send`, `sessions`, `report`, `serve`, `alert` |
| `report.py` | the self-contained HTML report (`report`, `serve`, and the PDF) |
| `template/` | what a hub workspace starts from: `CLAUDE.md`, `hub.json`, `COORDINATION.md`, and `project-session.md` for each project's own instructions |
| `tests/` | offline tests (a stub stands in for claude-link): `python -m pytest hub/tests` |

The guide is [docs/guides/hub.md](../docs/guides/hub.md). The pause `hub stop` writes is kept in
`research/models.py`, so every engine on the computer obeys it.
