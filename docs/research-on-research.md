# Research on research: does the register make proposals better?

Most systems that give AI agents a memory of past work assume it helps. This engine is built to find out.
In the default mode (`MEMORY = "balanced"`), every batch of requests (a **cell**) asks each proposing model the
same task twice: once with the register of every earlier result, failures included, and once without it. A
project with few tries to spend can set `MEMORY = "register"`, and every request then sees the register; the
market deployment does, so it adds nothing to this measure. Only cells of `new` requests give the clean
comparison: other kinds of request show both halves the parent hypotheses they build on. The two halves differ in nothing else, so
comparing them measures what the memory is worth.

## How a cell is built

- **Balanced.** A cell has `2 x len(PROPOSERS)` requests: each model, with and without the register
  (`MEMORY = "balanced"`, the default). Neither the model nor the task is tied to the memory condition.
- **Frozen at its first request.** The cell's task, viewpoint, assumption, parents and the memory text are
  written to `OUT/cells/CCCCC.json` before anything is asked, so results that land mid-cell change nothing
  in it: the last request sees the memory the first one saw.
- **Shuffled, reproducibly.** The order of conditions is shuffled with a generator seeded by the cell's
  number, and recorded, so position in a cell is not tied to a condition.
- **Measured by the same evaluation.** Every proposal, in either condition, goes through the same guard,
  sandbox, controls and gates; the outcome is the engine's, not the model's.
- **Recorded per request.** Each hypothesis keeps its `memory` (`full`, `none`, or `parents` when the task
  itself needs the parent hypotheses), its proposer, its request text and the request's hash.

`full` against `none` on `new` requests is the clean comparison: the same task, the same model, and the only
difference the register. [guides/live-runs.md](guides/live-runs.md#requests-cells-and-memory) has the detail.

## Questions it lets a project ask

- Do proposals made with the register reach a gap, survive the reference or pass the gates more often?
- Do they repeat ideas that already failed less often, or merely rephrase them?
- Does a register full of failures anchor models on its own approaches, narrowing what they propose?
- Do different models gain differently from the same memory?
- Is the register worth its cost: results per call, when its text makes every request larger?

Each answer would be useful either way. A finding that memory does not help, or helps one model and not
another, matters as much to anyone building research agents as a finding that it does.

## Where it stands

Not answered yet. On 23 December 2026 the comet and radio deployments had 23 `new` requests with the register
and 24 without (comets 14 and 15, radio 9 and 9). That is too few to compare outcomes that are mostly "no gap".
The comparison also has known imperfections, listed in [limitations.md](limitations.md): some request kinds
give the no-register side the parent records they need, earlier proposals in a cell are shown to later ones
in both conditions, and the market deployment runs every request with the register (`MEMORY = "register"`),
so it adds nothing. A fair analysis fixes its outcome measure, cost measure and model and cell structure
before looking at the results.

The design is in place and the records accumulate with every cell; the answer will come from them.

## In practice

Terminal-style reconstructions of real exchanges, redrawn word for word from the saved sessions; [the showcase](showcase.md) has all fifteen, by capability.

<img src="img/conversations/a-negative-result-and-its-power.png" alt="A negative result, with what the test could and could not detect" width="640">

**A negative result, with what the test could and could not detect.** The first trading campaign found no strategy worth taking further; the session works out how large an edge the test could see, and recommends no more model spending that weekend. **Outcome:** no strategy found, and the size of edge the test could have seen worked out. **Verified by:** Tradingbots commit c8ead8c: 'First live research cell: one refused, three tested, no candidate; what the bar can and cannot see'. **Limits:** The hub's request said 'Don't loosen the bar'; the session kept it on that instruction. It also found and reported three faults in the run. [As text](../tools/pictures/pictures.md#15-a-negative-result-with-what-the-test-could-and-could-not-detect) · [in the showcase](showcase.md#a-negative-result-with-what-the-test-could-and-could-not-detect)
