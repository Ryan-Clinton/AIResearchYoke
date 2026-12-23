# Markets x0013: 5.1% ahead, and rightly refused

**Project:** trading strategies on crypto market data, with coin names, dates and price levels disguised.
Baseline: random entry with the strategy's own number of trades and exits. Quarters are grouped into
market classes `up`, `down` and `sideways`; a strategy must pass in a class to be a candidate.

**The idea** (Claude Opus, request kind `new`, memory `none`, viewpoint "cross-sectional behaviour across
coins"): buy dips in a coin's return after removing its BTC beta, only on coins that have been
mean-reverting (`entries.py`, `exits.py`).

**Measurements** (`result.json`, `stages`):

| Class | Quarters | Mean excess over random entry | p (one-sided) | Bar |
|---|---|---|---|---|
| up | 5 | +5.1% | 0.118 | 0.00098 |
| down | 4 | -1.9% | 0.674 | 0.00098 |
| sideways | 7 | -3.4% | 0.994 | 0.00098 |

The bar is 0.05 shared over the 3 classes and the 17 strategies tried by then (0.05 / 51): the count of
hypotheses tried is the engine's, from the register, and a model cannot change it. Outcome: `no class passes
(too few trades to tell in sideways)`.

**What it shows.** A positive average on a handful of quarters is what chance produces when many ideas
are tried. The record keeps the number, the bar it was held to, and why it was refused; the strategy was
never offered one of the project's scarce sealed final tests.
