# Evidence: five cases, each with its own record

Each folder holds one hypothesis exactly as the engine kept it in a live deployment: the request the model was
given (`request.md`), its answer (`answer.md`), the idea it wrote (`idea.json`), its code (`signal.py` and
`detector.py`, or a strategy's `entries.py` and `exits.py`), the independent planting code where one was
written, and the engine's result with every measurement (`result.json`). Only the stored per-block scores, often
megabytes, are left in the project. Folder paths are shortened to `~`; nothing else is changed.
[tools/evidence_bundle.py](../../tools/evidence_bundle.py) makes a bundle from a hypothesis folder.

The data themselves are not here: coronagraph images, radio spectra and market candles are large, and two of the
three projects are private. What is here is enough to check each verdict against the numbers that produced it,
and to read the code that produced the numbers. A case you can run yourself, start to end, is the
[example](../getting-started.md): it needs nothing but this repository.

| Case | What it shows |
|---|---|
| [comets-x0053](comets-x0053/) | A detector that wins on the shapes its author planted and finds nothing on the project's reference signal; the model's explanation for it, tested on real comets and set aside |
| [comets-x0061](comets-x0061/) | The strongest comet idea so far: a gap on its own plantings in both seasons, stopped by the winter reference |
| [radio-x0036](radio-x0036/) | A gap that holds under the stricter block split and on independently written plantings, with a false rate the data cannot yet show |
| [radio-x0040](radio-x0040/) | A gap and 20 leads; the two leads outside known interference bands traced to the receiver's gain drifting |
| [markets-x0013](markets-x0013/) | A strategy 5.1% ahead of random entry in rising markets, refused because the bar for 17 strategies over 3 market classes is p < 0.00098, not 0.05 |

What none of them shows is a discovery. The cases were chosen because each shows a different way a promising
number turned out not to be evidence, and how the engine (or the project, using what the engine kept) found that.
