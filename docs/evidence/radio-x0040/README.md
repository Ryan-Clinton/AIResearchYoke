# Radio x0040: two leads closed as gain drift

**Project:** as [x0036](../radio-x0036/). **Proposer:** Claude Fable (request kind `new`, memory `full`,
viewpoint "evolutionary biology").

**The idea.** A faint line whose centre frequency random-walks, as a free-running oscillator's does, seen
only when the telescope points at the star.

**Measurements** (`clean`, 80 plantings a strength): 96% against the baseline's 4% at strength 19, a gap,
reproduced on independent plantings (98% against 8%). Held-out false rate 4 of 20 runs over the threshold,
`insufficient`. The search on real data listed 20 leads, outcome `gap, leads (exploratory)`.

**The leads.** Most lie in known interference bands. The two outside them, 2018.371 MHz and 2031.413 MHz,
were checked by the project with its own tools: neither carries excess power ON the star (ON brighter than
OFF by 1.33% and 1.37%, the same as the block's median window; z 0.2 and 0.4), and each place's level rises
and falls with a band elsewhere in the block (correlation 0.5 to 0.9 across the 16 spectra): the receiver's
gain drifting. Nothing follows the ON/OFF cadence, so neither is a lead. The project's account, with the
scripts that measured it, is public:
[SignalSearchYoke, docs/research/research-engine-migration.md](https://github.com/Ryan-Clinton/SignalSearchYoke/blob/main/docs/research/research-engine-migration.md).

**What it shows.** A lead is where checking starts. The engine lists leads with what made them; the
explanation that closed these two is an ordinary instrumental one, found by measuring.
