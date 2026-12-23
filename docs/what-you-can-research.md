# What you can research with it

AIResearchYoke runs computational research: models propose a hypothesis and write the code that tests it,
and the project's own trusted code decides what the result means. The engine knows nothing about any subject.
Everything it knows comes from two files a project writes: a **domain** (settings, a brief for the models,
what an experiment is and what counts as a result) and an **adapter** (how to load a piece of the project's
data and hand it to the models' code).

If your research question can be put as "here is some data or a problem set; propose code that does X; here
is how we score X against what we already have", the engine can run it.

## Two ways to define an experiment

### Built-in experiments

Three kinds come ready-made; the first two carry the most machinery:

- **Recovery** (plant and detect): does a model's detector find known examples, planted into real data at a
  range of strengths, that the project's existing method misses? Thresholds are set on **controls** (the data
  rearranged so the sought thing cannot be there), false rates are measured on held-out controls, a second
  model writes independent plantings, and the project's own reference signal has the last word. For this the
  adapter also supplies the controls, a planting check and the existing method (the **baseline**).
- **Observation**: does one measured property of the real data differ from the same property on controls?
  Nothing is planted.
- **Reasoning**: an argued idea with no code. A critic can mark it argued or argued against, never supported:
  agreement is not evidence.

The three deployments so far use these, and one kind of their own.

### Your own kind of experiment

A domain can define any number of experiment kinds of its own (`EXPERIMENTS` in
[the domain reference](reference/domain.md#experiments)). For each, it names:

- **the code roles** a hypothesis must supply: files the model writes, each defining one function (an
  algorithm's `solve`, a strategy's `entries` and `exits`, a model's `predict`, a heuristic's `choose`);
- **an `evaluate` function**, the project's own trusted code, which runs those roles on the project's data in
  the sandbox (`engine.call_blocks`, on every control arrangement or, with `controls=False`, on none) and
  returns the outcome and any measurements to keep.

No planting, no baseline function and no particular statistics are required: the evaluation is whatever the
project's science needs. Tradingbots uses this: a strategy supplies `entries.py` and `exits.py`, and the
project scores it against random entry, by market class, with a significance bar that rises with the number of
strategies tried.

**What a custom kind keeps, and what it must supply.** It keeps everything that is not about planting: the
models proposing in balanced batches, the guard and the sandbox around every line of model code, the count of
hypotheses tried (handed to `evaluate`), the register and its memory, the sealed final test, and the agent
operations. It does not get thresholds on controls, independent plantings or the reference gate for free:
those are built for recovery. A custom evaluation is as rigorous as the project writes it, and the
[final test](guides/final-test.md) is where a custom kind's candidate is confirmed.

## Potential applications

These are illustrations, not deployments: none has been built, and each would need its own adapter, data and
evaluation. They show how different kinds of research map onto the engine. What has been built is in
[results.md](results.md) and [evidence/](evidence/README.md).

### Your own kind of experiment: propose code, score it

| Field | A question | A block (one unit of data) | What the model writes | What `evaluate` measures, against what |
|---|---|---|---|---|
| Algorithm discovery | a faster or better algorithm for a known problem | a set of problem instances | `solve(instance)` | correctness on every instance, then cost or quality against the best known algorithm, on held-out instance sets |
| Operations research and logistics | a scheduling or routing heuristic that beats the current one | a day of orders, vehicles and constraints | `plan(day)` | constraint violations (must be none), then cost against the heuristic in use, across many days |
| Computational mathematics | a counterexample to a conjecture, or a construction beating a known bound | a range of the search space | `search(range)` returning candidates | exact verification of each candidate by trusted code; nothing a model claims counts until verified |
| AI and machine learning | a training, prompting or memory technique that beats the current recipe | a dataset and seed | the change, as code | held-out score against the current recipe over several seeds, with shuffled labels to show what chance gives |
| Predictive modelling (materials, chemistry, biology) | a structure-property relation an existing model misses | a set of compounds or samples | `predict(features)` | error on held-out samples against the existing model; labels scrambled (y-scrambling) as the control |
| Simulation-based engineering | a design rule that improves a simulated system | a batch of simulation cases | `design(spec)` | the simulator's verdict (trusted code) against the current design, on cases held back |
| Energy systems | a storage or demand strategy that cuts cost | a month of load and price data | `dispatch(hour)` | cost and constraint violations against the current strategy, month by month |
| Economics and social science | which of two explanatory models fits existing data better | a period or a cohort | `model(data)` | out-of-sample fit against the incumbent model; placebo periods as controls |
| Software engineering | a change that makes a program faster without breaking it | a benchmark suite | a patch or a function | the test suite (must pass), then timing against the current code, repeated |
| Education and psychology | which explanation of an effect in an existing dataset holds up | a study's records | `predict(record)` | held-out fit of competing explanations; shuffled conditions as controls |

### Built-in recovery: find what an existing method misses

| Field | A question | Block | Baseline | Controls | Plant |
|---|---|---|---|---|---|
| Seismology (the worked example in [the new-domain guide](guides/new-domain.md)) | small earthquakes too faint for any one station | one hour of eight stations | per-station STA/LTA trigger | each station shifted in time by a different amount | a small event arriving at every station in turn |
| Detector physics | coincident events below single-detector thresholds | a stretch of several detectors' data | the existing trigger | time slides between detectors | a simulated waveform in every detector |
| Epidemiology | outbreaks that surveillance alerts miss | a region's weekly case counts for a season | the current alert algorithm | weeks permuted, or regions swapped | a synthetic outbreak added to the counts |
| Engineering monitoring | early signs of a mechanical fault | one machine-day of vibration data | an RMS or envelope threshold | segments reordered so slow changes cannot build up | a simulated fault signature |
| Climate records | breakpoints or trends in station series | one station's series | the homogenisation method in use | years shuffled within the record | a synthetic step or trend |
| Cybersecurity | intrusion patterns that existing rules miss | one host-day of logs | the rule set | timestamps shuffled per host | a synthetic attack trace |

### The demonstrated three

| Deployment | Kind | Block | Baseline |
|---|---|---|---|
| Sungrazing comets | recovery | 16 consecutive coronagraph pictures (4 hours) | the production pipeline; controls reorder pictures in time, or mirror or turn them and run them backwards, so a moving comet's path breaks while stars still drift as in the sky |
| Radio technosignatures | recovery | one star's six-look ON/OFF cadence, one frequency slice | the standard narrowband search; controls are wrong choices of which looks were ON the star |
| Market strategies | its own (`strategy`) | one quarter of trading on a list of coins | random entry with the strategy's own trades |

## What does not fit, or not yet

- **Experiments in the physical world.** The engine tests ideas on data and computations that exist. It does
  not drive a laboratory, a telescope or a survey; new data can be fed in as they arrive, but the loop from
  hypothesis to new measurement is not built.
- **A question with no way to score an answer.** If the project cannot write trusted code that says how good
  a proposal is, there is nothing for the engine to measure.
- **Choosing the question, reading the literature, writing the paper.** The engine tests hypotheses. People,
  or another system, decide what is worth testing and write the brief.
- **Model code that needs threads, the network or files.** Model code runs single-threaded, offline and
  without file access; its inputs come through the adapter's view.
- **Native Windows.** The sandbox needs Linux user namespaces (WSL works).

## What the engine supplies and what you supply

| The engine (the same for every subject) | Your domain and adapter |
|---|---|
| Asking models for hypotheses, in balanced cells, with and without the register | The brief: what you are looking for, in your words |
| Refusing unsafe code before it runs; running it sandboxed, blind to which data are controls | Loading a block and giving the models' code its view |
| For recovery: thresholds on controls, held-out false rates, the gap rule, independent plantings, the reference gate | For recovery: controls, the baseline, the reference signal |
| For your own kinds: running each role on every block and control, and keeping what `evaluate` returns | For your own kinds: the roles and the `evaluate` function |
| Counting every hypothesis tried, so bars can rise with it | What counts as a pass, given that count |
| The register, memory, lessons checked against measurements | |
| The sealed final test's ledger and budget | Which data are sealed, and keeping other code away from them |
| `cj`, `claude-link`, the hub and the working rules | Your sessions, machines and budget |

To start: [getting-started.md](getting-started.md) runs the example in a minute; [the new-domain
guide](guides/new-domain.md) builds a complete recovery domain from nothing; the
[domain reference](reference/domain.md#experiments) has a minimal custom kind.
