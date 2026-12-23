# What you can research with it

The engine knows nothing about comets, radio or markets. Everything it knows about a subject comes from two
files a project writes: a **domain** (settings, a brief for the models, the gates a result must pass) and an
**adapter** (how to load a piece of data, rearrange it so the sought thing cannot be there, plant a known
example, and run the project's existing method). Everything else is the same for every subject: the models
proposing, the sandbox, the controls and statistics, the gates, the register, the memory, and the agent
operations around them. This page is about which research problems fit that shape, and which do not.

## What a problem needs

Four things. If you can answer all four for your data, the engine can test models' ideas on it.

| Need | The question to answer | Comets | Radio | Markets |
|---|---|---|---|---|
| **Blocks** | What unit of data is loaded at once, and counted by every statistic? | 16 consecutive coronagraph pictures (4 hours) | one star's six-look ON/OFF cadence, one frequency slice | one quarter of trading (candles on a list of coins) |
| **A baseline** | What method do you already use, which an idea has to beat? | the production comet pipeline | the standard narrowband search | random entry, with the strategy's own trades |
| **Controls** | How can a block be rearranged so the sought thing cannot be there, while everything else stays as it was? | pictures reordered in time, or mirrored or turned and run backwards, so a moving comet's path breaks while stars still drift as in the sky | wrong choices of which three of the six looks were ON the star | (strategies are judged against random entry instead) |
| **A way to plant, or a measure** | Can a known example be added at a chosen strength? Or, is there one number whose real-versus-control difference matters? | synthetic comets on Kreutz paths | synthetic drifting lines | (a project kind of its own: a strategy is scored, not planted) |

Three ways of asking are built in, and a project can add its own:

- **Recovery** (plant and detect): does a model's detector find planted examples that the baseline misses, at
  thresholds set on controls? This is the main kind, and the one with the most machinery: screening, held-out
  false rates, independent plantings, a reference signal written by the project.
- **Observation**: does one measured property of the real data differ from the same property on controls?
  Nothing is planted.
- **A project's own kind**: the project names the code roles a hypothesis must supply and writes the function
  that evaluates them. Tradingbots uses this: a strategy supplies `entries.py` and `exits.py`, and the project
  scores it against random entry, by market class, with a significance bar that rises with the number of
  strategies tried.

Everything else (models proposing, the sandbox, the register, counting attempts, memory, the final test, the
hub, `cj`) works the same way for all three.

## Where the pattern applies

These are illustrations, not deployments. None has been built; each would need its own adapter, data and
judgement about controls. They are here to show how a research question maps onto the four needs above.
The three that have been built are in [results.md](results.md) and [evidence/](evidence/).

| Field | A question | Block | Baseline | Controls | Plant |
|---|---|---|---|---|---|
| Seismology (the worked example in [the new-domain guide](guides/new-domain.md)) | small earthquakes too faint for any one station | one hour of eight stations | per-station STA/LTA trigger | each station shifted in time by a different amount | a small event arriving at every station in turn |
| Gravitational-wave or particle-detector physics | coincident events below single-detector thresholds | a stretch of several detectors' data | the existing trigger | time slides between detectors (a long-standing method in the field) | a simulated waveform injected into every detector |
| Epidemiology | outbreaks that surveillance alerts miss | a region's weekly case counts for a season | the current alert algorithm | weeks permuted, or regions swapped | a synthetic outbreak added to the counts (how alert algorithms are evaluated) |
| Engineering | early signs of a mechanical fault | one machine-day of vibration data | an RMS or envelope threshold | segments reordered so slow changes cannot build up | a simulated fault signature at a chosen amplitude |
| Climate science | breakpoints or trends in station records | one station's series | the homogenisation method in use | years shuffled within the record | a synthetic step or trend (as homogenisation benchmarks do) |
| Cybersecurity | intrusion patterns that existing rules miss | one host-day of logs | the rule set | timestamps shuffled per host, which breaks sequences | a synthetic attack trace |
| Genomics | enrichment a standard caller misses | one chromosome region per sample | the standard peak caller | sample labels permuted | spiked-in synthetic reads |
| Chemistry and materials (a project kind) | a structure-property relation that beats an existing model | a set of compounds | the existing predictive model | property labels scrambled (y-scrambling, a standard check) | (scored on held-out compounds, not planted) |
| Machine learning (a project kind) | a training change that beats the current recipe | one dataset and seed | the current recipe | labels shuffled, to show what chance gives | (scored on held-out splits, with the final test on a sealed one) |
| Economics (as Tradingbots does) | an effect around events | one period | a placebo or naive model | placebo event dates | (scored, not planted) |

## What does not fit, or not yet

- **Experiments in the physical world.** The engine tests ideas on data that already exist. It does not run a
  laboratory, a telescope or a survey; a project can feed new data in as it arrives, but the loop from
  hypothesis to new measurement is not built.
- **Problems with no baseline and no controls.** If there is no existing method to beat and no way to make
  data where the sought thing is absent, the engine has nothing to measure an idea against. Most pure
  mathematics is here: a counterexample search has no noise and no controls.
- **Literature-led questions.** Choosing an important question, reviewing what is known and writing a paper
  are not what this engine does. It tests hypotheses; a person or another system chooses what is worth
  testing and writes the brief.
- **Data that will not fit a block in memory**, unless the adapter can serve views of it piece by piece.
- **Native Windows.** The sandbox needs Linux user namespaces (WSL works).

## What the engine supplies and what you supply

| The engine (the same for every subject) | Your domain and adapter |
|---|---|
| Asking models for hypotheses, in balanced cells, with and without the register | The brief: what you are looking for, in your words |
| Refusing code before it runs; running it sandboxed, blind to which data are controls | Loading a block; the control arrangements |
| Thresholds set on controls; false rates on held-out controls, with exact bounds | What counts as a detection; the target false rate |
| The gap rule; independent planting code from a second model | Which classes must show a gap, and where it must replicate |
| The reference gate, run on your plantings | The reference signal: what the real thing looks like |
| Counting every hypothesis tried, so bars can rise with it | A project kind's own evaluation, if you use one |
| The register, memory, lessons checked against measurements | The baseline: your existing method |
| The sealed final test's ledger and budget | Which data are sealed, and keeping other code away from them |
| `cj`, `claude-link`, the hub and the working rules | Your sessions, machines and budget |

To start: [the new-domain guide](guides/new-domain.md) builds a complete domain for seismic data from nothing,
and [getting-started.md](getting-started.md) runs the example in a minute.
