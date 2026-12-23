# Live runs: asking models for hypotheses

A live run asks language models to propose hypotheses about a project's data, takes each answer in, tests it, and asks for the follow-ups each result needs (an independent version, the proposer's lessons, a critic). This guide explains what a live run asks and in what order, how requests are designed so that the register's worth as memory can be measured, how calls are limited, the manual workflow that needs no model at all, and how to run a first live cell safely.

It assumes a domain that already passes `seed` (see [new-domain.md](new-domain.md)). Commands and options are in [cli.md](../reference/cli.md); every file named here is in [records.md](../reference/records.md).

## The shape of a live run

```bash
python engine.py --domain DOMAIN.py run --live --hypotheses 4
```

`Engine.run` and `Engine._run`, in order:

1. Refuse a domain with `SANDBOX = "none"`: model code never runs unsandboxed.
2. Take the project's lock (`OUT/run.lock.d`) for the whole run.
3. Call the domain's `ready()`, if it has one. It is the project's own check that live work may start (its data in place, a review done); it stops the run by raising.
4. Add the domain's `questions()` and `replications()` to `OUT/questions.jsonl`.
5. **Ask what is owed** by earlier hypotheses (below).
6. **Ask N new requests** (`--hypotheses N`, default 1), each taken in, tested and followed up before the next.

A call that fails with an error is reported (`  x0007_new: a call failed: ...`) and the run moves on to the next request. A refusal by the weekly stop or the monthly cap stops the whole run (`stopped: ...`, exit 2). Anything else unexpected (a `claude -p` call that runs past its 30-minute timeout, an exception from the `anthropic` client) ends the run with a traceback. In every case what was recorded stays recorded, and what a hypothesis did not get is owed and asked by the next live run.

## What is asked first

Every hypothesis has a workflow: proposal, test, independent version (if it showed a gap), lessons, and on some turns a critic. A run that stops part way, or an answer taken in later by `retake` or `collect`, leaves some of it undone. `owed_follow_up(row)` says what, and `Engine.register()` adds it to each row as `follow_up_owed` (shown at the end of each `register` line as "Follow-up not yet asked: ..."):

| Owed | When |
|---|---|
| `independent` | The row did not fail and its independent stage is "pending: no independent signal.py yet". Any hypothesis: a seed, a model's, one taken in by hand. |
| `lessons` | A model's hypothesis (`xNNNN_...` with a proposer that is not "by hand"), not failed, not reasoning, with no lessons noted, or with lessons a person withdrew (a note whose `numbers_mismatch` starts "withdrawn"). |
| `critic` | A model's hypothesis whose request number is a multiple of 4, or any reasoning record, with no critic noted. |

A hypothesis whose notes have `superseded_by` owes nothing.

A live run asks these before any new request (`_ask_owed`), so a comparison of conditions counts only hypotheses whose workflow is complete:

1. Every owed independent version (`_ask_independents`), in register order. The model is `--model` if given; otherwise the other model than the hypothesis's proposer (`models.other_model`); for a seed or a hand answer, the domain's `PROPOSERS` in turn. If the inbox holds the same request (`ID.independent.md`, written by `seed`), it is marked taken.
2. Then, row by row, owed lessons (from `--model` or the proposer) and owed critics (from the other model than the proposer).

`run --live --hypotheses 0` asks only what is owed, and nothing new.

An independent version refused twice is noted (`independent_refused`) and stays owed, so it is asked again, and spent again, on every live run until one is accepted or the hypothesis is superseded.

## Requests, cells and memory

### Numbering

Requests are numbered from 1, continuing from the highest `xNNNN_*` folder in `OUT/hypotheses/`. Request n's hypothesis is `xNNNN_KIND`, for example `x0005_mutate`. A call that fails leaves no folder, so its number is used again by the next run only if it was the last; one in the middle stays a gap in its cell.

### Cells

Requests come in cells of `2 x len(PROPOSERS)`: with the default two proposers, four requests a cell. Request n is in cell `(n - 1) // (2 x P)`, at position `(n - 1) % (2 x P)` (`plan_request`). Within a cell **every proposer is asked twice for the same task, once with the register and once without**. Neither the model nor the task is then tied to the memory condition, so the two conditions can be compared.

A cell is frozen when its first request is planned (`_freeze_cell`) and written to `OUT/cells/CCCCC.json`: its kind, viewpoint, assumption, parents, question, the memory text and the parents' text as they were then, the ids in the register, and the order of conditions. Results that arrive while the cell is being asked change nothing in it: the fourth request sees the memory the first one saw (or none). A dry run freezes a cell too, so a cell planned in a dry run is the one a later live run uses.

### The order

The cell's conditions (each proposer, with and without the register) are shuffled with a random generator seeded by the cell's number (`random.Random("cell C")`), and recorded as `order`. The same cell always has the same order, and position in the cell is not tied to a condition across cells.

Each request is also shown the names and ideas (never the results) of hypotheses proposed earlier in the same cell, under "Already proposed in this cell", and told to propose something different in substance (`earlier_in_cell`). This is shown in both conditions, so it leaves the balance as it was; it is recorded as `cell_shown`.

### Memory conditions

Each request records its `memory`:

| Condition | What the request shows |
|---|---|
| `full` | The register (every hypothesis tested so far, measured), the proposers' lessons that matched their measurements (the last 8), the critics' notes (the last three in full, older ones as a line), and other projects' published findings (if the domain sets `RECEIVE`). |
| `parents` | No register, but the cell has parent hypotheses, shown in full with their code (a `mutate`, `combine`, `revisit` or `explain` cell). |
| `none` | No register and no parents. |

`full` against `none` on `new` requests is the clean comparison: the same task, the same proposer, the only difference the memory.

The domain's `MEMORY` setting:

- `"balanced"` (the default): the design above, half of every cell without the register.
- `"register"`: every request sees the register (`memory` is always `full`). For a project with too few tries to spend half of them on proposers who cannot see what already failed. Such a project's results add nothing to the measure of memory.

### Kinds of request

Each cell has one kind, taken from a cycle by the cell's number (`kinds[cell % len(kinds)]`). The engine's cycle (`engine.KINDS`) is:

```
new, mutate, explain-observation, new, combine, explain, new, revisit
```

A domain can give its own cycle in `KINDS`, made of these and `"replicate"`. A kind that cannot be served falls back:

| Kind | The task | Falls back to |
|---|---|---|
| `new` | Propose a new hypothesis, thinking from the cell's viewpoint, breaking its assumption. With the register: do not repeat any hypothesis above; without: think from scratch. | |
| `mutate` | Hypothesis 1 (a parent with a gap) showed a gap: a variant that widens it or finds the signal at lower strength. | `new` if nothing has a gap |
| `combine` | Hypotheses 1 and 2 each showed a gap: one hypothesis joining them. | `mutate` with only one gap, `new` with none |
| `revisit` | Hypothesis 1 failed or showed no gap: why, from its numbers, and what it should have been. | `new` if nothing failed |
| `explain` | An open `explain` question (a detector that finds another hypothesis's planting where the project's method does not). | `new` if no question is open |
| `explain-observation` | An open `explain-observation` question (a search's leads, or the domain's own unexplained observations). | `new` if none is open |
| `replicate` | Write a published finding (the domain's `replications()`) as one hypothesis, exactly as its source states it. Each request of the cell gets its own finding. | `new` for positions with no finding left; with a cycle of only `replicate`, the run stops when none is left |

Parents are chosen by the cell's number among the candidates: `with_gap[cell % n]` for `mutate`, two neighbours for `combine`, `failed[cell % n]` for `revisit`, the question's own parents for the `explain` kinds. Hypotheses stopped only for missing the project's `REFERENCE` signal are parents only when nothing else has a gap.

A replication cell gives its requests different tasks, so it does not serve the comparison of memory.

### Viewpoints and assumptions

Each cell also has a viewpoint (`VIEWPOINTS[cell % len(VIEWPOINTS)]`) and an assumption of the project's method to break (`ASSUMPTIONS[assumption_index(cell, V, A)]`). The assumption index is `(cell + cell // lcm(V, A)) % A`, which steps the pairing on after each full turn, so every viewpoint meets every assumption within `V x A` cells (plain `cell % A` would reach only `lcm(V, A)` of the pairs). Both are recorded in the idea (`viewpoint`, `assumption_key`). Their purpose is to push proposers away from the first idea a model would give, and to spread the search over the project's method's assumptions.

### What a request holds

In order (`Engine.request`): the domain's brief (`BRIEF_INTRO`, the data, the kinds of proposal with the project's strengths, rates and required classes, the code rules with `CALL_S`, `MEM_GB` and the allowed imports, what makes a good proposal); the memory, if the condition shows it; the parents with their code; the hypotheses already proposed in the cell; the task; and the answer format (a JSON block, then a fenced ```` ```python ROLE ```` block for each role). Every request ends by saying that the model has no tools, cannot run code, and replies once. The whole text is kept in `hypotheses/ID/request.md`, and its hash as `request_sha`. A dry run (`run` without `--live`) writes the next one to the inbox, which is the easiest way to read one.

## After the answer

For each new request (`_run`):

1. **The proposal.** The proposer is asked (`_ask_proposal`). If the answer cannot be read (no JSON block naming a record, a missing code block), is refused by the guard, or is refused by the domain's `feasible()`, the proposer is asked **once more**, the request followed by why. The first answer is kept as `answer_first.md` and the reason as `first_refused`. The second answer is taken as it comes: a model is never asked a third time.
2. **Taken in and tested** (`take`, then `test`): `request.md`, `answer.md`, `idea.json` and the code written; the row added to the register however it ends.
3. **The independent version**, if the hypothesis showed a gap in its required classes and passed its gates: the other model (`models.other_model`: Sonnet for an Opus proposer, otherwise Opus) is given the idea's words only (`name`, `idea`, `why_real`, `strength_unit`) and writes its own `signal.py` (`ask_independent`). If the guard refuses it, it is asked once more, told why and which imports are allowed. Accepted, it becomes `signal_independent.py` and the hypothesis is tested again: the gap counts only where the detector also finds this version.
4. **Lessons**, unless the hypothesis failed or is reasoning: the proposer is shown its measurements and asked for `{"outcome", "gap", "lessons"}` (`lessons_request`). `check_lessons` compares the stated outcome (and gap, where the record has one) with the measured ones. Lessons are always kept, with `numbers_match` and, if not, why. Only matching lessons are shown to later proposers or published, and always as the proposer's interpretation, never as a finding.
5. **The critic**, on every request whose number is a multiple of 4 (`CRITIC_EVERY`) and on every reasoning record: the other model than the proposer (or `--critic-model`) is asked to argue that the hypothesis is wrong or not new, and to give `{"plausibility": 1-5, "prior_art", "references"}` (`critic_request`). Under `claude -p` the critic alone may use web search and fetch (`CRITIC_TOOLS`), to look for prior art. Its answer is kept as `OUT/notes/critic_NNNN.md` and its figures noted in the register. A reasoning record's outcome becomes "argued" (3 or more) or "argued against". The critic is asked whatever the hypothesis's outcome, a failed one included.

So with the default two proposers a cell of four usually costs 9 calls: 4 proposals, 4 lessons and 1 critic (the cell's last request number is always a multiple of 4). Each re-asked proposal adds one call, each hypothesis with a gap adds one or two (its independent version), each reasoning record adds a critic, and each hypothesis that fails gets no lessons. The range is 5 calls (four answers that fail in testing) to 21 (every proposal re-asked, every hypothesis with a gap and its independent version re-asked). With three proposers (a cell of six) the usual count is 13 or 14. Calls for owed follow-ups come on top.

## Generators

`--generator` chooses how a model is asked (`engine.PROVIDERS`); each is a function `ask(text, model, tools)` returning the answer's text.

### claude (the default)

`models.call_claude` runs the `claude` command line in print mode:

```
claude -p --safe-mode --tools TOOLS --no-session-persistence --output-format stream-json --verbose [--allowedTools TOOLS] [--model MODEL]
```

with the request on standard input, in the state folder's empty `blank/` folder, for at most 30 minutes. `--safe-mode` keeps the machine's own instructions files, plugins, hooks and output styles out of the answer (an explanatory output style once put an "Insight" box into every proposal); the sign-in is kept. `--tools ""` gives no tools, except a critic's `WebSearch,WebFetch`. The stream's `rate_limit_event` messages carry the account's usage windows, and each call's row in `calls.jsonl` keeps them. A reply that is an error, or a non-zero exit, raises `RuntimeError` (a failed call).

### api

`models.call_api` calls the Anthropic Messages API with the `anthropic` package (`ANTHROPIC_API_KEY` in the environment), streaming, with `max_tokens` 64 000, effort "high", and server-side fallback enabled. The engine passes the whole request as the message and an empty system part. A refusal (`stop_reason` "refusal") returns an empty answer, which is then unreadable and asked once more. No tools: a critic under the API has no web search.

### manual

Nothing is called. See [the manual workflow](#the-manual-workflow).

### Choosing models

`PROPOSERS` in the domain (default `("claude-opus-5-5", "claude-sonnet-5-5")`) are the models the cells balance. `--model M` asks M for every proposal instead (and is recorded as the proposer); the memory conditions stay balanced, the proposers do not. `--critic-model M` sets the critic for new requests. The independent version and the default critic are always "the other model" by `models.other_model`, which knows only Opus and not-Opus: with two proposers that are neither Opus, both get Opus as their other model.

## Limits shared by every project

All projects on a computer share one state folder ([configuration.md](../reference/configuration.md#the-shared-state-folder)), so one queue, one weekly stop and one monthly cap cover them all.

### The call queue

Every `claude -p` call, from every project, holds the queue lock (`claude-queue.lock.d` in the state folder) for its whole length, so calls go one at a time on the computer. A call waits up to 4 hours (`QUEUE_WAIT_S`) for it, then is refused, which stops the run. The check against the weekly stop is made inside the queue, after the call before has brought its reading, so two projects cannot both pass a stop that the first one's call crossed.

### The weekly stop

A subscription's usage is counted over a rolling week, shared with everything else the account does. Before each `claude -p` call (`weekly_ok`):

- the reading is the newest `seven_day` window in `calls.jsonl` from any project (`weekly_reading`): the share used and when the week resets. A reading whose week has ended counts as none, so the first call of a new week goes and brings the new reading;
- if the newest `claude` call brought **no** reading, the call is refused: without one the stop cannot be kept;
- if the reading is at or over the stop in force, the call is refused: "the subscription's week is 76% used (stop at 75%); it resets ...". This stops research calls only.

The stop in force is `WEEKLY_STOP` (0.75), unless a stop was raised for this week. To see it:

```bash
python models.py
# week 42% used, resets 2026-12-27 16:00 UTC ; stop in force 75%
```

To raise it for the rest of the current week (from 0.75 up to, not including, 1):

```bash
python models.py raise-stop 0.9
```

It is kept in `weekly-stop.json` until the week's reset, after which 0.75 holds again. Raising it lets research spend more of an account other work shares, so it is the operator's decision. The stop is a reading of the past: the one call that crosses it still goes, and use by anything else between calls is not seen until the next reading. 0.75 leaves a quarter of the week for that.

**The five-hour window.** When a call fails and the newest `five_hour` reading says that window is used up (not "allowed", or 98% or more), the call waits outside the queue until the window resets (plus a minute) and tries again, up to three tries in all.

### The monthly cap

API calls are limited in money: `MONTHLY_CAP_USD` (100 dollars) a calendar month (UTC), every project's, settled and reserved together (`spent_this_month`). Before a call is sent, its most possible cost is reserved under the call log's lock (`reserve`):

```
reserve = (characters of the request x the dearest input price of any model
           + 64 000 output tokens x the dearest output price) / 1 000 000
```

Every character is counted as a token, at the dearest input or cache-write price in `PRICES`, since a server-side fallback may change the model. With November 2026's prices that is 5 dollars a million characters plus 1.28 dollars of output: a 40 000-character request reserves about 1.48 dollars. A reservation that would take the month past the cap is refused ("... the cap is $100.00. This stops research calls only ..."). When the call returns, its real cost (from its usage and `PRICES`) settles the reservation. A call that fails leaves its reservation counted at the full amount, since what it cost is not known. Reservations are made under a lock, so several projects reserving at once cannot together pass the cap.

`claude -p` calls are not counted against the monthly cap; they are limited by the weekly stop.

### What a call costs in practice

From one installation's call log over 18 days (December 2026), the proposal-sized calls (proposals, lessons, independents and critics, about 260):

| Model | Calls | Characters in (median) | Characters out (median) | Reported cost, median | 90th percentile |
|---|---|---|---|---|---|
| Opus | 140 | about 10 900 | about 3 500 | 0.16 dollars | 1.08 dollars |
| Sonnet | 121 | about 10 800 | about 3 000 | 0.06 dollars | 0.34 dollars |

The cost is what `claude -p` reported (`cost_usd`), an estimate at API prices; under a subscription the real limit is the weekly share. Requests grow with the register (the largest were over 130 000 characters). A cell of four with the default proposers is therefore of the order of one to a few dollars at API prices. The weekly reading moves in whole percentages, so a single call rarely shows in it; compare readings over a cell or a day. To see your own:

```bash
cd research && python -c "
import models, statistics
c = [r for r in models._rows() if r.get('generator') == 'claude' and r.get('cost_usd')]
for m in sorted({r['model'] for r in c if r.get('model')}):
    x = [r['cost_usd'] for r in c if r.get('model') == m]
    print(m, len(x), round(statistics.median(x), 3))
print('API this month:', round(models.spent_this_month(), 2))"
```

Other tools on the same computer that call `models.py` share the queue and the log.

## The manual workflow

The manual workflow runs the whole design with a person (or any model, through any interface) answering, and no model calls from the engine. It is also how to see what a live run would send.

1. **Write requests.** `run` (dry) writes the next request; `run --live --generator manual --hypotheses N` writes N, each with its cell, condition and metadata exactly as a live run would plan them:

   ```
   x0001_new: request written to .../inbox/x0001_new.md (about 1,041 tokens), not sent; an answer saved beside it as x0001_new.answer.md is taken in by `collect`
   ```

   Two files per request: `NAME.md` (the text) and `NAME.meta.json`. The proposer is recorded as "by hand".

2. **Answer.** Give `NAME.md` to whoever answers, and save the whole answer as `NAME.answer.md` beside it. The answer must follow the request's format: a ```` ```json ```` block with the record, then a ```` ```python signal ```` and ```` ```python detector ```` block (for a recovery), or the roles the record needs.

3. **Collect.** `collect` takes in every answer not yet taken, tests each, and writes `NAME.taken`. An unreadable or refused answer is recorded as failed at stage `answer`, `guard` or `feasible`; nobody is asked again.

4. **Fix and retake.** If the engine failed to read an answer it should have read (or a fixed `feasible()` would now accept it), fix the engine or the domain, or correct `OUT/hypotheses/NAME/answer.md`, and `retake NAME`. Retake takes the saved answer in again with its original request and metadata.

5. **Follow-ups by hand.** Hand-answered hypotheses owe only their independent version (lessons and critics are owed only by a model's hypotheses). The next live run asks it, or write it by hand: save the answer as `ID.independent.answer.md` with `ID.independent.meta.json` containing `{"request": "independent", "of": "ID"}` and `collect`. Lessons and critics can be taken in the same way with `"lessons"` or `"critic"`. The request texts come from the engine:

   ```python
   import engine
   e = engine.Engine("DOMAIN.py")
   row = next(r for r in e.register() if r["id"] == "x0001_new")
   print(e.independent_request(row))      # or e.lessons_request(row), e.critic_request(row)
   ```

   A critic collected by hand is noted in the register but not kept under `OUT/notes/`, so later requests do not see its text among the critics' notes.

Do not interleave manual and live runs on the same project with requests still waiting in the inbox: both number requests from the hypothesis folders, so a live run would take the number of a request waiting in the inbox.

## Running a first live cell safely

1. **Check the domain on its own.** `seed` passes, and its controls show no gap (a seed that plants nothing should say "no gap"). `register` reads as expected.
2. **Read a request.** Run `run` (dry) and read `OUT/inbox/x0001_KIND.md` whole: the brief is what the models will know of the project. Check its size (printed in tokens). Note that this freezes cell 0.
3. **Check the limits.** `python models.py` shows the week's reading and the stop in force. For the API, check `models.spent_this_month()` against the cap. Check that `claude -p` is signed in with the account you mean to spend.
4. **Check `ready()`.** If the domain defines one, it is called at the start of every live run; make sure it passes.
5. **Start one cell, under a job runner.** A cell takes a while (minutes a call, plus each test), so start it where it outlives the session:

   ```bash
   python engine.py --domain DOMAIN.py run --live --hypotheses 4      # 2 x len(PROPOSERS)
   ```

   The first live run also asks every owed follow-up first, the seeds' independent versions included.
6. **Read what came back.** `register` for the outcomes; `hypotheses/x000N_*/answer.md` and `request.md`; `notes/critic_0004.md`; the last rows of `calls.jsonl` for what was spent and the new weekly reading.
7. **Then go on in whole cells**, `--hypotheses` a multiple of `2 x len(PROPOSERS)`. A run that stops part way leaves its cell frozen; the next run completes it with the same task and memory.

To stop a run, stop its process. The worker dies with the engine (`setpriv --pdeathsig` and `unshare --kill-child`), the lock is released (or, after a hard kill, broken after 120 seconds), stored blocks resume where they stopped, and owed follow-ups are asked by the next live run.

## Measuring whether memory helps

The design exists so that this can be measured from the records. Everything needed is in each register row's `idea`: `cell`, `position`, `kind`, `memory`, `proposer`, `memory_sha`; and in its `outcome` and `measures`.

Rules for a fair comparison:

- Compare `full` with `none` on `new` requests only. Other kinds show parents (`parents`), and replication cells give each request a different task.
- Use complete cells only: every position from 0 to `2 x P - 1` present. A failed call leaves a gap; its pair has no partner.
- Count every request, including answers that could not be read or were refused: whether a proposer with memory writes usable answers more often is part of the answer. Report them apart from tested failures.
- Leave out hypotheses with `superseded_by` (their copy stands for them).
- Pair within a cell: the same proposer and task, with and without the register. With `--model` overriding the proposers, or by-hand answers (all "by hand"), pairs by proposer are not defined; compare totals only.
- Projects with `MEMORY = "register"` contribute nothing.
- The memory grows over time, so `full` early and `full` late are different treatments. Looking at the trend by cell number is worth doing; `memory_sha` and `request.md` show exactly what each request saw.

A script that does this (run from the engine checkout):

```python
"""Does the register help? python memory.py DOMAIN.py"""
import collections
import sys

sys.path.insert(0, "research")
import engine

e = engine.Engine(sys.argv[1], say=lambda *a, **k: None)
P = len(e.d.PROPOSERS)
NOT_TESTED = {"answer", "guard", "feasible"}


def gap(r):
    return bool(r.get("measures", {}).get("gap"))


rows = [r for r in e.register()
        if isinstance(r.get("idea"), dict) and "cell" in r["idea"] and "memory" in r["idea"]
        and not r.get("notes", {}).get("superseded_by")]
cells = collections.defaultdict(dict)
for r in rows:
    cells[r["idea"]["cell"]][r["idea"]["position"]] = r
complete = sorted(c for c, got in cells.items() if set(got) == set(range(2 * P)))

# Outcomes by memory condition, "new" requests of complete cells only
table = collections.defaultdict(collections.Counter)
for c in complete:
    for r in cells[c].values():
        if r["idea"]["kind"] != "new":
            continue
        t = table[r["idea"]["memory"]]
        t["requests"] += 1
        t["not tested (unreadable, refused)"] += r.get("failed_stage") in NOT_TESTED
        t["failed in testing"] += r.get("outcome") == "failed" and r.get("failed_stage") not in NOT_TESTED
        t["gap in the main class"] += gap(r)
        t["gap confirmed independently"] += any((r.get("measures", {}).get("independent_gap") or {}).values())
for m, t in sorted(table.items()):
    print(f"{m:>5}: {dict(t)}")

# Paired: the same proposer, the same task, with and without the register
better = worse = same = 0
for c in complete:
    by = collections.defaultdict(dict)
    for r in cells[c].values():
        if r["idea"]["kind"] == "new":
            by[r["idea"]["proposer"]][r["idea"]["memory"]] = r
    for pair in by.values():
        if set(pair) == {"full", "none"}:
            a, b = gap(pair["full"]), gap(pair["none"])
            better += a and not b
            worse += b and not a
            same += a == b
print(f"{len(complete)} complete cells of {len(cells)}; pairs where only 'full' found a gap: {better}, "
      f"only 'none': {worse}, both or neither: {same}")
```

The paired counts are the ones to test: under no effect of memory, pairs that differ are equally likely to favour either side, so a sign test (a binomial test of `better` out of `better + worse` at one half) is the simplest honest test. A gap is a screening result, not evidence of anything real, so a difference in gaps is a difference in what proposers write, not in discoveries. Other measures worth comparing the same way: unreadable or refused answers, `silent` detectors, how often an idea repeats one in the register (only `full` could know), and the critics' plausibility. With a handful of cells nothing will be significant; the design is there so that the answer accumulates.
