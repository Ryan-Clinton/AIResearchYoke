# Contributing

Issues and pull requests are welcome. A few things matter more here than in most projects.

**The engine's code is part of what stored results rest on.** A change to `research/worker.py` changes the
key of every stored trial and baseline, so every project that uses the engine reruns them, which can be days
of computer time; a change to `engine.py`, `stats.py` or `guard.py` makes every project test its seeds again.
Projects run the engine from a live checkout, so these changes land between a project's cells, never during
one. Changes to those files are made one at a time, with the reason and
the evidence in the commit message, and never mixed with tidying. Documentation, tests, `final.py`,
`models.py`, `jobs/` and `agents/` are not part of the key.

**The tests are the specification.** A change comes with a test that fails without it. The sandbox
tests run hostile code on purpose: a change that makes one of them pass by weakening what it attacks is
not a fix.

**Evidence rules are not loosened to make a result pass.** Thresholds, control splits, gates and the
final test change only when stored scores show the rule itself is wrong. The project's history has
three such changes (the block split, the crossed split, calibrating stricter than the target rate), each
decided from stored results before any new model calls.

**Running the checks:**

```bash
(cd research && python -m pytest)      # the engine, a few minutes; the rest run from the repository root
python -m pytest agents/tests          # claude-link's addressing, from the repository root
python -m pytest hub/tests             # the hub, offline
python -m pytest jobs/tests            # cj, in a throwaway project and register (about two minutes)
```

Files and test output go in the repository's `.cache/`, never in `/tmp`.
