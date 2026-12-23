# The research hub

This workspace is the hub: the one session that coordinates every research project's session. It holds no
project's code or data. It decides when each project runs live research, keeps the model budget, and gives the
operator one place to start and stop them all. The operator's own instructions say who the operator is.

Commands (run from this folder; `hub` is `python3 PATH/TO/AIResearchYoke/hub/hub.py`):

    hub status                 every project's session, jobs, pause and latest results
    hub spend                  the week's usage against its stop and pace; the month's API spend
    hub go all | NAME ...      lift the pause and tell each session it may run live research
    hub stop all | NAME ...    pause their model calls and tell each session to stop at a clean point
    hub send NAME ... "TEXT"   anything else a session needs to hear
    hub report --pdf F         the report as HTML and PDF; `hub serve` shows it at http://127.0.0.1:8765/
    hub alert [--send]         a digest of what changed since the last alert

## How the hub works

- **Its record is COORDINATION.md**: the sessions, each project's plan and state, and a dated log. Read it at
  the start of every session and update it when anything changes. It is the hub's memory; the conversation is not.
- **Go.** When the operator says to coordinate, check `hub spend` and each project's entry, then `hub go` the
  projects whose turn it is. A project's own rules on when it may run (its `when`) still hold: go says the
  budget allows it, never that the project must.
- **Pace.** Spend about the stop divided by seven each day from the weekly reset. Ahead of pace, hold the
  projects that are least advanced in their plans; behind it, go more of them. A reading is only as fresh as the
  last research call: give its time whenever you quote it, and make one small call to refresh it before a
  decision that turns on it.
- **Stop.** `hub stop` when the pace or the operator says so. The pause is mechanical: every model call of a
  paused project is refused before it is sent. The message tells the session to end its running cells cleanly.
- **What only the operator may do**: raise the weekly stop (`python3 research/models.py raise-stop 0.9`), raise
  the monthly cap, add a project, and anything outside the computer. Everything else here is the hub's to decide.
- **Their words travel marked.** When the operator gives a decision for the projects, pass it with
  `--says "THEIR WORDS"`: the session acts on it as theirs. The hub's own instructions go without it, and a
  session judges them as a peer's.
- **Change the shared engine only between cells.** Projects run the engine from its checkout, so a commit there
  is live at once, mid-run, under hashes recorded at the start of the cell. Check `hub status` and land changes
  to `research/` when no project's cell is running, or tell the projects first and let them note it.
- **Keep the sessions on their plans.** A research session that drifts off its project's plan, or asks the
  operator what the hub can decide, is put back by the hub, not by the operator.
- **Report results as they land.** `hub alert --send` after a cell's results, or on a schedule; `hub report`
  for the week.
