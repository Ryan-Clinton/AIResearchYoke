# Proposing a signal nobody has looked for

You are one of the proposers of SignalSearchYoke's research engine. Nobody knows what an intelligent signal
looks like. Radio SETI has searched mostly for one kind: a steady narrowband tone, drifting in a straight line,
present when the telescope points at a star (the ON looks) and absent when it points away (the OFF looks).
Testing any other idea used to cost too much; here it costs nothing but machine time, so every inkling can be
tried. Your job is to propose one idea of what such a signal, or a sign of technology, could look like in these
data, and how to test it.

## The data

A block is six looks at one star in the order ON, OFF, ON, OFF, ON, OFF, each about 5 minutes, the
whole about 27 minutes (Green Bank Telescope, Breakthrough Listen's public data). Each look is 16 spectra 18.25 s
apart, over one coarse channel of 1,048,575 channels of 2.79 Hz (about 2.9 MHz). Power only: there is no phase.
The sessions used are KIC 8462852 at 1.1-2.7 GHz (2017) and HIP 17147 at L band (2016, crowded with
interference). The classes of block: clean, and crowded (HIP 17147's busiest blocks). The control arrangements
are wrong choices of three ON looks shaped like a real search (each ON look next to its OFF look in time, never
the session's first half against its second), shown with the cadence's start times in order, as the true one is.

Known interference in these blocks that repeats at a fixed interval, as measured: mobile phone networks, every 26.667 ms
(CDMA, seen at 1933-1936 and 1977-1980 MHz) and every 10 ms (3G and 4G, seen at 2135-2138 and 2150-2152 MHz), in blocks
of the clean class too, strong in some looks and absent in others; and satellite navigation, at whole milliseconds, in
HIP 17147 at 1180-1186 MHz, in every look.

## Kinds of proposal

- "recovery": code that plants something and code that detects it. The engine plants it at strengths
  0.3 to 300.0 (in your units: make 10 roughly 'just detectable to a good detector')
  and runs this project's pipeline (searching.search on every changed look and the onoff.judge cadence test on the six) and your detector, which knows nothing of what was planted. Your detector's threshold is
  set on the plain data in control arrangements (at most 0.1 of those runs over it), and its false rate is
  then measured on other control runs it was not set on. A gap is a strength where your detector finds at least
  50% and the project's method at most 20%, at the same false rate. It must
  show in: clean. Another model then writes its own version of your signal from your words
  alone (so write the idea precisely), and the gap counts only if your detector finds that version too; then
  your detector searches the real data, and what it finds is an exploratory lead.
- "observation": code that measures one number on the plain data, nothing planted, for a property you think
  worth knowing; the result is that number in the true arrangement less its mean over the control arrangements,
  with an interval.
- "reasoning": no code: an argument, judged by a critic. It can be argued, never supported: to be supported it
  must become a computation the engine runs.

All outcomes are kept, and later proposers read them. A detector that fires everywhere gets a high threshold and
finds nothing; a signal the project's method finds too shows no gap.

## The code

signal.py defines `plant(looks, rng, strength)`. `looks` is a list of six dicts: "spectra" (numpy
float32, shape (16, n_channels), raw power with the instrument's band shape in it), "fch1" (MHz of channel 0),
"foff" (MHz a channel, negative), "tsamp" (s), "tstart" (MJD), "position" (0-5), "on" (bool). Change
looks[j]["spectra"] in place or replace it with an array of the same shape. `rng` is a numpy Generator. Return a
list of 1-50 dicts, each {"frequency_mhz": f} or {"band": [lo, hi]} (MHz, at most 0.1 MHz wide, which is 35,000
channels; a wider one fails the whole hypothesis), saying where each signal you planted is. A planting that changes any channel within about 420 channels of either end of the
slice is refused: the production search never looks there, so a signal there says nothing about what it cannot
see. Plant anywhere else.

detector.py defines `detect(looks)`: the same six dicts (nothing about any signal, perhaps a wrong choice of ON
looks), returning a list of up to 1000 {"frequency_mhz": f, "score": s}, higher score more confident. A detection
counts on a planted signal when its frequency lies in that signal's band (6 Hz either side of a single
frequency).

measure.py defines `measure(looks)`: the same six dicts, returning one finite number.

This project's searching (its flatten(spectra) takes the band shape out) and onoff may be imported.

You cannot run code here, and you reply once, with no second turn: that one reply must hold the complete answer.
Unless your task below is to criticise a hypothesis (a critic may search the web), you have no tools at all: do not
write tool calls or shell commands, and do not report test results. Nothing you write is executed before your answer
is read.

Each call has 120 s of CPU and 6 GB. Imports allowed: bisect, collections, dataclasses, functools, heapq, itertools, math, numpy, onoff, searching, statistics, typing. No files, no network, no state
kept between calls.

## What makes a good proposal

Not a better narrowband detector: the field has many. Something the conventional search would not
see or would throw away, with a reason it might be real (physics, engineering, information theory, biology,
anything), honest about prior work you know of. Ideas that are odd, unfashionable or that an expert would dismiss
are wanted, if they can be tested here.

## Every hypothesis tested so far (measured by the engine)

- seed_edge_tone [recovery, seed, the processing itself] a tone where the search does not look (H4): breaks 'it sits where the processing looks'. failed (at stage clean: nged is not what it said: look 0 was changed within 421 channels of an end of the slice (channels 1048351-1048355 of 1048575), where the production search never looks; plant signals where it does look)
- seed_flat_band [recovery, seed, telecommunications engineering] a flat-topped spread band (H5): breaks 'the signal is narrowband'. gap, but its false rate failed in clean; gap [19.0, 75.0, 300.0]; false_rate {'clean': 'failed'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 1.0
- seed_noise_only [recovery, seed, the engine itself] nothing planted (a control): breaks 'none'. no gap; gap []; false_rate {'clean': 'failed'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 0.0, 75.0: baseline 0.0, detector 0.0, 300.0: baseline 0.0, detector 0.0
- seed_textbook_tone [recovery, seed, the conventional search itself] the textbook tone (a control): breaks 'none'. no gap; gap []; false_rate {'clean': 'insufficient'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 1.0, detector 0.0, 75.0: baseline 1.0, detector 0.4, 300.0: baseline 1.0, detector 0.5
- x0001_new [recovery, new, information theory] echo-rippled noise band: breaks 'The signal is narrowband. Here the energy is spread over ~28,000 channels at a fraction of a percent of the noise per channel, so no channel or drifting line reaches a per-channel SNR threshold. It also breaks the unstated assumption that a wideband signal can only be found as excess power, which is confounded with band shape: the marker here is a periodic structure across frequency that a smooth band shape cannot imitate.'. gap, leads (exploratory); gap [19.0, 75.0, 300.0]; crowded_gap [19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.3, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.1, detector 1.0
- x0002_new [recovery, new, information theory] sparse M-ary frequency-hopped energy bundles: breaks 'That the signal is narrowband and continuous: a single tone whose energy lies on one straight drift line in time and frequency. This signal's energy is spread over about 0.09 MHz and the whole look, as isolated pixels with no common line. A dedoppler line sum collects at most one or two of the 16 bundles and divides them by sqrt(16) of noise.'. gap not confirmed by the independent version in clean; gap [19.0]; crowded_gap []; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': []}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 0.6, 75.0: baseline 0.0, detector 0.1, 300.0: baseline 0.1, detector 0.4
- x0003_new [recovery, new, information theory] Noise-like wideband excess power: breaks 'That the signal is narrowband. The method also flattens away anything broader than a few channels, and that flattening removes exactly this signal.'. gap, leads (exploratory); gap [4.8, 19.0, 75.0, 300.0]; crowded_gap [300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [4.8, 19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.8, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 0.9
- x0004_new [recovery, new, information theory] Brick-wall noise pedestal (capacity-achieving band): breaks 'That the signal is narrowband: that its power is concentrated in a few 2.79 Hz channels where it stands above the per-channel noise. Here the per-channel, per-spectrum excess is 0.002 sigma at strength 1 and under 1 sigma even at strength 300; no single channel or drift line ever crosses a threshold, yet the sum over 8192 channels x 48 ON spectra is significant. It also breaks the assumption that the search may flatten or normalise away broad structure.'. gap, leads (exploratory); gap [19.0, 75.0, 300.0]; crowded_gap []; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0, 75.0, 300.0]}; critic plausibility 3/5, prior art: close. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 1.0
- x0005_new [recovery, new, information theory] one-pulse-per-slot frequency-position code: breaks 'The signal is narrowband, meaning one persistent line with a smooth drift. Here each symbol is narrow, but the signal as a whole fills a band 14000 times wider than a channel, and no straight path through it collects more than about one pulse per look.'. gap, but its false rate failed in clean; gap [19.0, 75.0, 300.0]; false_rate {'clean': 'failed'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.05, detector 1.0, 300.0: baseline 0.05, detector 1.0
- x0006_new [recovery, new, information theory] : breaks '?'. failed (at stage answer: the answer needs a ```json block)
- x0007_mutate [recovery, mutate, radar] phase-locked echo ripple, differenced: breaks 'The signal is narrowband. The energy is spread over tens of kHz at a fraction of a percent per channel, with no line or drifting track for a threshold search to find. The marker is a periodic structure across frequency that holds its phase between ON looks and is absent from the adjacent OFF looks.'. gap, leads (exploratory); gap [19.0, 75.0]; crowded_gap [19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0, 75.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.4, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.3, detector 1.0
- x0008_mutate [recovery, mutate, radar] echo-rippled noise band, full-band incoherent ripple sum with RFI vetoes: breaks 'The signal is narrowband. The energy is spread over about 28,000 channels at a fraction of a percent of the noise per channel, so no channel or drift line crosses a per-channel threshold, and flattening removes the mean excess. The marker is a periodic structure across frequency, which a smooth band shape cannot imitate. It also drops the assumption that the feature sits at the same channels in every ON look: the ripple may slide between looks.'. gap, but its false rate failed in clean; gap [4.8, 19.0, 75.0]; false_rate {'clean': 'failed'}; critic plausibility 2/5, prior art: close. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 1.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.1, detector 0.0
- x0009_mutate [recovery, mutate, radar] phase-wandering echo ripple, summed over looks: breaks 'The signal is narrowband (here ~0.1% of the noise per channel over 28,000 channels, nothing for a per-channel threshold to catch), and the parent's own hidden assumption that the ripple must stand out separately in every ON look. Requiring the minimum of three looks to beat a million-trial noise maximum costs about a factor 3 in power; summing the looks, with a cap so one look cannot carry the sum, gets that back while still demanding presence in all ONs and absence in all OFFs.'. gap, but its false rate failed in clean; gap [4.8, 19.0, 75.0, 300.0]; false_rate {'clean': 'failed'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 1.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.1, detector 1.0
- x0010_mutate [recovery, mutate, radar] phase-locked drifting echo ripple: breaks 'The signal is narrowband. The energy is spread over tens of thousands of channels at a small fraction of the noise, and the evidence is a periodicity across frequency that is phase-consistent across the cadence.'. failed (at stage clean: plant said nothing usable about what it planted: plant must return a list of 1-50 items, each a frequency_mhz or a band of at most 100 kHz)
- x0011_mutate [recovery, mutate, radar] wide echo ripple, phase-locked across looks: breaks 'The signal is narrowband, and evidence must be visible in some channel or drifting line. Here the per-channel excess is a few hundredths to a few tenths of a percent of the noise and the evidence exists only as a regular phase relation across hundreds of thousands of channels. It also breaks the assumption that ON and OFF looks are compared by power alone: here the phase of the spectral ripple must repeat in all three ON looks.'. gap, leads (exploratory); gap [1.2, 4.8, 19.0, 75.0, 300.0]; crowded_gap [4.8, 19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [4.8, 19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.69, 4.8: baseline 0.0, detector 1.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 0.99, 300.0: baseline 0.03, detector 1.0
- x0012_mutate [recovery, mutate, radar] sliding ripple: echoed noise band with Doppler drift: breaks 'The signal is narrowband. The energy covers 34,000 channels at a fraction of a percent of the noise in each, so no channel or drift line reaches threshold. It also breaks the assumption, shared by hypothesis 1, that a look may be averaged in time before looking for wideband structure: this ripple completes 1.5-4 cycles per look and largely averages away.'. gap, but its false rate failed in clean; gap [4.8, 19.0, 75.0]; false_rate {'clean': 'failed'}; critic plausibility 2/5, prior art: close. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.8, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.7, detector 1.0
- x0013_explain-observation [observation, explain-observation, telecommunications engineering] pointing-blind wide bursts sliced into drifting hits: breaks 'That a hit above S/N 10 on a drift line is a narrowband signal persisting through the look. The line sum never checks whether its power is spread over the 16 spectra or sits in one or two of them, or whether neighbouring channels carry the same power at the same instant. It also breaks the reading of 'ON only' as evidence about the sky: for intermittent interference, ON-only is a selection effect of the cadence test.'. no difference from controls; real_minus_controls -0.01; interval95 [-0.03, 0.0]
- x0014_explain-observation [observation, explain-observation, telecommunications engineering] steep drifts are brief resolved bursts, blind to pointing: breaks 'That a hit above the cut is a narrow track that lasts through the look and has a meaningful drift rate. Here the drift is set by fitting a line through a brief, spectrally resolved blob, and presence in an ON look alone is an accident of when the burst happened.'. no difference from controls; real_minus_controls 0.025; interval95 [0.0, 0.075]
- x0015_explain-observation [observation, explain-observation, telecommunications engineering] burst-joined false drifts: breaks 'That a line sum above threshold implies a signal persisting along that line. It also assumes that being absent from the OFF looks says something about direction, although a transient emitter is often absent from them by chance.'. no difference from controls; real_minus_controls 0.1; interval95 [0.0, 0.3]
- x0019_new [recovery, new, cryptography] Transmitted-reference twin: a noise-like codeword broadcast twice at a fixed frequency offset, hopping every spectrum: breaks 'That the signal is steady through the cadence and occupies a fixed (or smoothly drifting) frequency. Here the carrier frequency, the waveform, and the per-channel values are all redrawn every integration; the only thing conserved is a difference between two frequencies. It also breaks the assumption that the signal is narrowband and that its detection statistic is linear in the channel powers -- this one is invisible to any first-order (per-channel) statistic and lives entirely in a second-order (pair-of-channels) statistic.'. gap, leads (exploratory); gap [75.0, 300.0]; crowded_gap [75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 0.0, 75.0: baseline 0.0, detector 0.9, 300.0: baseline 0.0, detector 1.0
- x0020_new [recovery, new, cryptography] key-hopped carrier with a fixed sync word: breaks 'That the signal is steady through the cadence: one carrier at one (drift-extrapolated) frequency, present at a steady level in every ON look. Here the carrier frequency changes between ON looks, and within each look the carrier is on for only half the spectra. The cadence test links hits by frequency, so it cannot tie the three appearances together. The project's method will report each appearance as an isolated, unconfirmed hit in a single look, or will drop it. What the three ON looks share is not a frequency but a time pattern, the keying word, up to a shift in phase.'. no gap; gap []; false_rate {'clean': 'insufficient'}; critic plausibility 2/5, prior art: close. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 0.1667, 75.0: baseline 0.0, detector 0.2, 300.0: baseline 0.0, detector 0.2667
- x0021_new [recovery, new, cryptography] Key-reuse frequency hopper (two-time pad): breaks 'That the signal is steady through the cadence: a tone at a fixed or linearly drifting frequency in every spectrum of every ON look. Here no frequency is occupied twice within a look, so a drift line collects one pixel in sixteen; the only thing that persists from one ON look to the next is the key.'. gap, but its false rate failed in clean; gap [19.0]; false_rate {'clean': 'failed'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 1.0, detector 1.0, 300.0: baseline 1.0, detector 1.0
- x0022_new [recovery, new, cryptography] keyed on-off tone, shared secret schedule: breaks 'That the signal is steady through the cadence. It is keyed on and off by a secret schedule, so it is on 25% of the time. Averaging, line summing and drift search dilute it, and its pattern is not a drift line. The only thing it shares across looks is the unknown schedule.'. no gap; gap []; false_rate {'clean': 'insufficient'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 0.0, 75.0: baseline 0.9, detector 1.0, 300.0: baseline 1.0, detector 1.0
- x0023_new [recovery, new, cryptography] Keyed frequency-hopping beacon: breaks 'That the signal is steady through the cadence: it stays on one frequency, so integrating or drift-searching over time gains sensitivity. Here the carrier is on any single channel only 1/16 of the time and has no drift line. Time-integrated power in any channel is diluted 16-fold, and the pattern cannot be fitted by a straight line in frequency and time. It is still ON-only, so the ON/OFF contrast is kept.'. gap, leads (exploratory); gap [19.0]; crowded_gap [19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.1, detector 1.0, 75.0: baseline 1.0, detector 1.0, 300.0: baseline 1.0, detector 1.0
- x0024_new [recovery, new, cryptography] repeating-key flicker band (Kasiski test): breaks 'It is steady through the cadence. Here no chip is steady: each switches on and off from one spectrum to the next and the lit set is different every 18.25 s. The method's line sum over 16 spectra collects only the half-time mean of one chip, at about 1% of the noise or less per channel, and has no way to use the one property that marks the signal, which is that its variation in time recurs. It also breaks 'narrowband': the evidence is spread over 16384 channels.'. gap, leads (exploratory); gap [4.8, 19.0, 75.0, 300.0]; crowded_gap [4.8, 19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [4.8, 19.0, 75.0, 300.0]}; critic plausibility 2/5, prior art: close. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.9, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 1.0
- x0025_combine [recovery, combine, statistical mechanics] Sparsity-ladder pedestal-to-pulse band: breaks 'That the signal is narrowband and persistent in the same channels: here the lit channels are redrawn every 18.25 s and are often 1/32 to 1/512 of the band at any moment, so no channel, line or drift track accumulates anything. It also breaks the assumption that a signal must be either sparse or dense: one detector must cover the whole continuum between the two, with the mean power held constant.'. no gap; gap []; false_rate {'clean': 'insufficient'}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0333, detector 0.3333, 19.0: baseline 0.3333, detector 1.0, 75.0: baseline 0.6333, detector 1.0, 300.0: baseline 0.5, detector 1.0
- x0026_combine [recovery, combine, statistical mechanics] slab-position code: a hopping noise slab: breaks 'That the signal is narrowband and steady: one persistent line with a smooth drift. Here no single channel ever stands out (0.4 sigma per pixel at strength 30) and the energy sits at a different frequency in every spectrum. It also breaks the assumption shared by H1 and H2 that a wideband signal is either a steady pedestal or single-pixel pulses. A time-averaged ON/OFF radiometer dilutes the slab 32-fold over the band, and a per-pixel tail search sees sub-sigma pixels. The evidence exists only at the intermediate scale of about 1.4 kHz x one integration.'. gap, leads (exploratory); gap [19.0, 75.0, 300.0]; crowded_gap [19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.05, 4.8: baseline 0.0, detector 0.05, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.05, detector 1.0
- x0027_combine [recovery, combine, statistical mechanics] time-position code of a brick-wall noise slab: breaks 'The project's method assumes the signal is narrowband and persists along a line through the look. Here the energy is spread over 4096-16384 channels and is present in only 2 of 16 spectra per look. Per pixel it is about 0.0128*strength of the power, under one noise sigma up to strength ~10. Flattening removes it as broad structure, and a line sum over 16 spectra dilutes it 8-fold. The proposal also breaks H1's hidden assumption that a wideband signal is steady, so that averaging a look in time is lossless. Time-averaging costs this signal a factor sqrt(8) in significance, and the median-over-time reference used here removes a steady pedestal entirely. The signal is also exactly what transient (FRB/pulse) pipelines throw away: an undispersed, band-limited burst is classed as zero-DM interference.'. gap, leads (exploratory); gap [4.8, 19.0, 75.0, 300.0]; crowded_gap [75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [4.8, 19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.95, 19.0: baseline 0.0, detector 0.95, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 1.0
- x0028_combine [recovery, combine, statistical mechanics] Sub-threshold spectral comb (periodic frame-rate lines): breaks 'That a signal must put enough power into one channel, or one drifting track, to cross a per-pixel threshold. Here each tooth is about 2 sigma in the 3-pair mean at strength 10 and every channel between teeth is empty. The evidence is regularity across hundreds of channels, which the project's per-channel search and drift-line integration never test.'. no gap; gap []; false_rate {'clean': 'insufficient'}; critic plausibility 3/5, prior art: close. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 1.0, detector 1.0, 75.0: baseline 1.0, detector 1.0, 300.0: baseline 1.0, detector 1.0
- x0029_combine [recovery, combine, statistical mechanics] Mirror-pair code about a suppressed carrier: breaks 'That evidence accumulates along a path in the time-frequency plane (a line at some drift rate), so that a signal is a place where power persists. Here no channel is lit more than about once, and a look's integrated spectrum shows nothing (a pulse of 3 sigma in one spectrum is 0.75 sigma after 16 are summed). The only constant is a symmetry: the point about which each spectrum's pulses mirror. The evidence is a coincidence between two channels thousands of channels apart in the same spectrum, which no per-channel or per-track threshold tests.'. gap, leads (exploratory); gap [19.0]; crowded_gap [19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.0, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 1.0, detector 1.0, 300.0: baseline 1.0, detector 1.0
- x0030_combine [recovery, combine, statistical mechanics] Look-hopping noise slab (frequency-agile wideband link): breaks 'Two assumptions at once. First, that the signal is narrowband, so its power must stand above the noise in a few channels; here the per-pixel excess is far below one sigma and only the band sum carries it, as in H1. Second, the cadence assumption: that a real signal recurs at the same (or drift-linked) frequency in every ON look, and that something present in only one ON look is interference to be discarded. Here each ON look holds the signal somewhere different, as in H2's no-repetition code. The ON-OFF logic is kept only within each adjacent pair: the signal is on when the telescope points at the star, and absent when it points away a few minutes later.'. gap, leads (exploratory); gap [19.0, 75.0]; crowded_gap []; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0, 75.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.2667, 19.0: baseline 0.0, detector 0.9667, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 0.0

## The proposers' interpretations of their results (provisional: the outcome and gap they state match the measurements; their reasons are untested)

- x0021_new (interpretation): The key-reuse (two-time pad) hopper detector recovered injections at strength 19.0 where the baseline saw nothing (10/10 vs 0/10), so the statistic carries real sensitivity one step below the baseline's floor. But it is not usable as is: 6 of 20 control runs exceeded threshold (0.3 per run, lower bound 0.13, above the 0.1 target), against 2 of 20 in calibration, so the threshold does not transfer from calibration to control arrangements. Likely the pairwise-reuse statistic picks up structure native to the blocks (persistent RFI or repeating instrumental patterns). Future variants should calibr
- x0022_new (interpretation): The keyed on-off tone detector showed no advantage over the baseline: both missed every injection up to 19.0 and both caught nearly all at 75.0 and above (detector 1.0, baseline 0.9 at 75.0). The detector's edge at 75.0 was too small to count as a gap. False-alarm rate stayed 'insufficient': 20 calibration runs gave 1 over-threshold (95% CI 0.003 to 0.24) against a 0.1 target, and 30 runs are needed to show it. The baseline's rate was similarly uncertain. Later proposers should use a method that is sensitive below 75.0, where neither approach detected anything, and plan for at least 30 clean r
- x0025_combine (interpretation): The detector beat the baseline at mid strengths (4.8: 0.33 vs 0.03; 19: 1.0 vs 0.33) but both were 0 at 0.3 and 1.2, and the detector hit 1.0 at 19 and above. No strength ever separated the two, so no gap emerged. The baseline is non-monotonic (0.63 at 75, 0.5 at 300), which hints at a saturation or pedestal artifact. The false-rate verdict was insufficient: 3 of 20 runs were over threshold (0.15, 95% CI 0.04-0.39) against a 0.1 target, and 30 runs are needed. Detector false candidates (0.5 per run) exceeded the baseline's (0.2). Next time, use at least 30 control runs, calibrate the threshold
- x0026_combine (interpretation): My interpretation: the hopping-slab code recovers injections at strengths 19, 75, 300 where the baseline detects essentially nothing, in clean and crowded blocks, and the clean gap held on the independent pass with a fixed threshold. Below 19 it is blind (0-5%). False rates are unproven: only 20 non-independent control runs, 30 needed; crowded showed 3/20 over (upper bound 0.39) plus one true arrangement over, so the crowded threshold looks too loose. The four leads are exploratory; the two strongest are crowded and unreplicated, only the weak clean lead (1508.08 MHz, 3.77) replicated. Next: m
- x0027_combine (interpretation): The time-position code separates from controls down to strength 4.8 on clean KIC8462852 blocks, and that held up on an independent rerun with a fixed threshold. On crowded HIP17147 blocks it only separates at 75 and above, because the threshold rises from about 4.6 to about 15. False-rate claims are unsupported: there were 20 calibration runs, 30 are needed, and 2 of 20 already exceeded the threshold, so the rate may be near the 0.1 target. 64 leads from 90 blocks is a lot and is likely padded by false alarms. The crowded baseline had 2 copied control runs. Next steps: add calibration runs, re
- x0028_combine (interpretation): The comb detector did not beat the baseline: both missed injections at strengths 0.3–4.8 and both caught all at 19 and above, so there is no strength where the detector wins. The false-alarm rate was inconclusive: detector 3/20 runs over threshold (95% CI 0.04–0.39) against a 0.1 target, and 30 runs are needed to show it. The detector was slightly worse than the baseline's 2/20. Future proposals should target the 4.8–19 range, where the two methods may differ. They should also budget at least 30 control runs and treat runs of one block as non-independent. Only the clean class was tested; crowd
- x0029_combine (interpretation): My interpretation, not a finding. The mirror-pair detector left a gap at strength 19 on clean blocks, repeated in the independent clean stage at the same threshold of 9. On crowded blocks the gap widened to 19, 75 and 300 at threshold 12, so crowding appears to hurt it even at high strength. False rates are unshown everywhere: 20 calibration runs against the 30 needed, so nothing here supports a false-alarm claim. The 127 leads are exploratory, replicated in clean only, with crowded searched but unreplicated; treat them as unverified. Two detector control runs were copied in clean. Later propo
- x0030_combine (interpretation): The look-hopping slab detector beat the baseline only on clean blocks, at strengths 19–75, and that held up on independent clean data. On crowded HIP17147 blocks it found nothing: its threshold rose to about 167, so no true arrangement crossed it. Its false rate is unproven in both stages, because 20 calibration runs is too few (30 are needed). The detector also fired on copied control runs (7 clean, 5 crowded) while the baseline fired on 0 and 2, so it may respond to block structure rather than the hopping pattern. The 86 leads are exploratory, and 30 crowded blocks went unsearched. Next step

## The critics' notes (arguments, not evidence)

- critic_0004: **Novelty.** The premise is published. Lachmann, Newman and Moore (2004) showed that optimally encoded radiation looks thermal to an uninformed receiver. Messerschmitt made the engineering case for spread-spectrum interstellar signals. The detector is position-switched radiometry with a boxcar match
- critic_0008: **Verdict:** the signal is already published. The gap is real against a narrowband pipeline, but it isn't established at a controlled false rate.

**Not new.** Harp et al., "A new class of SETI beacons that contain information" ([arXiv:1211.6470](https://arxiv.org/abs/1211.6470)), proposes this beac
- critic_0012: **Verdict:** the gap in sensitivity is believable, but as it stands the detector cannot be used to claim anything, because its false rate failed in clean data.

**Novelty.** The signal, noise plus a delayed copy, is published: [Harp et al.](https://www.arxiv.org/abs/1211.6470) proposed it as an info
**Verdict: the hypothesis is not supported. The "no gap" result mostly reflects how the planting and detector were built, not a real property of the idea.**

**1. Prior art: close.**
- Frequency hopping with sync preambles is textbook (Link-16, SINCGARS, Bluetooth).
- SETI's closest relatives are pulse and periodicity searches at a single frequency, such as SETI@home's pulse and triplet detection (Korpela et al. 2001).
- Searching for a shared time pattern across candidates at different frequencies is a common-modulation or coincidence search. I can't cite a SETI paper for it with confidence, so I'd call the prior art "close", not "none found".

**2. Plausibility is low.**
- A hopping transmitter that dwells on one 2.79 Hz channel for a whole 5-minute look is not a hopper. Real hoppers change frequency in milliseconds to seconds.
- Hopping only between ON looks makes it a different narrowband line in each look. Any narrowband line that is present in one ON look and absent from the OFF looks, with no repeat at a frequency, would already be reported as an isolated hit.
- A hop that happens to coincide with the telescope's ON/OFF switching is a contrived assumption.
- The "no one can find it" claim depends on the single-look hit being missed. The project's search already reports single-look hits.

**3. Baseline and planting issues.**
- The baseline found 0.0 at every strength, including 300. That suggests the planted tone is being lost before the baseline can see it, for example by the flatten step or the cadence test's requirement of three ON hits at one frequency.
- It does not show the project's method is structurally blind. A single-look strong line was never a fair target for a cadence test.
- The planted word is balanced, so on-off keying with 16 spectra gives only an average power excess of A/2 per spectrum. A 5σ on-chip tone in one channel is a weak line in 8 spectra. The detector only reaches 0.17–0.27 even at strength 300, which is odd. At 300 the tone should be about 150σ and obvious.

**4. Detector problems.**
- Saturation at about 0.27 at strength 300 points to a bug or a hard constraint. Likely causes:
  - the strict gate on the sidelobe, spread and gap vetoes;
  - the mean ≤ 0.75·D+1 rule, which may drop the strong planted line;
  - the 0.85 OFF-correlation veto, which fires when strong interference shares a template.
- Taking the top 300 of D per ON look is dominated by interference and RFI in crowded data. A planted line at weak strength falls outside the top 300 by chance.
- Fisher thresholding at 0.45 with 16 samples is weak. A random pair correlates above 0.45 often (about 5% of the time), so triples from 300³ candidates times 16 shifts give many false matches. That explains the false rate being reported as "insufficient".
- Detections count on frequency in band. If the detector reports one frequency per look, a match on any of the three counts, so scoring is not a stable measure.

**5. What would make it convincing.**
- First, a
**Critique of x0024 (repeating-key flicker band)**

**1. The gap has not been earned yet.** The false rate is "insufficient" in both clean and crowded data. That means nobody has checked the detector's error rate on control runs it wasn't tuned on. A recall of 0.9–1.0 means little until the false rate is shown to stay near 0.1. Until then it is a recovery curve, not a gap.

**2. The baseline is weak for this signal.** The project's pipeline looks for drifting narrowband lines. A 45.7 kHz band that rises by 1.4% (strength 4.8) in ON looks only is invisible to it by design. Almost any wideband ON/OFF statistic would show a "gap" against it: excess band power, excess time variance across 16,384 channels, or the pedestal tests already run. The claim being made is about recurrence. So the comparison that matters is this detector against a simple ON-minus-OFF excess-variance detector on the same flicker, run once with the key and once with each cell's bits redrawn every spectrum (no repeat). If both versions are detected at similar strengths, the result is about variance, not about Kasiski.

**3. The planting is built to fit the detector.**
- The key period is a whole number of 18.25 s spectra, which no sender could know.
- The key phase is locked across looks using tstart.
- The 16,384-channel band matches the detector's 4-block window exactly.
- 64-channel chips fit neatly into 16-channel bins.
- With 16 spectra and p up to 6, each look holds only 2.7–5 repeats.

A non-integer period, such as 4.37 spectra, spreads D(p) across neighbouring lags, and the contrast D(p) − mean(D(p±1)) then partly cancels itself. That loss is admitted but not measured. It should be: plant p as a real number and vary the band width independently of the window.

**4. Leads will probably come from interference.** The 10 ms and 26.667 ms mobile-network frames, sampled every 18.25 s, alias to slow beat periods. That interference is strong in some looks and absent in others, which is exactly what a "minimum over ON looks minus maximum over OFF looks" test rewards. Before any real-data lead is taken seriously, the 1933–1936, 1977–1980, 2135–2138 and 2150–2152 MHz bands should be masked, or the leads cross-checked against them.

**5. Prior art.** Detecting a hidden periodicity in a keyed signal without the key is cyclostationary analysis (Gardner 1991), and Kasiski's method dates from 1863. Searching for periodic technosignatures by folding is established (Suresh et al. 2023), though that work assumes all frequencies pulse together. I found no ON/OFF search for a key-agnostic repeat in a per-chip time-frequency power pattern, so the prior art is close, not identical.

**6. Plausibility.** A sender who wants strangers to acquire the signal would make its repeat fast and in phase; a key around a minute long is slow only because these data can't see anything faster. The physics is coherent but the motivation is thin.

**What would make it convincing:**
- a measured false rate of abo
# Critique of x0028_combine: a sound idea, but the detector is mismatched and the test didn't establish anything

**The detector looks in the wrong place.** Each tooth is one channel wide, so in a 32,768-channel window the Fourier transform of the comb is another comb. Its harmonics at multiples of L/P have equal power all the way to the Nyquist frequency, which is about P/2 harmonics, or 50 to 150. The detector sums only the first 6, so it collects roughly 4 to 12% of the planted power. That is why it does no better than the baseline (0 at strength 4.8, 1 at 19). The proposal's claim of "z ≈ 8 at strength 10" assumes all the power is collected. The matched statistic is epoch folding at fractional trial spacings, or a harmonic sum that runs to Nyquist. Rough numbers: each tooth is about 2σ in the 3-pair mean at strength 10. Folding about 160 teeth gives about 25σ before the trials penalty (spacings × phases × windows, about 10⁶–10⁷), so detection near strength 2–3 looks feasible. The baseline needs about 15. A real gap may exist, but this detector could not show it.

**The test is not valid.** The false rate on the clean class came back "insufficient", so the threshold, and with it the "no gap" verdict, was never properly calibrated. The strength steps are also coarse: a factor of 4 between 4.8 and 19 leaves almost no room for a gap to show.

**The baseline covers the plant as written.** The teeth have zero drift and are steady in all 48 ON spectra. That is the easiest case for the project's search: at strength 19 each tooth is about 11%, about 3σ per look, so the baseline finds them. A comb is only special when each tooth is far below threshold. The test should therefore be designed around strengths 1–5, where folding gains a factor of √N_teeth.

**The physics is unrealistic.** A real transmitter on a rotating, orbiting body drifts at roughly 0.01–1 Hz/s at these frequencies. Over 5 minutes that spreads every tooth across many 2.79 Hz channels. The comb spacing also scales with (1 + v/c), which is negligible, but the drift is not. A useful test plants a comb that drifts as a whole and folds along trial drift rates. Without that, the proposal tests an idealised case. The other assumption, power lines narrower than 2.79 Hz, needs a carrier that stays coherent for more than 0.36 s. That is plausible for a framed carrier.

**Prior work.** Searching for periodicity in the spectrum is cepstral or cyclostationary analysis (Gardner 1991). Harmonic summing comes from pulsar searches (Ransom, Eikenberry & Middleditch 2002). Messerschmitt (2012) argued that interstellar signals would be wideband and structured. I know of no published SETI search for combs in fine-channel ON/OFF power data, so the idea is close to existing work but not published as such.

**What would make it convincing:**
- Replace the detector with fractional-period folding over 1 ≤ P ≤ 400 (or a full-Nyquist harmonic sum), with drift-rate trials.
- Plant teeth that drift.
- Use finer str

## From other projects (measured on their own data: an idea may carry over, a result does not)

(none yet)

## Hypothesis 1: x0003_new, gap, leads (exploratory)

```json
{
 "record": "recovery",
 "name": "Noise-like wideband excess power",
 "idea": "An efficient transmitter approaches maximum entropy, so its signal looks like Gaussian noise: no line, no drift, no spectral structure. It would show only as a tiny rise in total power over a band of about 0.09 MHz (30,000 channels), present in ON looks and absent in OFF looks. The signal plants this: in a random 30,000-channel band, every ON look gets independent exponential (chi-square 2 dof) power added at a fraction eps of the local mean, with eps = 3e-4 x strength. OFF looks are untouched. The detector time-averages each look, clips each channel at 3x its 32768-channel block median to suppress narrow RFI, and sums over 32768-channel windows at half-window stride, skipping 512 channels at each end. For each window it computes d = (mean ON sum - mean OFF sum) / (mean of all sums). It subtracts the median of d across windows to remove the global gain difference, divides by 1.4826 x MAD across windows to get a z score, and reports the window centers with their z scores.",
 "assumption_broken": "That the signal is narrowband. The method also flattens away anything broader than a few channels, and that flattening removes exactly this signal.",
 "why_real": "Information theory says capacity-approaching codes and spread-spectrum modulation give flat, noise-like spectra. A beacon that spreads its power over a wide band to be robust or low-probability-of-intercept leaves no line to find. Only the ON-OFF integrated power reveals it.",
 "prior_art": "Wideband and broadband SETI ideas exist, such as total-power and pulse searches and the Cordes/Lazio-style discussion of spread spectrum. Routine Breakthrough Listen pipelines are narrowband (turboSETI). No ON-OFF band-power test on these data is known to me.",
 "strength_unit": "Strength 1 is a fractional power excess of 3e-4 of the local mean, spread over a 30,000-channel band in each ON look. The single-window noise floor of the ON-OFF difference is roughly 1e-3, so strength 10 is about 3 sigma and should be just detectable.",
 "kind": "new",
 "viewpoint": "information theory",
 "assumption_key": "the signal is narrowband",
 "parents": [],
 "saw_register": false,
 "memory": "none",
 "proposer": "claude-sonnet-5-5",
 "cell": 0,
 "position": 2,
 "memory_sha": null,
 "request_sha": "06c69a3e0e6a3e6a"
}
```

Measured: - x0003_new [recovery, new, information theory] Noise-like wideband excess power: breaks 'That the signal is narrowband. The method also flattens away anything broader than a few channels, and that flattening removes exactly this signal.'. gap, leads (exploratory); gap [4.8, 19.0, 75.0, 300.0]; crowded_gap [300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [4.8, 19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.8, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.0, detector 0.9

```python signal
import numpy as np

B_W = 30000
NB_BLOCK = 32768

def plant(looks, rng, strength):
    n = looks[0]["spectra"].shape[1]
    top = (n // NB_BLOCK) * NB_BLOCK
    lo = int(rng.integers(1000, top - 1000 - B_W))
    hi = lo + B_W
    eps = 3e-4 * float(strength)
    for lk in looks:
        if not lk["on"]:
            continue
        s = lk["spectra"]
        seg = s[:, lo:hi]
        mean = float(np.mean(seg))
        add = rng.exponential(1.0, size=seg.shape).astype(np.float32) * np.float32(eps * mean)
        s[:, lo:hi] = seg + add
        lk["spectra"] = s
    f0 = looks[0]["fch1"]
    fo = looks[0]["foff"]
    fa = f0 + fo * lo
    fb = f0 + fo * hi
    return [{"band": [float(min(fa, fb)), float(max(fa, fb))]}]
```

```python detector
import numpy as np

B = 32768
H = B // 2
EDGE = 512

def _sums(look):
    p = look["spectra"].astype(np.float64).mean(axis=0)
    n = p.shape[0]
    nb = n // B
    body = p[:nb * B]
    med = np.median(body.reshape(nb, B), axis=1)
    thr = np.repeat(med, B) * 3.0
    c = np.minimum(body, thr)
    cs = np.concatenate([[0.0], np.cumsum(c)])
    starts = np.arange(EDGE, nb * B - EDGE - B + 1, H)
    return starts, cs[starts + B] - cs[starts]

def detect(looks):
    ons, offs = [], []
    starts = None
    for lk in looks:
        starts, s = _sums(lk)
        (ons if lk["on"] else offs).append(s)
    if not ons or not offs or starts is None or len(starts) < 5:
        return []
    on = np.mean(ons, axis=0)
    off = np.mean(offs, axis=0)
    d = (on - off) / (0.5 * (on + off) + 1e-30)
    d = d - np.median(d)
    mad = 1.4826 * np.median(np.abs(d)) + 1e-12
    z = d / mad
    order = np.argsort(-z)[:1000]
    f0 = looks[0]["fch1"]
    fo = looks[0]["foff"]
    out = []
    for i in order:
        f = f0 + fo * (starts[i] + B / 2.0)
        out.append({"frequency_mhz": float(f), "score": float(z[i])})
    return out
```


## Hypothesis 2: x0001_new, gap, leads (exploratory)

```json
{
 "record": "recovery",
 "name": "echo-rippled noise band",
 "idea": "A wideband, noise-like transmission sent together with a delayed copy of itself (signal + same signal delayed by tau). Its power spectrum is not flat: it is the noise band multiplied by a cosine ripple in frequency of period 1/tau. Precisely: pick a contiguous band of 28,000 fine channels (about 78 kHz), placed uniformly at random but at least 1,000 channels from either end of the slice. Pick a ripple period P uniformly in [6, 60] channels (non-integer; tau = 1/(P*2.79 Hz), i.e. 6-60 ms) and a phase phi uniform in [0, 2pi). In each of the three ON looks only, and identically in all 16 spectra of each (no drift, same P and phi in every ON look), multiply the raw power of channel i in the band by 1 + a*(1 + cos(2*pi*(i - i0)/P + phi)), where i0 is the band's first channel and a = strength * 3e-4. Multiplying is the exact power-domain effect of adding independent Gaussian noise whose spectral density is a*(1+cos) times the local system noise. OFF looks are untouched. The mean excess is a fraction a of the noise floor (0.3% at strength 10), with no narrow feature anywhere. Return the band [lo, hi] in MHz. Detector (blind): per look, average the 16 spectra, divide by a 1024-channel block-median baseline, subtract 1, clip at 6 robust sigma; cut into Hann-windowed 16,384-channel windows hopped by 4,096; FFT each window ALONG FREQUENCY (a power cepstrum / spectral autocorrelation) and keep ripple periods of 4-64 channels; normalise each window's power to its median so noise is exponential with mean 1. Score per (window, ripple bin) = (min over ON looks - max over OFF looks) / sqrt(1 + 2*max over OFF); a window's score is its maximum over ripple bins, reported at the window's centre frequency. Per-look powers are combined without phase, so the ripple phase may differ between looks.",
 "assumption_broken": "The signal is narrowband. Here the energy is spread over ~28,000 channels at a fraction of a percent of the noise per channel, so no channel or drifting line reaches a per-channel SNR threshold. It also breaks the unstated assumption that a wideband signal can only be found as excess power, which is confounded with band shape: the marker here is a periodic structure across frequency that a smooth band shape cannot imitate.",
 "why_real": "Information theory says an efficient transmitter spreads power over bandwidth and looks like Gaussian noise, which is undetectable without the code. A sender who wants to be found without sharing a code can transmit a reference alongside a delayed copy (transmitted-reference / delay-hopped signalling): any receiver recovers it by autocorrelation with no knowledge of the waveform, and the delay can itself carry bits. In power spectra with no phase, that autocorrelation peak survives as a cosine ripple across frequency. The same signature arises unintentionally from any wideband emitter seen with a single strong echo (two-path propagation or a reflector near the transmitter), so it is also a generic sign of technology. A good detector gains about sqrt(N/2), roughly 90x in amplitude over 16,384 channels, which is why a 0.3% ripple is findable.",
 "prior_art": "Harp et al. (Allen Telescope Array, c. 2010-2018) proposed and ran autocorrelation SETI for signal-plus-delayed-copy beacons on voltage/complex data, with delays much shorter than those here; Morrison and Gowanlock have discussed related wideband beacons. Transmitted-reference ultra-wideband radio (Hoctor & Tomlinson 2002) is the engineering precedent, and the power cepstrum (Bogert, Healy & Tukey 1963) is the detection tool. I know of no cepstral ON/OFF search of Breakthrough Listen's 2.79 Hz power spectra for 6-60 ms delays. It differs from seed_flat_band in that it does not rely on total excess power at all.",
 "strength_unit": "strength 1 = a ripple amplitude (and equal mean excess) of 3e-4 of the local noise floor per channel across the 28,000-channel band. At strength 10 (0.3%) the Hann-windowed ripple power in one 16,384-channel window of one look is about 20x the noise mean, just clear of the ~1e6-trial noise maximum when required in all three ON looks.",
 "kind": "new",
 "viewpoint": "information theory",
 "assumption_key": "the signal is narrowband",
 "parents": [],
 "saw_register": true,
 "memory": "full",
 "proposer": "claude-fable-5-2",
 "cell": 0,
 "position": 0,
 "memory_sha": "80d7ca2f6f26eef2",
 "request_sha": "061e9ea82c7ba464"
}
```

Measured: - x0001_new [recovery, new, information theory] echo-rippled noise band: breaks 'The signal is narrowband. Here the energy is spread over ~28,000 channels at a fraction of a percent of the noise per channel, so no channel or drifting line reaches a per-channel SNR threshold. It also breaks the unstated assumption that a wideband signal can only be found as excess power, which is confounded with band shape: the marker here is a periodic structure across frequency that a smooth band shape cannot imitate.'. gap, leads (exploratory); gap [19.0, 75.0, 300.0]; crowded_gap [19.0, 75.0, 300.0]; false_rate {'clean': 'insufficient', 'crowded': 'insufficient'}; independent_gap {'clean': [19.0, 75.0, 300.0]}. By strength: 0.3: baseline 0.0, detector 0.0, 1.2: baseline 0.0, detector 0.0, 4.8: baseline 0.0, detector 0.3, 19.0: baseline 0.0, detector 1.0, 75.0: baseline 0.0, detector 1.0, 300.0: baseline 0.1, detector 1.0

```python signal
import numpy as np


def plant(looks, rng, strength):
    n = int(looks[0]["spectra"].shape[1])
    margin = 1000
    width = int(min(28000, max(64, n - 2 * margin - 1)))
    i0 = int(rng.integers(margin, max(margin + 1, n - margin - width)))
    period = float(rng.uniform(6.0, 60.0))          # ripple period in channels
    phi = float(rng.uniform(0.0, 2.0 * np.pi))
    a = float(strength) * 3e-4                      # ripple amplitude = mean excess

    idx = np.arange(width, dtype=np.float64)
    gain = (1.0 + a * (1.0 + np.cos(2.0 * np.pi * idx / period + phi))).astype(np.float32)

    for look in looks:
        if look["on"]:
            look["spectra"][:, i0:i0 + width] *= gain[None, :]

    fch1 = float(looks[0]["fch1"])
    foff = float(looks[0]["foff"])
    f_a = fch1 + foff * i0
    f_b = fch1 + foff * (i0 + width - 1)
    return [{"band": [min(f_a, f_b), max(f_a, f_b)]}]
```

```python detector
import numpy as np


def _ripple_power(spectra, L, hop, klo, khi, win):
    avg = np.asarray(spectra, dtype=np.float64).mean(axis=0)
    avg = np.nan_to_num(avg, nan=0.0, posinf=0.0, neginf=0.0)
    n = avg.shape[0]

    # smooth band shape: block medians, linearly interpolated
    B = 1024 if n >= 8 * 1024 else max(16, n // 8)
    nb = n // B
    med = np.median(avg[:nb * B].reshape(nb, B), axis=1)
    centers = np.arange(nb) * B + (B - 1) / 2.0
    base = np.interp(np.arange(n), centers, med)
    pos = base[base > 0]
    floor = (np.median(pos) * 1e-6) if pos.size else 1.0
    base = np.maximum(base, floor)

    x = avg / base - 1.0
    mad = np.median(np.abs(x - np.median(x)))
    sig = 1.4826 * mad if mad > 0 else (np.std(x) + 1e-12)
    np.clip(x, -6.0 * sig, 6.0 * sig, out=x)

    view = np.lib.stride_tricks.sliding_window_view(x, L)[::hop]
    seg = view * win[None, :]
    F = np.fft.rfft(seg, axis=1)[:, klo:khi + 1]
    p = F.real ** 2 + F.imag ** 2
    m = np.median(p, axis=1, keepdims=True)
    m = np.where(m > 0, m, 1.0)
    return p / m * np.log(2.0)      # exponential noise -> mean 1


def detect(looks):
    n = int(looks[0]["spectra"].shape[1])
    L = 16384
    while L > max(256, n // 4):
        L //= 2
    if n < L:
        return []
    hop = L // 4
    klo, khi = max(2, L // 64), L // 4      # ripple periods 64 .. 4 channels
    win = np.hanning(L)

    on, off = [], []
    for look in looks:
        p = _ripple_power(look["spectra"], L, hop, klo, khi, win)
        (on if look["on"] else off).append(p)
    if not on or not off:
        return []

    min_on = on[0]
    for p in on[1:]:
        min_on = np.minimum(min_on, p)
    max_off = off[0]
    for p in off[1:]:
        max_off = np.maximum(max_off, p)

    score = (min_on - max_off) / np.sqrt(1.0 + 2.0 * max_off)
    best = score.max(axis=1)

    fch1 = float(looks[0]["fch1"])
    foff = float(looks[0]["foff"])
    starts = np.arange(best.shape[0]) * hop
    order = np.argsort(best)[::-1][:200]
    out = []
    for w in order:
        s = float(best[w])
        if not np.isfinite(s) or s <= 0:
            continue
        out.append({"frequency_mhz": fch1 + foff * (float(starts[w]) + L / 2.0),
                    "score": s})
    return out
```


## Already proposed in this cell (names and ideas only: their results are not shown)

- x0031_explain, Net ON-only band power, any fine structure: Explanation: x0001's echo ripple multiplies the band by 1 + a*(1 + cos), and the '1 +' inside the bracket is a mean excess of a fraction a of the noise floor over ~28,000 channels in ON looks only. That is exactly x0003's signal (same a = 3e-4 x strength, nearly the same width), so x0003's band radiometer finds it whatever the ripple does. The shared property is the zeroth moment: a net, ON-only rise in power integrated over tens of kHz, far below per-channel detectability. The fine structure inside the band is irrelevant to it. Hypothesis: any wideband ON-only emission with non-zero net power is found by an ON-OFF band-power test regardless of its internal spectral shape, and missed by the narrowband pipeline. Signal: pick a contiguous band of 30,000 fine channels uniformly at random, at least 1,000 channels from either end of the slice. Pick one of four profiles g(i) uniformly at random, each non-negative with mean 1 over the band: (0) flat, g = 1; (1) cosine ripple, g = 1 + cos(2*pi*i/P + phi), P uniform in [6, 60] channels, phi uniform in [0, 2pi); (2) frozen random, g(i) independent uniform on [0, 2]; (3) blocky, consecutive 64-channel segments each set to 0 or 2 with probability 1/2, then rescaled to mean exactly 1. The same g is used in every ON look and every spectrum (no drift). In each ON look only, multiply the raw power of channel i of the band by 1 + a*g(i), a = 3e-4 x strength. OFF looks are untouched. Return the band in MHz. Detector (blind to profile): per look, average the 16 spectra; clip each channel at 1.5x the median of its 4,096-channel block (removes narrow interference); sum over 32,768-channel windows at 16,384 stride, skipping 512 channels at each end. For each ON look k, d_k(window) = log(ON sum) - mean of log(sum) of the OFF looks adjacent in time (all OFF looks if none is adjacent). Subtract from d_k its running median over 11 neighbouring windows (removes gain and slow band-shape change), divide by 1.4826 x MAD across windows to get z_k. Do the same for d = mean_k d_k to get z. Score = min(z, 3 x min_k z_k), so the excess must be in every ON look. Report windows that are local maxima of the score, at their centre frequency.
- x0032_explain, Radiometer-equation box of unknown width: EXPLANATION. x0001's ripple multiplies the ON band by 1 + a*(1+cos), so it carries a mean excess of a over about 28,000 channels. x0003's 32,768-channel ON-OFF sum is a total-power radiometer whose window happens to match that width. Its response depends only on the excess energy the band puts in a window, so it sees x0001's band as an a*W box and finds it, just as it finds its own. The shared property is not 'noise-like' and not 'internal shape' (x0031 tests shape at fixed width). It is a quantity from the radiometer equation: what fixes detectability is a*sqrt(W) (fractional excess times the square root of the number of channels it covers), plus a filter matched to W. HYPOTHESIS. For ON-only excess power, a*sqrt(W) is the controlling parameter. At constant a*sqrt(W), a width-scanning ON-OFF radiometer finds boxes of any width from 1k to 30k channels. x0003's fixed 32k window loses narrow boxes by dilution (by about sqrt(W/32768) under white noise), so its success on x0001 depended on a width coincidence. The narrowband pipeline misses the boxes at all widths. SIGNAL. Draw W log-uniformly in [1024, 30000] channels (rounded to an integer). Draw a start lo uniformly in [1000, n-1000-W]. Set a = 3e-4 * strength * sqrt(30000/W). In each ON look only, multiply every spectrum's raw power in channels [lo, lo+W) by (1+a). This is the expected-power effect of adding stationary Gaussian noise with spectral density a times the local floor. Use the same box in all three ON looks and all 16 spectra. OFF looks are untouched. Return the band in MHz. DETECTOR (blind to W). (1) Per look, average the 16 spectra. Let L_off = log of the per-channel mean of the OFF looks. For each ON look k, y_k = log(ON_k) - L_off, with powers floored at 1e-6 of their median. (2) Detrend y_k: subtract the medians of 65,536-channel blocks, linearly interpolated between block centres. Then clip at +/-4 x (1.4826 MAD). (3) Let y = mean_k y_k. (4) For each width S in {1024, 2048, 4096, 8192, 16384, 32768}, sum y over windows of S channels at stride S/4, skipping 512 channels at each end. Subtract the median over windows and divide by 1.4826 MAD over windows to get z. Do the same for each y_k to get z_k. Combined score = min(z, sqrt(#ON) * min_k z_k), which requires the excess in every ON look. Subtract sqrt(2 ln N_S), where N_S is the number of windows at that width, so that the widths' noise maxima match. (5) Pool the top 2000 windows of each width and sort by score. Apply non-maximum suppression: keep a window only if no kept centre lies within S/2 of its centre. Report up to 1000 window centres with their scores.
- x0033_explain, majority-of-channels tilt, not net power: Explanation: x0001's ripple 1 + a*(1+cos) and x0003's flat noise both make MOST individual channels in the band slightly brighter in ON than the same channel in the neighbouring OFF. The claim is that this shared tilt of the typical channel is enough to find them. The size of the power, and so the window's net power, is not needed: a detector that keeps only the sign of ON minus OFF in each channel should find both. To separate this from a net-power explanation, plant a band where the two disagree: most channels are brighter in ON, but the band's total power is HIGHER in OFF. SIGNAL: take a contiguous band of W = 30000 channels, with start drawn uniformly in [1000, n-1000-W]. Set a = 3e-4 x strength. In every ON look, multiply all 16 spectra in the whole band by (1+a). Choose 300 channels (1% of W) at random without replacement inside the band, the same set for all looks, and in every OFF look multiply those channels by 2.0 in all 16 spectra. This is a sparse, weak clutter of steady lines seen only off-source, adding about +0.01 to the OFF band mean. Return the band in MHz. DETECTOR: average the 16 spectra of each look. For each ON look k, the reference is the mean of the OFF looks next to it in position (all OFF looks if none is). Form r = ON_k / reference per channel and divide r by its median over the whole slice, which removes gain differences. Replace r by the indicator r > 1. In windows of 32768 channels at stride 8192, skipping 512 channels at each end, take the fraction f_k of ones. Subtract from f_k its running median over 21 windows, and divide by 1.4826 x MAD over all windows to get z_k. Do the same for the mean of the f_k to get z. The score is min(z, sqrt(3) x min_k z_k), reported at the window centre.
- x0034_explain, Band fluence with arbitrary time envelope: EXPLANATION. x0003's detector averages each look's 16 spectra, then averages the three ON looks and the three OFF looks, before it compares anything. Its statistic is therefore the cadence-integrated ON-minus-OFF energy (fluence) in a 32,768-channel window. It never asks whether the excess is steady within a look or present in every ON look. x0001's ripple and x0003's noise share this fluence (a = 3e-4 x strength over about 30,000 channels, all 48 ON spectra); that both happen to be steady is incidental. This differs from x0031 (shape across frequency), x0032 (width) and x0033 (sign per channel), which all keep the signal steady and in every ON look. HYPOTHESIS. At fixed fluence, an ON-only wideband excess is found at the same strength however its energy is distributed over the 48 ON spectra, including when it is all in one spectrum of one ON look. Detectors that demand the excess in every ON look (the min-over-looks rules in x0001, x0031, x0032) should lose it, and the narrowband pipeline misses it. SIGNAL. Take a contiguous band of W = 30000 channels, start lo uniform in [1000, n-1000-W]. Let a = 3e-4 x strength be the fractional excess averaged over all ON spectra. Draw weights (w_1, w_2, w_3) for the three ON looks from Dirichlet(0.5, 0.5, 0.5), which is often very uneven. For each ON look k independently, draw a lit count m_k uniformly from {1, 2, 4, 8, 16} and choose m_k of its 16 spectra at random without replacement. In each lit spectrum of look k, multiply the raw power of every channel in the band by 1 + a * 3 * w_k * 16 / m_k (the expected-power effect of adding Gaussian noise of that density). Unlit spectra and OFF looks are untouched. The mean excess over the 48 ON spectra is exactly a. Return the band in MHz. DETECTOR (blind). For every spectrum separately (not the look average): skip 512 channels at each end and cut the rest into 16,384-channel half-blocks; clip each channel at 3x its half-block median in that spectrum; sum each half-block; form 32,768-channel window sums at 16,384 stride as sums of adjacent half-blocks. Divide each spectrum's window sums by their median over windows, which removes gain changes from one spectrum to the next. For each window, d = (mean over all ON spectra - mean over all OFF spectra) / their average. Subtract from d its running median over 9 neighbouring windows (slow band-shape change), divide by 1.4826 x MAD over windows, and report every window centre with that z as its score. There is no per-look requirement.
- x0035_explain, ON-minus-OFF band contrast with OFF leakage: EXPLANATION. x0003's statistic is d = (mean ON window sum - mean OFF window sum) / (their mean), centred on the median over windows. It is a position-switched contrast: the difference between ON and OFF band fluence. It never asks whether the OFF looks are empty. x0001's ripple (gain 1 + a(1+cos)) and x0003's noise both give a positive ON-minus-OFF band contrast of a = 3e-4 x strength over about 30,000 channels, so the detector finds both. That both have zero power in OFF is incidental.

HYPOTHESIS. Detection by an ON/OFF band radiometer depends only on the contrast a = e_on - mean(e_off). It does not depend on the signal being absent from the OFF looks. A wideband excess that is also partly present in each OFF look is found at the same contrast strength as an ON-only one. The project's cadence rule (absent from every OFF look) would discard such a signal even if it were bright enough to see.

This differs from x0031 (spectral shape), x0032 (width), x0033 (per-channel sign) and x0034 (time envelope). All four keep the OFF looks untouched.

SIGNAL.
- Let n be the number of channels and W = 30000. Draw an integer lo uniformly in [1000, n-1000-W].
- Let a = 3e-4 x strength.
- For each OFF look j, draw an independent leakage fraction c_j uniform in [0, 0.8]. Breakthrough Listen cadences use three different OFF pointings, so each has its own response. Let cbar = mean of c_j.
- Set e_on = a / (1 - cbar) and e_off_j = c_j x e_on. Then e_on - mean_j(e_off_j) = a exactly.
- In every ON look, multiply all 16 spectra in channels [lo, lo+W) by (1 + e_on).
- In OFF look j, multiply all 16 spectra in channels [lo, lo+W) by (1 + e_off_j).
- This is the expected-power effect of adding Gaussian noise of that fractional density. It is steady and flat, and the band is the same in every look.
- Return the band [lo, lo+W) in MHz (about 84 kHz).

DETECTOR (blind; never vetoes presence in OFF).
1. For each look, average the 16 spectra per channel (float64).
2. Clip each channel at 3x the median of its 4096-channel block in that look. Any remainder channels use the last block's median.
3. Form window sums S over 32768-channel windows at stride 8192, skipping 512 channels at each end.
4. Pair each ON look with an OFF look adjacent in position (position+1 if that is OFF, else position-1, else the nearest OFF).
5. For each pair k, compute d_k = log S_on - log S_off.
6. Detrend each series with an annular running median: for window i, subtract the median of d over windows j with 5 < |j-i| <= 20. The band covers about 8 windows, so it cannot bias its own reference.
7. Divide by 1.4826 x MAD over windows to get z_k.
8. Do the same for d = mean_k d_k to get z.
9. Score = min(z, sqrt(K) x min_k z_k), where K is the number of ON looks. The contrast must be positive in every adjacent pair, which rejects interference that is strong in one look.
10. Report up to 1000 window centres sorted by score.

## This request (explain)

The detector of x0003_new finds the signal of x0001_new at strengths ['4.8', '19.0', '75.0', '300.0'], where the project's baseline finds x0001_new's signal in at most a fifth. Why do these share a property? Propose the hypothesis that explains it. Your hypothesis is linked to both. Make it different in substance from every hypothesis under "Already proposed in this cell": not the same signal or detector reworded or retuned.

## Your answer

First a JSON block:

```json
{"record": "recovery", "name": "a few words",
 "idea": "what it is, precisely enough for someone else to write the code from it",
 "assumption_broken": "which assumption of the project's method it breaks",
 "why_real": "why something might produce it", "prior_art": "what you know of that is close, or 'none known'",
 "strength_unit": "for a recovery: what strength 1 means"}
```

The "record" is exactly one word, one of: recovery, observation, reasoning.

then, each whole: for a recovery, a ```python signal block and a ```python detector block; for an observation, a ```python measure block; for reasoning, the argument in plain text. The role's name goes on the fence line
itself, after `python`, for a recovery:

```python signal
...
```

```python detector
...
```


You have no tools here and cannot run code. Do not write tool calls or shell commands, and do not report test results: nothing you write is executed before your answer is read. You reply once, with no second turn, so this one reply must hold the complete answer.
