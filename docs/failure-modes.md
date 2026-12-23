# The six failure modes, and what answers each here

Trehan and Chopra, [Why LLMs Aren't Scientists Yet: Lessons from Four Autonomous Research
Attempts](https://arxiv.org/abs/2601.03315) (Lossfunk, 6 January 2026), built a six-agent research
pipeline (Gemini 2.5 Pro for the agents, Claude Code for implementation) and ran it on four ideas. Three
failed and one was accepted at Agents4Science 2025. They name six failure modes and four design
principles: start abstract and ground later, verify everything, plan for failure and recovery, and log
everything.

This project reached the same list from the other direction. It was not designed against the paper. It
grew from daily use of agent sessions on real data (coronagraph images, radio spectra, market
candles) and finding, one incident at a time, that every judgement left to the model eventually went
wrong. Each answer below is code, not an instruction to the model, because instructions are what failed.
The dates are when the problem showed itself and the fix went in.

## 1. Bias toward training-data defaults

*The paper: models "consistently defaulted to popular alternatives from their training data" and
"overrode explicit instructions with presumably memorized training patterns".*

- **The brief states facts of the data, measured, and prescribes no method.** On 23 December 2026
  SungrazerYoke's brief had been nudging proposers towards long image stacks, the textbook approach. Two
  long-stack ideas in a row were stopped by the project's reference. The project then measured the comets
  its pipeline really misses (seen in 0 to 8 pictures, median 3), and the brief now states that and
  nothing about how to search.
- **Requests rotate through viewpoints and assumptions** that the project writes (`VIEWPOINTS`,
  `ASSUMPTIONS`), so a batch of proposals isn't ten versions of the most familiar idea.
- **Two model families propose** (Opus and Sonnet by default), balanced in every batch.
- **What the sandbox allows is stated, not discovered.** `scipy.fft` starts threads, which the sandbox
  forbids; `numpy.fft` doesn't. The brief says so, rather than leaving the model to reach for the library
  it has seen most.

## 2. Implementation drift

*The paper: "systematic deviation from original research specifications toward simpler, more familiar
solutions when AI systems encounter technical complexity or execution barriers".*

- **The model writes the hypothesis, never the harness.** Its code fills named roles (what to plant, how
  to detect it). Loading data, controls, thresholds, scoring and gates are the project's code and the
  engine's, and the model has no way to change them. A detector that quietly simplifies itself is still
  scored against the same controls and the same baseline.
- **An independent version.** When a hypothesis shows a gap, a second model is given only its words, not
  its code, and writes its own planting code (`signal.py`); the original detector must still show the gap on
  those plantings where the project requires it. A detector that wins only on the shapes its own author
  planted does not survive. The detector itself is not re-written: this is independent injection, not an
  independent replication of the whole experiment.
- **The planting is checked.** The adapter's `verify` confirms that what a hypothesis planted is what it
  said it planted. SungrazerYoke's x0059 (22 December) planted a comet 167 degrees from the lane it
  described; the check failed it before anything was measured.
- **A detector that finds nothing anywhere is flagged as broken, not weak.** SungrazerYoke's x0063
  (23 December) returned no detections on real data or on any control. Its code had six silent exits. The
  engine now records that as "silent", and the project ran a traced copy to find which exit fired.

## 3. Memory and context degradation

*The paper: over long tasks, agents "lost track of previous decisions, established configurations, and
completed work".*

- **The state is on disk, never in a context window.** The register holds every hypothesis and its
  outcome; the ledger holds every measurement with the code hashes and commit that produced it; `cj`
  holds every job, its log and what is queued after it. A session that restarts, or is summarised, reads
  these rather than remembering.
- **A request is fixed when its batch begins.** Each cell of requests records its task, its memory text
  and its parents as they were at its first request, so results arriving mid-batch change nothing in it.
- **Results are keyed by everything that could change them**: the hypothesis's code, each data file's
  SHA-256, the adapter, the engine's code, limits, interpreter and sandbox. A run interrupted after six
  hours resumes at the blocks not yet kept, and a change reruns exactly what it touches. No one has to
  remember what has been done.
- **The working rules start from "check how things stand now"**: a summary, a note or the agent's own
  earlier message is a claim to check against the files, the jobs list and the clock
  ([agents/working-rules.md](../agents/working-rules.md)).

## 4. Overexcitement and the eureka instinct

*The paper: "The models consistently reported success despite clear failures and overstated the
significance of their research contributions."*

- **Outcomes are written by the engine.** A hypothesis's outcome comes from its measurements: "gap",
  "no gap", "screened out", "gap, but its false rate failed in clean". No outcome says "validated" or
  "discovered".
- **A model's own account is checked against two numbers.** After a test the proposer states the
  outcome and the strengths with a gap, then writes its lessons. The lessons are shown to later proposers
  only if those two structured fields match the measurements, and then labelled as interpretation,
  provisional and untested: any other number or cause the lessons mention is not checked.
- **A pass is a lead, not a result.** SignalSearchYoke has 25 hypotheses with a gap over its own
  search. Every lead checked so far either lies inside a known band of human radio interference
  (satellite navigation, air-route radar, Iridium) or was closed on inspection as the receiver's gain
  drifting. The register calls them "leads (exploratory)", and nothing has been claimed.

## 5. Insufficient domain intelligence

*The paper: plans "ignored the mathematical and conceptual hurdles", and agents lacked "judgment about
experimental validity thresholds".*

- **The expert's method is the baseline.** Every detector is compared with the project's own method, each
  thresholded by the same rule on the same controls for the same target false rate. A gap means doing better than what the project already does, not
  better than nothing.
- **A reference signal the project writes.** A detector can win on shapes it planted itself while finding
  nothing anyone wants. SungrazerYoke (18 December 2026) had four gaps on self-chosen faint shapes, none
  of which would have added a reported comet. Now every detector with a gap is also run on the
  project's own plantings, modelled on the real missed comets, and can be required to work there.
- **A feasibility check before any data are touched.** The project can refuse a proposal that cannot be
  judged at all (Tradingbots: too few trades in a block to tell an edge from luck). A refused proposal is
  asked once more, told why.

## 6. Weak scientific taste

*The paper: models "consistently failed to recognize fundamental flaws in experimental design and
statistical methodology", for example a run with a single seed.*

- **Thresholds are never tested on the data that set them.** The detector's threshold is set on
  calibration controls; its false rate is measured on held-out controls, with exact Poisson bounds and a
  verdict of "shown", "failed" or "insufficient".
- **The split itself was found wanting, twice, and changed by measurement.** On 19 December 2026
  SignalSearchYoke found thresholds set on ten blocks of one star let 39 to 45 of 120 runs of other blocks
  over, against a target of 12; the engine gained a split by block. On 22 December SungrazerYoke showed
  that with ten blocks the block split moves the threshold by a standard deviation, and the engine gained
  a crossed split (each half sets the threshold the other half tests). Both were decided from stored
  scores before any live batch switched.
- **The blocks tested must stand for the whole class.** Sorting test blocks by name once made every test
  block one star's (19 December). Projects now interleave sources, sites or dates.

**How far each is answered.** The mechanisms above answer drift, overexcitement and statistical rigour in
code. Bias toward familiar ideas and thin domain knowledge are answered only in part (rotating viewpoints and
assumptions, the project's reference signal and measurements fed in as facts): the models still propose
what they propose. Taste in the paper's wider sense, choosing which question is worth asking, is not
answered at all: the project's people write the brief.

## And one the paper's list doesn't name: how many things were tried

The more hypotheses are tried, the likelier one passes by chance. The engine counts every hypothesis
tried, per kind and per class, from the register (screened-out ones included, since a screen is a draw
from the same pool), and gives that count to the project's acceptance rule so the bar can rise with it.
The final test (`final.py`) runs once per candidate on sealed data, under a budget of tests declared
before the first candidate arrives, at alpha divided by that budget. It refuses a changed candidate, a
second test, or a changed budget. It computes the test's power before a candidate is frozen, so a test
isn't spent on an answer known in advance, and it records every accidental read of sealed data
(Tradingbots lost two sealed months to a 60-day warm-up that reached into them).

## The paper's four principles, here

| Principle | Here |
|---|---|
| Start abstract, ground later | The brief gives facts of the data and the goal; viewpoints and assumptions rotate; a project's own measurements are fed in as facts once they exist |
| Verify everything | Guard, sandbox, planting check, controls, held-out false rate, independent version, reference signal, final test. Each is code |
| Plan for failure and recovery | Results resume block by block; locks are leases that die with their holder; `cj` queues what follows each job and wakes the agent when one fails |
| Log everything | Register, ledger, provenance keys, every request's text and every answer kept beside it; failures and negative results kept as data |

The paper also calls for "records of failed attempts and the 'negative space' of why obvious approaches
don't work". The register is that record: 136 entries across three domains, each with its
measurements, most of them failures, all readable by the next proposer. Whether reading it makes
proposals better is measured (half of each batch is asked without it) rather than assumed. There are not
yet enough results to say.
