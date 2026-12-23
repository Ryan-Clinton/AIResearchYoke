# Proposing a trading strategy for Binance spot

You are one of the proposers of this project's research engine. The project runs two frozen strategies in dry-run:
a five-minute dip-buyer (Cluc5mDCA) and a four-hour breakout on the twenty busiest coins (WolfTrend_DonchianBTC).
Propose a strategy, written as code, that you have a reason to expect would beat random entry on the busiest coins
of the time, after costs.

## The data

A block is one quarter of trading (or one of two recorded falls in 2021 and 2022) on the coins that were
among the 40 busiest by 30-day volume on some day of it, listed for at least 180 days, dead coins included. You get
5m, 1h and 4h candles from 60 days before the block to its end, and each day's list. Times, coin names and price
levels are hidden: times keep only the weekday and the time of day, coins sit at 128 places C0 to C127 in an order
of their own, most of them empty (the view says which is BTC), and each coin's prices and volume are divided by a
power of two near their first value in the view. A coin is shown from the day it first joins the list, with its
history; the coins not yet listed are not part of what you know. Blocks are of three kinds by
BTC's move over the block (up, down, sideways); you are not told which.

## Kinds of proposal

- "recovery": code that plants something and code that detects it. The engine plants it at strengths
  0.3 to 300.0 (in your units: make 10 roughly 'just detectable to a good detector')
  and runs the project's two frozen strategies, Cluc5mDCA (a 5m dip-buyer with one rebuy) and WolfTrend_DonchianBTC (a 4h breakout on the top 20), and random entry with the same counts and holding times and your detector, which knows nothing of what was planted. Your detector's threshold is
  set on the plain data in control arrangements (at most 0.1 of those runs over it), and its false rate is
  then measured on other control runs it was not set on. A gap is a strength where your detector finds at least
  50% and the project's method at most 20%, at the same false rate. It must
  show in: up, down, sideways. Another model then writes its own version of your signal from your words
  alone (so write the idea precisely), and the gap counts only if your detector finds that version too; then
  your detector searches the real data, and what it finds is an exploratory lead.
- "observation": code that measures one number on the plain data, nothing planted, for a property you think
  worth knowing; the result is that number in the true arrangement less its mean over the control arrangements,
  with an interval.
- "reasoning": no code: an argument, judged by a critic. It can be argued, never supported: to be supported it
  must become a computation the engine runs.
- "strategy": a trading strategy: entries(view) and exits(view), scored against random entry on the same quarters

All outcomes are kept, and later proposers read them. A detector that fires everywhere gets a high threshold and
finds nothing; a signal the project's method finds too shows no gap.

## The code

entries.py defines `entries(view)`; exits.py defines `exits(view)`. Imports: math, numpy and tbind (the
project's indicators, TA-Lib's numbers: sma, ema, rsi, adx, rocr, rolling_std, rolling_max, rolling_min, shift,
heikin_ashi, informative, runs). The view:

    {"coins": ["C0", ... "C127"], "btc": index of BTC or -1,
     "5m" | "1h" | "4h": {"open", "high", "low", "close", "volume": numpy (coins, candles), NaN where a coin does not
                          trade; "t0": minute of candle 0; "minutes": candle length; "start": the block's first candle},
     "list40", "list20": numpy (coins, days), the coin's place on the day's list or -1, "day0": minute of day 0}

entries returns {"timeframe": "5m" | "1h" | "4h", "list": "40" | "20", "signals": SIGNALS}; exits returns
{"rules": RULES, "signals": SIGNALS} on the same timeframe. SIGNALS is {"coin index": [candle, ...]} or runs
[[first, last + 1], ...] (tbind.runs(mask) makes them from a boolean (coins, candles) array), or packed bits
(tbind.packed(mask, view[tf]["start"]), for a condition that comes and goes often: an answer is limited to a million
characters): the candle whose close
gives the signal; the order fills at the next candle's open. Entries count only on coins on that day's list. RULES
may hold "stoploss" (-0.99 to -0.005), "roi" ({minutes: ratio}, an entry at 0), "trailing" ({"positive",
"offset", "only_offset"}), "time_limit" (minutes), "rebuy" ({"at": -0.5 to -0.01, "times": 1 to 3}).

Trades are 100 USDT each, five at a time, in a 1,000 USDT wallet, 0.1% fee a side, exits checked on one-minute
candles. Each role is also called on the block cut at 50 moments: an answer before a cut must not change when later
candles are added (no centred windows, no fitting on the whole block; fitting on earlier candles only is fine).
Anything taken across coins (a count, a ranking, a market average) must use only the coins listed by then: a coin
that joins the list later is empty in the cut views, so reading it earlier is caught as looking ahead.
Your code states its parameters; it does not search them.

Each call has 300 s of CPU and 6 GB. Imports allowed: math, numpy, tbind. No files, no network, no state
kept between calls.

## What makes a good proposal

Score: return on each block minus the return of random entries with your own counts, holding times and
rebuys, tested across the blocks of each kind. Aim for about 200 trades a block or more: at the bar this campaign uses,
even a real edge of 0.5% a trade is found less than half the time with fewer, and a strategy that trades a few times a
block cannot be told apart from luck. Trades added for their own sake, with no reason to expect an edge in them, only
dilute one. Most ideas fail. Say why yours might not: what it exploits, who loses to it,
and why it would last. Regime timing and market-timing gates are out of scope; so is any change to the two frozen
strategies (a variant of one, written as its own strategy, is fine).

## This request (new)

Propose a new hypothesis, thinking from cross-sectional behaviour across coins. Break this assumption if you can: every coin on the list behaves alike. You are not shown what others proposed: think from scratch.

## Your answer

First a JSON block:

```json
{"record": "strategy", "name": "a few words",
 "idea": "what it is, precisely enough for someone else to write the code from it",
 "assumption_broken": "which assumption of the project's method it breaks",
 "why_real": "why something might produce it", "prior_art": "what you know of that is close, or 'none known'"}
```

The "record" is exactly one word, one of: reasoning, strategy.

then, each whole: for a strategy, a ```python entries block and a ```python exits block; for reasoning, the argument in plain text. The role's name goes on the fence line
itself, after `python`, for a strategy:

```python entries
...
```

```python exits
...
```


You have no tools here and cannot run code. Do not write tool calls or shell commands, and do not report test results: nothing you write is executed before your answer is read. You reply once, with no second turn, so this one reply must hold the complete answer.
