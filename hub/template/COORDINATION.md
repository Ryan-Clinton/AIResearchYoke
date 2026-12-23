# Coordination

The hub's record. Updated whenever a session, a plan or the budget changes; the newest log entry first.

## Rules in force

- The weekly stop: 75% of the subscription's week (the engine's default). Raised only by the operator.
- Pace: about 11% of the week a day from the reset (DAY HH:MM UTC).
- The monthly API cap: $100 (the engine's default).

## Sessions

Names change when a session is reopened; `hub sessions` lists them.

| Project | Where | Session | PID | Notes |
|---|---|---|---|---|
| alpha | wsl | alpha-research | 12345 | |
| beta | windows | beta-research | 678 | runs only the last three days of the week |

## Projects

### alpha

- **Purpose**: what the project is for, in one line.
- **Plan**: the step research serves now, and the next.
- **State**: what is running, what is owed, what is blocked and on what.
- **When it may run**: its own rule.

### beta

- ...

## Log

### YYYY-MM-DD

- HH:MM `hub go alpha`: week 31% used against a 33% pace; alpha's cell 12 queued.
